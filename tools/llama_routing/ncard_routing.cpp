// Record MoE expert routing from a GGUF model through llama.cpp (ADR 0014).
//
// Runs text through the model with teacher forcing and, through llama.cpp's
// graph-eval callback, captures every "ffn_moe_topk-<layer>" tensor: the
// top-k expert ids chosen per token. Writes token,layer,experts CSV for
// `python -m simulator.expert_cache`. The trace describes the given model and
// text only; it is not a device measurement.
//
// Optional prefetch predictions (ADR 0014): with PRED.csv, every "ffn_inp-<l>"
// tensor (the residual stream entering layer l's FFN) is RMS-normalized with
// layer l+d's post-attention norm and scored by layer l+d's router, for
// d = 0..max_lookahead. Each row lists all experts of layer l+d ranked by that
// score. d = 0 is a self-check: its top-k must equal the recorded routing.
//
// Usage: ncard_routing MODEL.gguf TEXT_FILE OUT.csv [max_tokens=20000] [chunk=1024] [threads=0]
//                      [PRED.csv] [max_lookahead=3]

#include "llama.h"
#include "ggml-backend.h"
#include "gguf.h"

#include <algorithm>
#include <cmath>
#include <numeric>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

namespace {

struct Router {
    std::vector<float> norm;    // post_attention_norm.weight, n_embd
    std::vector<float> weight;  // ffn_gate_inp.weight, n_expert rows of n_embd
    std::vector<float> bias;    // ffn_gate_inp.bias, n_expert
};

struct Capture {
    std::FILE * out = nullptr;
    std::map<int, long> tokens_seen;  // per layer: tokens already recorded (global index)
    long rows = 0;
    int top_k = 0;
    // Prefetch predictions (optional).
    std::FILE * pred = nullptr;
    int max_lookahead = 3;
    float eps = 1e-5f;
    std::vector<Router> routers;
    std::map<int, long> hidden_seen;
};

const char * kPrefix = "ffn_moe_topk-";
const char * kHidden = "ffn_inp-";

std::vector<float> read_f32(std::FILE * f, const gguf_context * g, const std::string & name, size_t count) {
    const int64_t id = gguf_find_tensor(g, name.c_str());
    if (id < 0 || gguf_get_tensor_type(g, id) != GGML_TYPE_F32 || gguf_get_tensor_size(g, id) != count * 4) {
        std::fprintf(stderr, "missing or non-F32 tensor %s\n", name.c_str());
        std::exit(1);
    }
    std::vector<float> data(count);
    const size_t offset = gguf_get_data_offset(g) + gguf_get_tensor_offset(g, id);
    if (_fseeki64(f, static_cast<long long>(offset), SEEK_SET) != 0 || std::fread(data.data(), 4, count, f) != count) {
        std::fprintf(stderr, "cannot read tensor %s\n", name.c_str());
        std::exit(1);
    }
    return data;
}

std::vector<Router> load_routers(const char * path, int n_layer, int n_embd, int n_expert) {
    gguf_init_params params = {/*no_alloc=*/true, /*ctx=*/nullptr};
    gguf_context * g = gguf_init_from_file(path, params);
    std::FILE * f = std::fopen(path, "rb");
    if (!g || !f) {
        std::fprintf(stderr, "cannot open %s for router weights\n", path);
        std::exit(1);
    }
    std::vector<Router> routers(n_layer);
    for (int l = 0; l < n_layer; ++l) {
        const std::string blk = "blk." + std::to_string(l) + ".";
        routers[l].norm = read_f32(f, g, blk + "post_attention_norm.weight", n_embd);
        routers[l].weight = read_f32(f, g, blk + "ffn_gate_inp.weight", static_cast<size_t>(n_embd) * n_expert);
        routers[l].bias = read_f32(f, g, blk + "ffn_gate_inp.bias", n_expert);
    }
    std::fclose(f);
    gguf_free(g);
    return routers;
}

void predict(Capture * cap, ggml_tensor * t, int layer) {
    if (t->type != GGML_TYPE_F32) {
        std::fprintf(stderr, "unexpected hidden tensor type in %s\n", t->name);
        std::exit(1);
    }
    const int n_embd = static_cast<int>(t->ne[0]);
    const int n_tokens = static_cast<int>(t->ne[1]);
    const int n_layer = static_cast<int>(cap->routers.size());
    std::vector<float> x(n_embd), y(n_embd);
    long & base = cap->hidden_seen[layer];
    for (int j = 0; j < n_tokens; ++j) {
        ggml_backend_tensor_get(t, x.data(), static_cast<size_t>(j) * t->nb[1], n_embd * sizeof(float));
        double sq = 0;
        for (float v : x) sq += static_cast<double>(v) * v;
        const float scale = 1.0f / std::sqrt(static_cast<float>(sq / n_embd) + cap->eps);
        for (int d = 0; d <= cap->max_lookahead && layer + d < n_layer; ++d) {
            const Router & r = cap->routers[layer + d];
            const int n_expert = static_cast<int>(r.bias.size());
            for (int i = 0; i < n_embd; ++i) y[i] = x[i] * scale * r.norm[i];
            std::vector<float> score(n_expert);
            for (int e = 0; e < n_expert; ++e) {
                const float * w = r.weight.data() + static_cast<size_t>(e) * n_embd;
                float acc = r.bias[e];
                for (int i = 0; i < n_embd; ++i) acc += w[i] * y[i];
                score[e] = acc;
            }
            std::vector<int> order(n_expert);
            std::iota(order.begin(), order.end(), 0);
            std::stable_sort(order.begin(), order.end(), [&](int a, int b) { return score[a] > score[b]; });
            std::fprintf(cap->pred, "%ld,%d,%d,", base + j, layer + d, d);
            for (int e = 0; e < n_expert; ++e) std::fprintf(cap->pred, e ? " %d" : "%d", order[e]);
            std::fputc('\n', cap->pred);
        }
    }
    base += n_tokens;
}

bool on_eval(ggml_tensor * t, bool ask, void * user_data) {
    auto * cap = static_cast<Capture *>(user_data);
    const bool hidden = cap->pred && std::strncmp(t->name, kHidden, std::strlen(kHidden)) == 0;
    const bool wanted = hidden || std::strncmp(t->name, kPrefix, std::strlen(kPrefix)) == 0;
    if (ask) {
        return wanted;  // only materialize the routing (and hidden) tensors on the host side
    }
    if (!wanted) {
        return true;
    }
    if (hidden) {
        predict(cap, t, std::atoi(t->name + std::strlen(kHidden)));
        return true;
    }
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
        std::fprintf(stderr, "usage: %s MODEL.gguf TEXT_FILE OUT.csv [max_tokens] [chunk] [threads] [PRED.csv] [max_lookahead]\n", argv[0]);
        return 2;
    }
    const char * model_path = argv[1];
    const char * text_path = argv[2];
    const char * out_path = argv[3];
    const int max_tokens = argc > 4 ? std::atoi(argv[4]) : 20000;
    const int chunk = argc > 5 ? std::atoi(argv[5]) : 1024;
    const int threads = argc > 6 ? std::atoi(argv[6]) : 0;
    const char * pred_path = argc > 7 ? argv[7] : nullptr;
    const int max_lookahead = argc > 8 ? std::atoi(argv[8]) : 3;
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
    if (pred_path) {
        char arch[64] = {0}, key[128], value[64] = {0};
        llama_model_meta_val_str(model, "general.architecture", arch, sizeof(arch));
        std::snprintf(key, sizeof(key), "%s.expert_count", arch);
        llama_model_meta_val_str(model, key, value, sizeof(value));
        const int n_expert = std::atoi(value);
        std::snprintf(key, sizeof(key), "%s.attention.layer_norm_rms_epsilon", arch);
        if (llama_model_meta_val_str(model, key, value, sizeof(value)) > 0) {
            cap.eps = static_cast<float>(std::atof(value));
        }
        if (n_expert < 1) {
            std::fprintf(stderr, "unknown expert count\n");
            return 1;
        }
        cap.routers = load_routers(model_path, llama_model_n_layer(model), llama_model_n_embd(model), n_expert);
        cap.max_lookahead = max_lookahead;
        cap.pred = std::fopen(pred_path, "w");
        if (!cap.pred) {
            std::fprintf(stderr, "cannot write %s\n", pred_path);
            return 1;
        }
        std::fputs("token,layer,lookahead,ranked\n", cap.pred);
    }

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
    if (cap.pred) {
        std::fclose(cap.pred);
    }
    std::printf("{\"tokens\": %zu, \"layers\": %zu, \"top_k\": %d, \"rows\": %ld}\n",
                tokens.size(), cap.tokens_seen.size(), cap.top_k, cap.rows);
    llama_free(ctx);
    llama_model_free(model);
    llama_backend_free();
    return 0;
}
