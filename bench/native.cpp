// One persistent in-process calculator. No HTTP, spawning or file access
// inside a timed query. Input records are little-endian on the target host.
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <dlfcn.h>
#include <fstream>
#include <iostream>
#include <routingkit/contraction_hierarchy.h>
#include <routingkit/customizable_contraction_hierarchy.h>
#include <routingkit/nested_dissection.h>
#include <stdexcept>
#include <string>
#include <vector>
using namespace RoutingKit;
using namespace std;
using Clock = chrono::steady_clock;
using U = uint32_t;
using D = uint64_t;

void require(bool ok, const char *why) {
  if (!ok)
    throw runtime_error(why);
}

template <class T> vector<T> read_records(const string &path) {
  ifstream in(path, ios::binary | ios::ate);
  auto size = in.tellg();
  require(size >= 0 && size % sizeof(T) == 0, "bad file length");
  vector<T> data(size / sizeof(T));
  in.seekg(0);
  in.read(reinterpret_cast<char *>(data.data()), size);
  require(bool(in), "short read");
  return data;
}

template <class T> void write_data(ostream &f, const vector<T> &v) {
  f.write(reinterpret_cast<const char *>(v.data()), sizeof(T) * v.size());
  require(bool(f), "write failed");
}
template <class T> void save(const string &path, const vector<T> &v) {
  ofstream f(path, ios::binary);
  write_data(f, v);
}

struct Network {
  U n;
  vector<U> tail, head, weight, first;
  vector<float> lat, lon;
  explicit Network(const string &root) {
    auto a = read_records<U>(root + "/graph.bin");
    n = a.at(0);
    require(a.size() == 2 + 3ull * a.at(1), "wrong arc count");
    first.resize(n + 1);
    for (size_t i = 2; i < a.size(); i += 3) {
      U u = a[i], v = a[i + 1], w = a[i + 2];
      require(u < n && v < n && u != v && w && w < inf_weight, "bad arc");
      require(tail.empty() || pair(tail.back(), head.back()) < pair(u, v),
              "noncanonical");
      tail.push_back(u);
      head.push_back(v);
      weight.push_back(w);
      first[u + 1]++;
    }
    for (U i = 0; i < n; i++)
      first[i + 1] += first[i];
    auto co = read_records<int32_t>(root + "/coords.bin");
    require(co.size() == 2ull * n, "coordinate count");
    for (U i = 0; i < n; i++) {
      lon.push_back(co[i * 2] / 1e6f);
      lat.push_back(co[i * 2 + 1] / 1e6f);
    }
  }
  void check(U s, U t, D cost, const U *path, size_t length) const {
    if (!length) {
      require(cost == UINT64_MAX, "missing path");
      return;
    }
    require(length <= n && path[0] == s && path[length - 1] == t,
            "bad endpoints");
    D sum = 0;
    for (size_t i = 1; i < length; ++i) {
      const U u = path[i - 1], v = path[i];
      require(u < n && v < n, "bad path ID");
      auto end = head.begin() + first[u + 1];
      auto it = lower_bound(head.begin() + first[u], end, v);
      require(it != end && *it == v, "nonedge");
      sum += weight[it - head.begin()];
    }
    require(sum == cost, "wrong path weight");
  }
};

struct Answer {
  D cost;
  vector<U> owned;
  const U *data = nullptr;
  size_t size = 0;
};
D ns(Clock::time_point t) {
  return chrono::duration_cast<chrono::nanoseconds>(Clock::now() - t).count();
}

struct Run {
  string root, name, out;
  bool timed;
  ofstream certificate;
  vector<D> work;

  void stage(const string &key, Clock::time_point t) {
    if (timed)
      cout << "stage " << key << " " << ns(t) << "\n";
  }
  template <class F> void serve(const Network &g, size_t arcs, F query) {
    cout << "ready " << arcs << endl;
    string op, group, type;
    while (cin >> op && op != "quit" && cin >> group >> type) {
      if (op == "clock") {
        vector<D> delta(1024);
        for (auto &d : delta)
          d = ns(Clock::now());
        sort(delta.begin(), delta.end());
        cout << "clock " << delta[511] << endl;
        continue;
      }
      auto pairs = read_records<U>(root + "/" + group + ".bin");
      require(!pairs.empty() && pairs.size() % 2 == 0 &&
                  *max_element(pairs.begin(), pairs.end()) < g.n,
              "bad pairs");
      if (op == "first")
        pairs.resize(2);
      bool path = type == "path";
      vector<D> samples;
      samples.reserve(pairs.size() / 2);
      if (op == "check") {
        if (!timed && name.rfind("blood", 0) == 0) {
          certificate.open(out + ".routes", ios::binary);
          work.assign(7, 0);
        }
        for (size_t i = 0; i < pairs.size(); i += 2) {
          auto s = pairs[i], t = pairs[i + 1];
          auto a = query(s, t, path);
          if (path)
            g.check(s, t, a.cost, a.data ? a.data : a.owned.data(),
                    a.data ? a.size : a.owned.size());
          samples.push_back(a.cost);
        }
        if (certificate.is_open()) {
          certificate.close();
          require(bool(certificate), "cannot save certificate");
          save(out + ".work", work);
        }
        save(out + ".costs", samples);
        cout << "checked " << samples.size() << endl;
      } else {
        require(timed, "measurement disabled");
        bool stamp = op == "time" || op == "first";
        auto start = Clock::now();
        for (size_t i = 0; i < pairs.size(); i += 2) {
          const auto s = pairs[i], t = pairs[i + 1];
          auto begin = stamp ? Clock::now() : Clock::time_point{};
          auto answer = query(s, t, path);
          asm volatile("" : : "g"(&answer) : "memory");
          if (stamp)
            samples.push_back(ns(begin));
        }
        const auto elapsed = ns(start);
        save(out + ".times", samples);
        cout << "done " << elapsed << " " << pairs.size() / 2 << endl;
      }
    }
  }

  template <class Q> void routingkit(const Network &g, size_t arcs, Q &q) {
    serve(g, arcs, [&](U s, U t, bool path) {
      q.reset().add_source(s).add_target(t).run();
      auto cost = q.get_distance();
      return Answer{cost == inf_weight ? UINT64_MAX : D(cost),
                    path ? q.get_node_path() : vector<U>()};
    });
  }
};

#include "kernel.h"
using Validator = decltype(&ch_validate_packed);
using Route = decltype(&ch_route_packed);
#ifdef SPLIT
using Label = ch_query_Hot;
constexpr U heap_factor = 2;
#else
using Label = graph_csr_Label;
constexpr U heap_factor = 1;
#endif
#define BUF(x) x.data(), x.size()

void blood(Run &run, const Network &g) {
  auto begin = Clock::now();
  const char *file = getenv("ROUTER_KERNEL");
  require(file && *file, "missing ROUTER_KERNEL");
  void *lib = dlopen(file, RTLD_NOW | RTLD_LOCAL);
  if (!lib)
    throw runtime_error(dlerror());
  auto validate = reinterpret_cast<Validator>(dlsym(lib, "ch_validate_packed"));
  auto route = reinterpret_cast<Route>(dlsym(lib, "ch_route_packed"));
  auto layout = reinterpret_cast<U (*)()>(dlsym(lib, "ch_layout_ok"));
  require(validate && route && layout && layout() == 1, "ABI mismatch");
  auto data = read_records<uint8_t>(run.root + "/roads.ch01");
  U n = g.n;
  require(validate(BUF(data), nullptr, 0, nullptr, 0, UINT32_MAX, UINT32_MAX) ==
              1,
          "invalid CH01");
  auto header_word = [&](int i) {
    U result;
    __builtin_memcpy(&result, data.data() + i, 4);
    return result;
  };
  require(header_word(12) == n, "node count mismatch");
  vector<Label> f(n), b(n);
  vector<U> fq(heap_factor * n), bq(heap_factor * n), chain(n), stack(n),
      emitted(n), epoch(1), nodes(n), edges(n);
  vector<D> header(run.timed ? 4 : 11);
  run.stage("load", begin);
  U mode =
      run.name.size() >= 4 && run.name.substr(run.name.size() - 4) == "-off"
          ? 0
          : 1;
  run.serve(g, header_word(20), [&](U s, U t, bool path) {
    auto status = route(BUF(data), s, t, mode + (path ? 0 : 2), BUF(f), BUF(b),
                        BUF(fq), BUF(bq), BUF(chain), BUF(stack), BUF(emitted),
                        BUF(epoch), BUF(nodes), BUF(edges), BUF(header));
    require((status == 1 || status == 2) && header[2] <= n, "kernel error");
    if (!run.timed) {
      require(header[3] == (header[2] ? header[2] - 1 : 0) &&
                  (path || header[2] == 0),
              "bad lengths");
      U info[] = {U(header[1]), U(header[2])};
      auto &cert = run.certificate;
      cert.write(reinterpret_cast<const char *>(header.data()), 8);
      cert.write(reinterpret_cast<const char *>(info), 8);
      cert.write(reinterpret_cast<const char *>(nodes.data()), header[2] * 4);
      cert.write(reinterpret_cast<const char *>(edges.data()), header[3] * 4);
      for (size_t j = 0; j < 7; ++j)
        run.work[j] += header[j + 4];
    }
    return Answer{header[0], {}, nodes.data(), size_t(header[2])};
  });
  dlclose(lib);
}

int main(int argc, char **argv) {
  require(argc == 5, "expected directory, engine, output and stage");
  Run r{argv[1], argv[2], argv[3], string(argv[4]) == "bench"};
  Network g(r.root);
  if (r.name.rfind("blood", 0) == 0) {
    blood(r, g);
    return 0;
  }
  auto start = Clock::now();
  if (r.name == "rk") {
    auto ch = ContractionHierarchy::build(g.n, g.tail, g.head, g.weight);
    r.stage("build", start);
    check_contraction_hierarchy_for_errors(ch);
    auto serial = Clock::now();
    ch.save_file(r.out);
    r.stage("serialize", serial);
    ContractionHierarchyQuery q(ch);
    r.routingkit(g, ch.forward.head.size() + ch.backward.head.size(), q);
    return 0;
  }
  const bool shared =
      r.name == "rk-cch-common" || r.name == "rk-perfect-common";
  auto order = shared
                   ? read_records<U>(r.root + "/common.bin")
                   : compute_nested_node_dissection_order_using_inertial_flow(
                         g.n, g.tail, g.head, g.lat, g.lon);
  r.stage("order", start);
  if (r.name == "order") {
    save(r.root + "/order.bin", order);
    return 0;
  }
  require(shared || order == read_records<U>(r.root + "/order.bin"),
          "different common order");
  start = Clock::now();
  CustomizableContractionHierarchy topology(order, g.tail, g.head);
  r.stage("build", start);
  start = Clock::now();
  CustomizableContractionHierarchyMetric metric(topology, g.weight);
  metric.customize();
  if (r.name == "rk-perfect" || r.name == "rk-perfect-common") {
    auto ch = metric.build_contraction_hierarchy_using_perfect_witness_search();
    r.stage("customize", start);
    check_contraction_hierarchy_for_errors(ch);
    auto serial = Clock::now();
    ch.save_file(r.out);
    r.stage("serialize", serial);
    ContractionHierarchyQuery q(ch);
    r.routingkit(g, ch.forward.head.size() + ch.backward.head.size(), q);
  } else {
    require(r.name == "rk-cch" || r.name == "rk-cch-common", "unknown engine");
    r.stage("customize", start);
    auto serial = Clock::now();
    {
      ofstream out(r.out, ios::binary);
      for (auto list : {&order, &topology.up_first_out, &topology.up_head,
                        &metric.forward, &metric.backward})
        write_data(out, *list);
    }
    r.stage("serialize", serial);
    CustomizableContractionHierarchyQuery q(metric);
    r.routingkit(g, topology.cch_arc_count(), q);
  }
}
