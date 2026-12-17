// Independent T1 check by row rank, with a different triangle ordering.
#include <iostream>
#include <cstdint>
#include <string>
#include <stdexcept>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    std::string g;
    int counts[64]{};
    while (std::getline(std::cin,g)) {
        if (g.size()!=9 || g[0]!='I') throw std::runtime_error("order");
        int adj[10]{}, t=0;
        uint64_t row[10][10]{}, pivot[64]{};
        int k=0;
        for (int b=1; b<10; ++b) for (int a=0; a<b; ++a,++k) {
            if (!(((g[1+k/6]-63) >> (5-k%6)) & 1)) continue;
            adj[b] |= 1<<a;
            for (int m=adj[b]&adj[a]; m; m &= m-1) {
                int c=__builtin_ctz(m);
                if (t>=63 || (adj[c]&adj[b]&adj[a])) throw std::runtime_error("domain");
                uint64_t bit = uint64_t(1)<<t++;
                row[b][a] |= bit;
                row[b][c] |= bit;
                row[a][c] |= bit;
            }
        }
        int d=t;
        for (auto &r : row) for (auto x : r) {
            while (x) {
                auto &p = pivot[__builtin_clzll(x)];
                if (!p) { p=x; --d; break; }
                x ^= p;
            }
        }
        ++counts[d];
        if (d>2) std::cout << g << '\n';
    }
    for (int i=0; i<64; ++i)
        if (counts[i]) std::cerr << i << " " << counts[i] << '\n';
    return std::cin.bad() || !std::cout.flush();
}
