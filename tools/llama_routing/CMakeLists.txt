# Build the NCARD routing recorder against a llama.cpp source checkout.
#   cmake -S tools/llama_routing -B .tools/build-routing -DLLAMA_DIR=.tools/llama.cpp -DCMAKE_BUILD_TYPE=Release
#   cmake --build .tools/build-routing -j
cmake_minimum_required(VERSION 3.14)
project(ncard_routing CXX C)

set(LLAMA_DIR "" CACHE PATH "Path to a llama.cpp source checkout")
if(NOT LLAMA_DIR)
    message(FATAL_ERROR "Set -DLLAMA_DIR=<llama.cpp checkout>")
endif()

set(LLAMA_BUILD_TESTS OFF CACHE BOOL "" FORCE)
set(LLAMA_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
set(LLAMA_BUILD_SERVER OFF CACHE BOOL "" FORCE)
set(LLAMA_BUILD_TOOLS OFF CACHE BOOL "" FORCE)
set(LLAMA_CURL OFF CACHE BOOL "" FORCE)
add_subdirectory(${LLAMA_DIR} llama.cpp EXCLUDE_FROM_ALL)

add_executable(ncard_routing ncard_routing.cpp)
target_link_libraries(ncard_routing PRIVATE llama ggml)
target_compile_features(ncard_routing PRIVATE cxx_std_17)
