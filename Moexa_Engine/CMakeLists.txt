# Moexa inference engine (ADR 0016).
#   cmake -S Moexa_Engine -B .tools/build-engine -G Ninja -DCMAKE_BUILD_TYPE=Release
#   cmake --build .tools/build-engine && ctest --test-dir .tools/build-engine
cmake_minimum_required(VERSION 3.14)
project(moexa_engine CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(Threads REQUIRED)

add_library(moexa_engine INTERFACE)
target_include_directories(moexa_engine INTERFACE include)
target_link_libraries(moexa_engine INTERFACE Threads::Threads)

# Expert-read benchmark: the C++ successor of tools/ssd_read_bench.py, runs on Windows and Linux.
add_executable(moexa_read_bench tools/read_bench.cpp)
target_link_libraries(moexa_read_bench PRIVATE moexa_engine)

enable_testing()
add_executable(test_engine tests/test_engine.cpp)
target_link_libraries(test_engine PRIVATE moexa_engine)
if(NOT MSVC)
  target_compile_options(test_engine PRIVATE -Wall -Wextra -Werror)
endif()
add_test(NAME engine COMMAND test_engine)
