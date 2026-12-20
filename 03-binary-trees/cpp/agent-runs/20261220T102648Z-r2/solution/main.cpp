// Binary trees: allocate, walk and free many perfect binary trees (an allocator stress test).
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <fstream>
#include <memory>
#include <vector>

// BEGIN ALGORITHM
#include <cstddef>
#include <memory_resource>
#include <new>

struct Report {
    int stretch_depth;
    long stretch_check;
    std::vector<std::pair<long, long>> rounds;  // (iterations, summed check) per depth
    long long_lived_check;
};

namespace {

struct Node {
    Node* left = nullptr;
    Node* right = nullptr;
};

constexpr std::size_t node_count(int depth) { return (std::size_t{1} << (depth + 1)) - 1; }

// A bump-pointer arena sized for one tree of a given depth. Every node is a separate allocation
// from the arena; freeing a tree releases the whole arena at once, and the same storage is then
// reused for the next tree.
class TreeArena {
public:
    explicit TreeArena(int depth)
        : bytes_(node_count(depth) * sizeof(Node)),
          storage_(std::make_unique_for_overwrite<std::byte[]>(bytes_)),
          resource_(storage_.get(), bytes_, std::pmr::get_default_resource()) {}

    TreeArena(const TreeArena&) = delete;
    TreeArena& operator=(const TreeArena&) = delete;

    Node* build(int depth) {
        Node* node = new (resource_.allocate(sizeof(Node), alignof(Node))) Node{};
        if (depth > 0) {
            node->left = build(depth - 1);
            node->right = build(depth - 1);
        }
        return node;
    }

    // Node is trivially destructible, so freeing a tree is just releasing its storage.
    void release() noexcept { resource_.release(); }

private:
    std::size_t bytes_;
    std::unique_ptr<std::byte[]> storage_;
    std::pmr::monotonic_buffer_resource resource_;
};

// Counts the nodes of a tree. In a perfect tree every node has either two children or none.
long check(const Node* node) noexcept {
    long count = 1;
    while (node->left) {
        count += check(node->left) + 1;
        node = node->right;
    }
    return count;
}

long build_check_free(TreeArena& arena, int depth) {
    const long result = check(arena.build(depth));
    arena.release();
    return result;
}

}  // namespace

// Build, walk and free the trees as described in PROMPT.md and return the numbers to print.
Report run(int max_depth, int min_depth) {
    Report report{};

    report.stretch_depth = max_depth + 1;
    {
        TreeArena stretch(report.stretch_depth);
        report.stretch_check = build_check_free(stretch, report.stretch_depth);
    }

    TreeArena long_lived_arena(max_depth);
    const Node* long_lived = long_lived_arena.build(max_depth);

    // One arena, sized for the deepest round, is reused for every short-lived tree.
    TreeArena arena(max_depth);
    for (int depth = min_depth; depth <= max_depth; depth += 2) {
        const long iterations = 1L << (max_depth - depth + min_depth);
        long sum = 0;
        for (long i = 0; i < iterations; ++i) sum += build_check_free(arena, depth);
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
