// Structural pass only. Each triangle is a column of the boundary matrix.
#include <array>
#include <iostream>
#include <string>
#include <cstdint>
#include <stdexcept>

using Mask = uint64_t;
int dimension(const std::string &line) {
    if (line.size() != 9 || line[0] != 'I' || ((line.back()-63)&7))
        throw std::runtime_error("expected order 10 graph6");
    Mask edge[10][10]{}, basis[45]{};
    int k = 0, d = 0;
    for (int j = 0; j < 10; ++j) {
        for (int i = 0; i < j; ++i, ++k) {
            int x = line[1+k/6]-63;
            if (x < 0 || x > 63) throw std::runtime_error("bad graph6");
            if (!(x & (32 >> (k%6)))) continue;
            edge[i][j] = Mask(1) << k;
            for (int h = 0; h < i; ++h) {
                if (!edge[h][i] || !edge[h][j]) continue;
                for (int v = 0; v < h; ++v)
                    if (edge[v][h] && edge[v][i] && edge[v][j])
                        throw std::runtime_error("K4");
                Mask col = edge[h][i] | edge[h][j] | edge[i][j];
                while (col) {
                    Mask &p = basis[__builtin_ctzll(col)];
                    if (!p) { p = col; break; }
                    col ^= p;
                }
                if (!col) ++d;
            }
        }
    }
    return d;
}
int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    std::array<int,121> counts{};
    std::string line;
    while (std::getline(std::cin,line)) {
        int d = dimension(line);
        ++counts.at(d);
        if (d > 2) std::cout << line << '\n';
    }
    for (int d=0; d<=120; ++d)
        if (counts[d]) std::cerr << d << " " << counts[d] << '\n';
    return std::cin.bad() || !std::cout.flush();
}
