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

// Number of nodes in a perfect binary tree of the given depth.
constexpr std::size_t node_count(int depth) { return (std::size_t{2} << depth) - 1; }

// Bump allocator for nodes. Every node of a tree is allocated from it; reset() frees the whole tree at once,
// and the storage is reused by the next tree, so it stays hot in cache for small trees.
class NodeArena {
public:
    explicit NodeArena(std::size_t capacity)
        : storage_(std::make_unique_for_overwrite<Node[]>(capacity)), next_(storage_.get()) {}

    Node* make(Node* left, Node* right) noexcept {
        Node* n = next_++;
        n->left = left;
        n->right = right;
        return n;
    }

    void reset() noexcept { next_ = storage_.get(); }

private:
    std::unique_ptr<Node[]> storage_;
    Node* next_;
};

Node* build(NodeArena& arena, int depth) noexcept {
    if (depth == 0) return arena.make(nullptr, nullptr);
    Node* left = build(arena, depth - 1);
    Node* right = build(arena, depth - 1);
    return arena.make(left, right);
}

long check(const Node* node) noexcept {
    if (node->left == nullptr) return 1;
    return 1 + check(node->left) + check(node->right);
}

}  // namespace

// Build, walk and free the trees as described in PROMPT.md and return the numbers to print.
Report run(int max_depth, int min_depth) {
    Report report{};

    {
        const int depth = max_depth + 1;
        NodeArena arena(node_count(depth));
        report.stretch_depth = depth;
        report.stretch_check = check(build(arena, depth));
    }

    NodeArena long_lived_arena(node_count(max_depth));
    const Node* long_lived = build(long_lived_arena, max_depth);

    NodeArena arena(node_count(max_depth));
    for (int depth = min_depth; depth <= max_depth; depth += 2) {
        const long iterations = 1L << (max_depth - depth + min_depth);
        long sum = 0;
        for (long i = 0; i < iterations; ++i) {
            sum += check(build(arena, depth));
            arena.reset();
        }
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
