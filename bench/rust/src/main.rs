use cch_rs::CchGraph;
use faster_paths::{
    contraction_hierarchy::{ContractionHierarchyPathfinder, contract_graph_parallel},
    graph::WeightedEdge,
    path::Query,
    pathfinder::ShortestPathFinder,
};
use rust_road_router::{
    algo::{
        QueryServer,
        customizable_contraction_hierarchy::{query::Server, *},
    },
    datastr::{graph::OwnedGraph, node_order::NodeOrder},
};
use std::{
    env, fs,
    hint::black_box,
    io::{self, BufRead, Write},
    path::{Path, PathBuf},
    time::Instant,
};

struct Graph {
    g: cch::graph::Graph,
    tail: Vec<u32>,
    x: Vec<f32>,
    y: Vec<f32>,
}

impl CchGraph for Graph {
    fn num_nodes(&self) -> usize {
        self.g.node_count()
    }
    fn num_edges(&self) -> usize {
        self.g.arc_count()
    }
    fn first_out(&self) -> &[u32] {
        &self.g.first_out
    }
    fn head(&self) -> &[u32] {
        &self.g.head
    }
    fn x(&self, i: u32) -> f32 {
        self.x[i as usize]
    }
    fn y(&self, i: u32) -> f32 {
        self.y[i as usize]
    }
}

fn words(file: &Path) -> Vec<u32> {
    let data = fs::read(file).unwrap();
    assert_eq!(data.len() % 4, 0);
    data.chunks_exact(4)
        .map(|x| u32::from_le_bytes(x.try_into().unwrap()))
        .collect()
}

impl Graph {
    fn read(dir: &Path) -> Graph {
        let data = words(&dir.join("graph.bin"));
        let n = data[0] as usize;
        let m = data[1] as usize;
        assert_eq!(data.len(), 2 + 3 * m);
        let mut g = cch::graph::Graph {
            first_out: vec![0; n + 1],
            head: Vec::with_capacity(m),
            weight: Vec::with_capacity(m),
        };
        let mut tail = Vec::with_capacity(m);
        let mut last = None;
        for e in data[2..].chunks_exact(3) {
            assert!(e[0] < data[0] && e[1] < data[0] && e[0] != e[1] && e[2] > 0);
            assert!(last < Some((e[0], e[1])));
            last = Some((e[0], e[1]));
            tail.push(e[0]);
            g.first_out[e[0] as usize + 1] += 1;
            g.head.push(e[1]);
            g.weight.push(e[2]);
        }
        for i in 1..=n {
            g.first_out[i] += g.first_out[i - 1]
        }
        let coords = words(&dir.join("coords.bin"));
        assert_eq!(coords.len(), 2 * n);
        let (x, y) = coords
            .chunks_exact(2)
            .map(|v| (v[0] as i32 as f32 / 1e6, v[1] as i32 as f32 / 1e6))
            .unzip();
        Graph { g, tail, x, y }
    }
    fn verify(&self, a: u32, b: u32, path: &[u32]) -> u64 {
        if path.is_empty() {
            return u64::MAX;
        }
        assert_eq!(path[0], a);
        assert_eq!(path.last(), Some(&b));
        assert!(path.len() <= self.num_nodes());
        path.windows(2)
            .map(|p| {
                let u = p[0] as usize;
                let lo = self.g.first_out[u] as usize;
                let hi = self.g.first_out[u + 1] as usize;
                let found = self.g.head[lo..hi]
                    .binary_search(&p[1])
                    .expect("non-edge in unpacked path");
                self.g.weight[lo + found] as u64
            })
            .sum()
    }
}

// Validate the native path type outside timing. In particular fast_paths
// returns usize IDs and must not pay for an extra copy to a Vec<u32>.
trait Outcome {
    fn checked(self) -> (u64, Vec<u32>);
}
impl Outcome for (u64, Vec<u32>) {
    fn checked(self) -> (u64, Vec<u32>) {
        self
    }
}
impl Outcome for Option<fast_paths::ShortestPath> {
    fn checked(self) -> (u64, Vec<u32>) {
        match self {
            Some(p) => (
                p.get_weight() as u64,
                p.get_nodes()
                    .iter()
                    .map(|&u| u.try_into().unwrap())
                    .collect(),
            ),
            None => (u64::MAX, vec![]),
        }
    }
}

struct Run {
    root: PathBuf,
    name: String,
    out: PathBuf,
    timed: bool,
}
impl Run {
    fn stage(&self, name: &str, start: Instant) {
        if self.timed {
            println!("stage {name} {}", start.elapsed().as_nanos())
        }
    }
    fn save(&self, values: &[&[u32]]) {
        let mut f = io::BufWriter::new(fs::File::create(&self.out).unwrap());
        for list in values {
            f.write_all(&(list.len() as u64).to_le_bytes()).unwrap();
            for v in *list {
                f.write_all(&v.to_le_bytes()).unwrap()
            }
        }
        f.flush().unwrap();
    }
    fn serve<T: Outcome, F: FnMut(u32, u32, bool) -> T>(
        &self,
        g: &Graph,
        arcs: usize,
        mut find: F,
    ) {
        println!("ready {arcs}");
        let mut times = Vec::new();
        for line in io::stdin().lock().lines() {
            let text = line.unwrap();
            if text == "quit" {
                break;
            }
            let mut args = text.split_whitespace();
            let action = args.next().unwrap();
            let file = args.next().unwrap();
            let path = args.next().unwrap() == "path";
            let data = words(&self.root.join(format!("{file}.bin")));
            assert_eq!(data.len() % 2, 0);
            assert!(data.iter().all(|&u| u < g.num_nodes() as u32));
            let count = data.len() / 2;
            times.clear();
            times.reserve(count);
            if action == "check" {
                let mut result = Vec::with_capacity(8 * count);
                for p in data.chunks_exact(2) {
                    let (mut cost, nodes) = find(p[0], p[1], path).checked();
                    if path {
                        let sum = g.verify(p[0], p[1], &nodes);
                        if self.name.starts_with("rode") {
                            cost = sum
                        } else {
                            assert_eq!(sum, cost)
                        }
                    }
                    result.extend_from_slice(&cost.to_le_bytes());
                }
                fs::write(self.out.with_extension("costs"), result).unwrap();
                println!("checked {count}");
            } else {
                assert!(self.timed);
                let stamp = action == "time";
                let begin = Instant::now();
                for p in data.chunks_exact(2) {
                    let t = stamp.then(Instant::now);
                    let r = black_box(find(p[0], p[1], path));
                    if let Some(t) = t {
                        times.push(t.elapsed().as_nanos() as u64);
                    }
                    drop(r);
                }
                let elapsed = begin.elapsed().as_nanos();
                let mut bytes = Vec::with_capacity(times.len() * 8);
                for v in &times {
                    bytes.extend_from_slice(&v.to_le_bytes());
                }
                fs::write(self.out.with_extension("times"), bytes).unwrap();
                println!("done {elapsed} {count}");
            }
        }
    }
}

fn kit_run<C: Customized>(r: &Run, g: &Graph, custom: C, started: Instant) {
    r.stage("customize", started);
    let f = custom.forward_graph();
    let b = custom.backward_graph();
    let count = f.head().len() + b.head().len();
    r.save(&[
        custom.cch().node_order().order(),
        f.first_out(),
        f.head(),
        f.weight(),
        b.first_out(),
        b.head(),
        b.weight(),
    ]);
    let mut calc = Server::new(custom);
    r.serve(g, count, |s, t, path| {
        let mut answer = calc.query(rust_road_router::algo::Query { from: s, to: t });
        let d = answer.distance().map(u64::from).unwrap_or(u64::MAX);
        (
            d,
            if path {
                answer.node_path().unwrap_or_default()
            } else {
                vec![]
            },
        )
    })
}

fn main() {
    let args: Vec<_> = env::args().collect();
    let r = Run {
        root: PathBuf::from(&args[1]),
        name: args[2].clone(),
        out: PathBuf::from(&args[3]),
        timed: args[4] == "bench",
    };
    let g = Graph::read(&r.root);
    let n = g.num_nodes();
    let start = Instant::now();
    let common = r.name.ends_with("-common");
    let base = r.name.trim_end_matches("-common");
    match base {
        "fast" => {
            let mut raw = fast_paths::InputGraph::new();
            for i in 0..g.num_edges() {
                raw.add_edge(
                    g.tail[i] as usize,
                    g.g.head[i] as usize,
                    g.g.weight[i] as usize,
                );
            }
            raw.freeze();
            let ch = fast_paths::prepare(&raw);
            r.stage("build", start);
            assert_eq!(ch.get_num_nodes(), n);
            fs::write(&r.out, bincode::serialize(&ch).unwrap()).unwrap();
            let mut calc = fast_paths::create_calculator(&ch);
            r.serve(
                &g,
                ch.get_num_in_edges() + ch.get_num_out_edges(),
                |a, b, path| {
                    assert!(path);
                    calc.calc_path(&ch, a as usize, b as usize)
                },
            );
        }
        "faster" => {
            let es: Vec<_> = (0..g.num_edges())
                .map(|i| WeightedEdge {
                    tail: g.tail[i],
                    head: g.g.head[i],
                    weight: u64::from(g.g.weight[i]),
                })
                .collect();
            let ch = contract_graph_parallel(&es);
            r.stage("build", start);
            assert_eq!(ch.num_vertices(), n);
            fs::write(&r.out, bincode::serialize(&ch).unwrap()).unwrap();
            let mut calc = ContractionHierarchyPathfinder::new(&ch);
            r.serve(&g, ch.num_edges(), |s, t, path| {
                let q = Query {
                    source: s,
                    target: t,
                };
                if path {
                    calc.path(&q)
                        .map(|p| (p.distance, p.vertices))
                        .unwrap_or((u64::MAX, vec![]))
                } else {
                    (calc.distance(&q).unwrap_or(u64::MAX), vec![])
                }
            });
        }
        "rode" => {
            let order = if common {
                words(&r.root.join("common.bin"))
            } else {
                cch::inertial_order(n as u32, &g.tail, &g.g.head, &g.y, &g.x)
            };
            r.stage("order", start);
            let t = Instant::now();
            let ch = cch::Cch::build(&g.g, &order);
            r.stage("build", t);
            let t = Instant::now();
            let metric = ch.customize(&g.g.weight);
            r.stage("customize", t);
            r.save(&[
                &order,
                &ch.up_first_out,
                &ch.up_head,
                &metric.forward,
                &metric.backward,
            ]);
            let cv = ch.view();
            let mv = metric.view();
            let mut calc = cch::PathQuery::new(&cv);
            r.serve(&g, ch.cch_arc_count(), |s, t, path| {
                assert!(path);
                (0, calc.path(&mv, s, t).unwrap_or_default())
            });
        }
        "rs" => {
            let ranks = if common {
                let mut rank = vec![0; n];
                for (i, u) in words(&r.root.join("common.bin")).into_iter().enumerate() {
                    rank[u as usize] = i as u32;
                }
                rank
            } else {
                cch_rs::Cch::get_metis_order(&g)
            };
            r.stage("order", start);
            let t = Instant::now();
            let mut order = vec![0; n];
            for (u, &rank) in ranks.iter().enumerate() {
                order[rank as usize] = u as u32;
            }
            let topology = cch_rs::Cch::contract(&ranks, &g);
            let weight_map = cch_rs::cch::customize::WeightMap::build(&g, &ranks, &topology);
            let scheduler = topology.build_scheduler();
            let ch = cch_rs::Cch {
                topology,
                weight_map,
                scheduler,
                ranks,
                order,
            };
            r.stage("build", t);
            let w: Vec<_> =
                g.g.weight
                    .iter()
                    .map(|&v| {
                        assert!(v <= 16777216);
                        v as f32
                    })
                    .collect();
            let t = Instant::now();
            let profile = ch.build_profile(&w);
            r.stage("customize", t);
            let bits = |v: &[f32]| v.iter().map(|x| x.to_bits()).collect::<Vec<_>>();
            r.save(&[
                &ch.order,
                &ch.topology.first_out,
                &ch.topology.head,
                &bits(&profile.weights.up),
                &bits(&profile.weights.down),
            ]);
            let mut calc = cch_rs::cch::query::Query::new(n);
            r.serve(&g, ch.topology.head.len(), |s, t, path| {
                match ch.query(&mut calc, &profile.weights, s, t) {
                    Some(a) => {
                        assert!(
                            a.distance >= 0.0
                                && a.distance <= 16777216.0
                                && a.distance.fract() == 0.0
                        );
                        let nodes = if path {
                            ch.query_path(&calc, &profile.shortcuts, &a)
                        } else {
                            vec![]
                        };
                        (a.distance as u64, nodes)
                    }
                    None => (u64::MAX, vec![]),
                }
            });
        }
        "kit" | "kit-perfect" | "kit-directed" => {
            let order = NodeOrder::from_node_order(words(&r.root.join(if common {
                "common.bin"
            } else {
                "order.bin"
            })));
            let graph =
                OwnedGraph::new(g.g.first_out.clone(), g.g.head.clone(), g.g.weight.clone());
            r.stage("order-input", start);
            let t = Instant::now();
            let structure = if common {
                contract(&graph, order)
            } else {
                CCH::fix_order_and_build(&graph, order)
            };
            r.stage("build", t);
            let t = Instant::now();
            if common {
                assert_eq!(
                    structure.node_order().order(),
                    words(&r.root.join("common.bin"))
                );
            } else if base == "kit" && !r.timed {
                let p = structure
                    .node_order()
                    .order()
                    .iter()
                    .flat_map(|x| x.to_le_bytes())
                    .collect::<Vec<_>>();
                fs::write(r.root.join("common.bin"), p).unwrap();
            }
            if base == "kit-directed" {
                let directed = structure.to_directed_cch();
                kit_run(
                    &r,
                    &g,
                    customize_directed_perfect(customize_directed(&directed, &graph)),
                    t,
                );
            } else if base == "kit-perfect" {
                kit_run(&r, &g, customize_perfect(customize(&structure, &graph)), t);
            } else {
                kit_run(&r, &g, customize(&structure, &graph), t);
            }
        }
        _ => panic!("unknown engine"),
    }
}
