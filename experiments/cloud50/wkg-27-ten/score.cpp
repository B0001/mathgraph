// Emit a fill and, above the fan bound, one support per filled triangle.
// Edges and triangles use lexicographic order, least significant bit first.
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>
using Mask = uint64_t;
using Masks = std::vector<Mask>;
static int first(Mask x) { return __builtin_ctzll(x); }
static int size_of(Mask x) { return __builtin_popcountll(x); }
static Mask bit(int i) { return Mask(1) << i; }

struct Geometry {
    Mask edge[10][10]{}, pivot[45]{}, chain[45]{};
    int neighbors[10]{}, label[64]{}, path[10]{};
    Masks kernel, sums{0}, packing;
    std::vector<Masks> pool;
    int triangles = 0, budget = 0;

    Mask reduce(Mask &c) const {
        Mask fill = 0;
        while (c) {
            int i = first(c);
            if (!pivot[i]) break;
            c ^= pivot[i];
            fill ^= chain[i];
        }
        return fill;
    }

    explicit Geometry(const std::string &g) {
        if (g.size()!=9 || g[0]!='I') throw std::runtime_error("order");
        int m = 0;
        for (int a=0; a<10; ++a) for (int b=a+1; b<10; ++b) {
            int k = b*(b-1)/2+a;
            if ((g[1+k/6]-63) & (32 >> (k%6))) {
                edge[a][b] = edge[b][a] = bit(m++);
                neighbors[a] |= 1<<b;
                neighbors[b] |= 1<<a;
            }
        }
        for (int a=0; a<10; ++a) for (int b=a+1; b<10; ++b)
            for (int c=b+1; c<10; ++c) {
                if (!edge[a][b] || !edge[a][c] || !edge[b][c]) continue;
                if (triangles >= 63) throw std::runtime_error("triangles");
                Mask x = edge[a][b] | edge[a][c] | edge[b][c];
                Mask f = bit(triangles++) ^ reduce(x);
                if (!x) kernel.push_back(f);
                else { pivot[first(x)] = x; chain[first(x)] = f; }
            }
        if (kernel.size()>12) throw std::runtime_error("dimension");
        for (Mask z : kernel) {
            int n = sums.size();
            for (Mask t=z; t; t &= t-1) label[first(t)] |= n;
            for (int i=0; i<n; ++i) sums.push_back(sums[i]^z);
        }
        pool.resize(sums.size());
        for (int k=0; k<=4; ++k) subsets(0,k,0,0);
    }

    void subsets(int start, int left, int u, Mask set) {
        if (!left) { pool[u].push_back(set); return; }
        for (int i=start; i<=triangles-left; ++i)
            if (label[i]) subsets(i+1,left-1,u^label[i],set|bit(i));
    }

    // A hit certifies equality. A miss only requests the exact fallback.
    bool pack(Mask todo, Mask taken) {
        if (!todo) return true;
        int i = first(todo);
        for (Mask rest : pool[label[i]]) {
            if (--budget < 0) return false;
            if (rest & taken) continue;
            packing.push_back(rest|bit(i));
            if (pack(todo^bit(i),taken|rest)) return true;
            packing.pop_back();
            // A free singleton or matching label can always be used first.
            if (size_of(rest)<=1) break;
        }
        return false;
    }

    void score(int length, Mask c) {
        Mask best = reduce(c);
        if (c) { std::cout << "0\n"; return; }
        Mask f = best;
        for (Mask z : sums) {
            if (size_of(best)==length-2) break;
            if (size_of(f^z)<size_of(best)) best = f^z;
        }
        std::cout << best;
        if (size_of(best)>length-2) {
            budget = 100000;
            packing.clear();
            if (pack(best,best)) {
                for (Mask y : packing) std::cout << ' ' << y;
            } else std::cout << " ?";
        }
        std::cout << '\n';
    }

    // Prefix order gives precisely the sorted cycle tuples in test_min.cycles.
    void visit(int length, int remaining, Mask c) {
        int v = path[length-1];
        if (length>=3 && path[1]<v && edge[v][path[0]])
            score(length,c|edge[v][path[0]]);
        for (int m=neighbors[v]&remaining; m; m &= m-1) {
            int w = first(m);
            path[length] = w;
            visit(length+1,remaining^(1<<w),c|edge[v][w]);
        }
    }
    void run() {
        for (int s=0; s<10; ++s) {
            path[0] = s;
            visit(1,1024-(2<<s),0);
        }
    }
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    std::string line;
    while (std::getline(std::cin,line)) {
        Geometry graph(line);
        std::cout << line << ' ' << graph.kernel.size() << '\n';
        graph.run();
    }
    return std::cin.bad() || !std::cout.flush();
}
