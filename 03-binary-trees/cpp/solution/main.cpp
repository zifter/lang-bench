// Binary trees: allocate, walk and free many perfect binary trees (an allocator stress test).
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <fstream>
#include <memory>
#include <vector>

// BEGIN ALGORITHM
struct Node {
    std::unique_ptr<Node> left, right;
};

std::unique_ptr<Node> make(int depth) {
    auto node = std::make_unique<Node>();
    if (depth > 0) {
        node->left = make(depth - 1);
        node->right = make(depth - 1);
    }
    return node;
}

long check(const Node& node) {
    return 1 + (node.left ? check(*node.left) + check(*node.right) : 0);
}

struct Report {
    int stretch_depth;
    long stretch_check;
    std::vector<std::pair<long, long>> rounds;  // (iterations, summed check) per depth
    long long_lived_check;
};

Report run(int max_depth, int min_depth) {
    Report r{max_depth + 1, check(*make(max_depth + 1)), {}, 0};  // the stretch tree is freed right away
    const auto long_lived = make(max_depth);
    for (int depth = min_depth; depth <= max_depth; depth += 2) {
        const long iterations = 1L << (max_depth - depth + min_depth);
        long sum = 0;
        for (long i = 0; i < iterations; ++i) sum += check(*make(depth));
        r.rounds.emplace_back(iterations, sum);
    }
    r.long_lived_check = check(*long_lived);
    return r;
}
// END ALGORITHM

int main(int argc, char** argv) {
    int n = 0;
    std::ifstream(argv[1]) >> n;
    const int min_depth = 4, max_depth = std::max(min_depth + 2, n);

    auto start = std::chrono::steady_clock::now();
    const Report r = run(max_depth, min_depth);
    auto ns = std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now() - start).count();

    std::printf("stretch tree of depth %d\t check: %ld\n", r.stretch_depth, r.stretch_check);
    for (std::size_t i = 0; i < r.rounds.size(); ++i)
        std::printf("%ld\t trees of depth %d\t check: %ld\n", r.rounds[i].first, min_depth + 2 * static_cast<int>(i), r.rounds[i].second);
    std::printf("long lived tree of depth %d\t check: %ld\n", max_depth, r.long_lived_check);
    std::fprintf(stderr, "time_ns=%lld\n", static_cast<long long>(ns));
}
