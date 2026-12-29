// Independent fixture calculator. Read the raw challenge graph directly.
// Deliberately retain every parallel arc. No CSR or CH dependencies.
#include <algorithm>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <limits>
#include <queue>
#include <stdexcept>
#include <string>
#include <tuple>
#include <vector>

using Node = uint32_t;
using Cost = uint64_t;
using Edge = std::pair<Node, Cost>;
using Key = std::pair<Cost, Node>;
constexpr Cost inf = std::numeric_limits<Cost>::max();
void require(bool ok) {
  if (!ok)
    throw std::runtime_error("bad graph or pair");
}
int main(int argc, char **argv) {
  require(argc == 4);
  bool synthetic = std::string(argv[2]) == "directed";
  bool ranks = std::string(argv[3]) == "ranks";
  std::ifstream input(argv[1]);
  std::string token, rest;
  unsigned n = 0, m = 0, raw = 0;
  std::vector<std::vector<Edge>> adj;
  while (input >> token) {
    if (token == "c") {
      std::getline(input, rest);
      continue;
    }
    if (token == "p") {
      require(!n && (input >> token >> n >> m) && token == "sp" && n > 0);
      adj.resize(n);
      continue;
    }
    Node u, v;
    Cost w;
    require(token == "a" && (input >> u >> v >> w) && u && v && u <= n &&
            v <= n && w && w <= UINT32_MAX);
    ++raw;
    --u;
    --v;
    if (synthetic) {
      if ((31ull * u + 17ull * v) % 11 == 0)
        continue;
      w += (7ull * u + 3ull * v) % 13;
    }
    require(w <= UINT32_MAX);
    adj[u].emplace_back(v, w);
  }
  require(n && m == raw);
  // Reuse only queue capacity and storage. A separate run per source.
  std::vector<Cost> dist(n);
  std::vector<Key> heap;
  auto push = [&](Node v, Cost c) {
    if (c >= dist[v])
      return;
    dist[v] = c;
    heap.emplace_back(c, v);
    std::push_heap(heap.begin(), heap.end(), std::greater<Key>());
  };
  Node s, t;
  while (std::cin >> s >> t) {
    require(s < n && t < n);
    std::fill(dist.begin(), dist.end(), inf);
    heap.clear();
    push(s, 0);
    unsigned rank = 0;
    while (!heap.empty()) {
      auto [d, u] = heap.front();
      std::pop_heap(heap.begin(), heap.end(), std::greater<Key>());
      heap.pop_back();
      if (d != dist[u])
        continue;
      if (ranks) {
        if (rank == 64 || rank == 4096 || rank == 65536)
          std::cout << s << ' ' << u << ' ' << rank << ' ' << d << '\n';
        if (rank == 65536)
          break;
        ++rank;
      } else if (u == t)
        break;
      for (auto [v, w] : adj[u]) {
        require(d < inf - w);
        push(v, d + w);
      }
    }
    if (!ranks)
      std::cout << s << ' ' << t << ' ' << dist[t] << '\n';
  }
}
