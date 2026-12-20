// Binary trees: allocate, walk and free many perfect binary trees (an allocator stress test).
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <fstream>
#include <memory>
#include <vector>

// BEGIN ALGORITHM
struct Report {
    int stretch_depth;
    long stretch_check;
    std::vector<std::pair<long, long>> rounds;  // (iterations, summed check) per depth
    long long_lived_check;
};

namespace {

struct Node {
    Node* left;
    Node* right;
};

// Bump allocator for whole trees: every node of a tree is carved out of one block, and the
// whole tree is freed at once by resetting the arena (the block itself is reused).
class NodeArena {
public:
    explicit NodeArena(std::size_t capacity) : storage_(std::make_unique_for_overwrite<Node[]>(capacity)) {}

    Node* allocate() noexcept { return &storage_[used_++]; }
    void reset() noexcept { used_ = 0; }

private:
    std::unique_ptr<Node[]> storage_;
    std::size_t used_ = 0;
};

constexpr std::size_t node_count(int depth) noexcept { return (std::size_t{2} << depth) - 1; }

Node* build(NodeArena& arena, int depth) noexcept {
    Node* node = arena.allocate();
    if (depth > 0) {
        node->left = build(arena, depth - 1);
        node->right = build(arena, depth - 1);
    } else {
        node->left = node->right = nullptr;
    }
    return node;
}

long check(const Node* node) noexcept {
    long count = 1;
    if (node->left) count += check(node->left) + check(node->right);
    return count;
}

// Allocates a tree of the given depth in the arena, walks it, then frees it.
long build_check_free(NodeArena& arena, int depth) noexcept {
    const long result = check(build(arena, depth));
    arena.reset();
    return result;
}

}  // namespace

// Build, walk and free the trees as described in PROMPT.md and return the numbers to print.
Report run(int max_depth, int min_depth) {
    Report report{};

    report.stretch_depth = max_depth + 1;
    {
        NodeArena stretch(node_count(report.stretch_depth));
        report.stretch_check = build_check_free(stretch, report.stretch_depth);
    }  // stretch tree memory is released here

    NodeArena long_lived_arena(node_count(max_depth));
    const Node* long_lived = build(long_lived_arena, max_depth);

    NodeArena scratch(node_count(max_depth));
    for (int depth = min_depth; depth <= max_depth; depth += 2) {
        const long iterations = 1L << (max_depth - depth + min_depth);
        long sum = 0;
        for (long i = 0; i < iterations; ++i) sum += build_check_free(scratch, depth);
        report.rounds.emplace_back(iterations, sum);
    }

    report.long_lived_check = check(long_lived);
    return report;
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
