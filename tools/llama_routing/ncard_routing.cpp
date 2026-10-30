// Record MoE expert routing from a GGUF model through llama.cpp (ADR 0014).
//
// Runs text through the model with teacher forcing and, through llama.cpp's
// graph-eval callback, captures every "ffn_moe_topk-<layer>" tensor: the
// top-k expert ids chosen per token. Writes token,layer,experts CSV for
// `python -m simulator.expert_cache`. The trace describes the given model and
// text only; it is not a device measurement.
//
// Usage: ncard_routing MODEL.gguf TEXT_FILE OUT.csv [max_tokens=20000] [chunk=1024] [threads=0]

#include "llama.h"
#include "ggml-backend.h"

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

namespace {

struct Capture {
    std::FILE * out = nullptr;
    std::map<int, long> tokens_seen;  // per layer: tokens already recorded (global index)
    long rows = 0;
    int top_k = 0;
};

const char * kPrefix = "ffn_moe_topk-";

bool on_eval(ggml_tensor * t, bool ask, void * user_data) {
    const bool wanted = std::strncmp(t->name, kPrefix, std::strlen(kPrefix)) == 0;
    if (ask) {
        return wanted;  // only materialize the routing tensors on the host side
    }
    if (!wanted) {
        return true;
    }
    auto * cap = static_cast<Capture *>(user_data);
    const int layer = std::atoi(t->name + std::strlen(kPrefix));
    const int k = static_cast<int>(t->ne[0]);
    const int n_tokens = static_cast<int>(t->ne[1]);
    if (t->type != GGML_TYPE_I32) {
        std::fprintf(stderr, "unexpected routing tensor type in %s\n", t->name);
        std::exit(1);
    }
    cap->top_k = k;
    // The tensor can be a strided view (top-k rows of an argsort), so read one
    // token's k ids at a time using the row stride nb[1].
    std::vector<int32_t> ids(k);
    long & base = cap->tokens_seen[layer];
    for (int j = 0; j < n_tokens; ++j) {
        ggml_backend_tensor_get(t, ids.data(), static_cast<size_t>(j) * t->nb[1], k * sizeof(int32_t));
        std::fprintf(cap->out, "%ld,%d,", base + j, layer);
        for (int e = 0; e < k; ++e) {
            std::fprintf(cap->out, e ? " %d" : "%d", ids[e]);
        }
        std::fputc('\n', cap->out);
        ++cap->rows;
    }
    base += n_tokens;
    return true;
}

}  // namespace

int main(int argc, char ** argv) {
    if (argc < 4) {
        std::fprintf(stderr, "usage: %s MODEL.gguf TEXT_FILE OUT.csv [max_tokens] [chunk] [threads]\n", argv[0]);
        return 2;
    }
    const char * model_path = argv[1];
    const char * text_path = argv[2];
    const char * out_path = argv[3];
    const int max_tokens = argc > 4 ? std::atoi(argv[4]) : 20000;
    const int chunk = argc > 5 ? std::atoi(argv[5]) : 1024;
    const int threads = argc > 6 ? std::atoi(argv[6]) : 0;
    if (max_tokens < 1 || chunk < 1) {
        std::fprintf(stderr, "max_tokens and chunk must be >= 1\n");
        return 2;
    }

    std::ifstream in(text_path, std::ios::binary);
    if (!in) {
        std::fprintf(stderr, "cannot read %s\n", text_path);
        return 1;
    }
    std::stringstream buffer;
    buffer << in.rdbuf();
    const std::string text = buffer.str();

    Capture cap;
    cap.out = std::fopen(out_path, "w");
    if (!cap.out) {
        std::fprintf(stderr, "cannot write %s\n", out_path);
        return 1;
    }
    std::fputs("token,layer,experts\n", cap.out);

    llama_backend_init();
    llama_model_params mparams = llama_model_default_params();
    llama_model * model = llama_model_load_from_file(model_path, mparams);
    if (!model) {
        std::fprintf(stderr, "failed to load %s\n", model_path);
        return 1;
    }
    const llama_vocab * vocab = llama_model_get_vocab(model);

    std::vector<llama_token> tokens(text.size() + 16);
    int n = llama_tokenize(vocab, text.c_str(), static_cast<int32_t>(text.size()), tokens.data(),
                           static_cast<int32_t>(tokens.size()), /*add_special=*/true, /*parse_special=*/false);
    if (n < 0) {
        std::fprintf(stderr, "tokenization failed\n");
        return 1;
    }
    tokens.resize(n < max_tokens ? n : max_tokens);

    llama_context_params cparams = llama_context_default_params();
    cparams.n_ctx = chunk;
    cparams.n_batch = chunk;
    cparams.n_ubatch = chunk < 512 ? chunk : 512;
    if (threads > 0) {
        cparams.n_threads = threads;
        cparams.n_threads_batch = threads;
    }
    cparams.cb_eval = on_eval;
    cparams.cb_eval_user_data = &cap;
    llama_context * ctx = llama_init_from_model(model, cparams);
    if (!ctx) {
        std::fprintf(stderr, "failed to create context\n");
        return 1;
    }

    for (size_t start = 0; start < tokens.size(); start += chunk) {
        // Each chunk restarts context, matching tools/collect_routing.py.
        llama_memory_clear(llama_get_memory(ctx), true);
        const int count = static_cast<int>(std::min(tokens.size() - start, static_cast<size_t>(chunk)));
        // Request outputs for every token: llama.cpp otherwise prunes the last
        // layer to the output tokens only, and its routing would be missing.
        llama_batch batch = llama_batch_init(count, 0, 1);
        for (int i = 0; i < count; ++i) {
            batch.token[i] = tokens[start + i];
            batch.pos[i] = i;
            batch.n_seq_id[i] = 1;
            batch.seq_id[i][0] = 0;
            batch.logits[i] = 1;
        }
        batch.n_tokens = count;
        const int status = llama_decode(ctx, batch);
        llama_batch_free(batch);
        if (status != 0) {
            std::fprintf(stderr, "decode failed at token %zu\n", start);
            return 1;
        }
        std::fprintf(stderr, "routed %zu/%zu tokens\n", start + count, tokens.size());
    }

    std::fclose(cap.out);
    std::printf("{\"tokens\": %zu, \"layers\": %zu, \"top_k\": %d, \"rows\": %ld}\n",
                tokens.size(), cap.tokens_seen.size(), cap.top_k, cap.rows);
    llama_free(ctx);
    llama_model_free(model);
    llama_backend_free();
    return 0;
}
