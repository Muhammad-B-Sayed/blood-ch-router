# Regional measurements

CPU AMD Ryzen 9 8945HS w/ Radeon 780M Graphics. Linux 7.3.10-6-omarchy. The selected native CH configuration was `blood-four`.

blood 0.0.25 (store vintage #e480e909) / rustc 1.99.0-nightly (d453bdd8f 2026-08-14) / c++ (GCC) 16.2.1 20260810 / clang version 23.1.5 / v26.13.0 / Python 3.14.10

All query times are microseconds unless marked otherwise. Each statistic is the lower median of the same statistic across balanced passes. Batch mean uses separate whole-pass clocks. The trip groups have 10,000 random pairs or 256 at each Dijkstra rank.

The two hub rows use additional per-vertex indexes. The KIT perfect row applies only to symmetric graphs. Rodeapps returns nodes alone. See the [method](BENCHMARK.md), [engine names](RIVALS.md), [Rust build notes](RUST_BENCH.md) and [samples](../bench/results/).

Some late passes took longer, especially the NY full routes grouped by rank and the BAY common-order routes. All passes remain in the aggregates. The median range shows the spread on the 10,000-trip set. The [interrupted run](../bench/results/interrupted) contributes no samples.

## Tuning

Each cell shows the median paired saving in percent and the number of wins out of nine. Negative values mean the candidate took longer. See the raw passes for repeated borderline losses.

| Change | NY-distance | NY-path | BAY-distance | BAY-path |
|---|---:|---:|---:|---:|
| off | -25.25% / 0 | -12.84% / 0 | -17.14% / 0 | -7.17% / 0 |
| four | 4.79% / 8 | 1.14% / 6 | 4.26% / 8 | 3.24% / 8 |
| split | -2.38% / 3 | 0.03% / 5 | -3.09% / 0 | -2.20% / 1 |
| split repeat | -2.43% / 0 | n/a | -3.64% / 2 | -10.14% / 2 |
| lean | -1.09% / 4 | -1.74% / 4 | -0.65% / 4 | -0.64% / 4 |
| confirmation | 2.74% / 8 | 4.83% / 8 | 5.06% / 8 | 4.64% / 7 |

## NY

### CH and CCH, per-engine order, distance

| Engine | Median | Mean | p95 | p99 | Batch mean | Median range | Passes |
|---|---:|---:|---:|---:|---:|---:|---:|
| blood-four | 19.527 | 19.919 | 29.475 | 35.005 | 19.949 | 19.146 to 25.639 | 24 |
| wasm | 22.722 | 23.417 | 34.395 | 40.806 | 23.231 | 22.341 to 39.424 | 24 |
| rk | 10.620 | 11.188 | 17.694 | 22.162 | 11.017 | 10.229 to 15.229 | 24 |
| rk-cch | 10.971 | 11.491 | 18.084 | 21.290 | 11.425 | 10.660 to 13.947 | 24 |
| rk-perfect | 20.388 | 21.088 | 32.852 | 39.765 | 21.133 | 19.877 to 25.878 | 24 |
| faster | 39.244 | 40.388 | 65.362 | 78.337 | 40.529 | 38.261 to 50.585 | 24 |
| rs | 17.203 | 17.557 | 26.089 | 30.006 | 17.532 | 17.022 to 17.793 | 24 |
| kit | 10.960 | 11.457 | 18.574 | 21.881 | 11.516 | 10.760 to 12.744 | 24 |
| kit-perfect | 7.834 | 8.052 | 12.233 | 14.548 | 8.063 | 7.644 to 9.307 | 24 |
| kit-directed | 8.045 | 8.312 | 12.674 | 15.078 | 8.249 | 7.845 to 8.977 | 24 |

| Engine | 64 median | 64 p95 | 4,096 median | 4,096 p95 | 65,536 median | 65,536 p95 |
|---|---:|---:|---:|---:|---:|---:|
| blood-four | 2.926 | 5.410 | 9.779 | 18.875 | 18.655 | 28.733 |
| wasm | 3.626 | 6.693 | 11.652 | 22.191 | 21.861 | 33.713 |
| rk | 2.364 | 4.378 | 6.582 | 12.703 | 10.740 | 17.793 |
| rk-cch | 10.390 | 21.891 | 10.820 | 19.777 | 12.062 | 18.986 |
| rk-perfect | 2.956 | 5.720 | 10.841 | 20.128 | 21.540 | 35.065 |
| faster | 4.469 | 9.057 | 18.004 | 42.290 | 35.787 | 65.183 |
| rs | 15.790 | 28.684 | 16.671 | 27.973 | 18.625 | 27.652 |
| kit | 2.104 | 5.451 | 7.264 | 15.849 | 12.423 | 19.998 |
| kit-perfect | 2.014 | 4.388 | 5.530 | 10.199 | 8.576 | 13.545 |
| kit-directed | 2.044 | 4.399 | 5.521 | 10.269 | 8.636 | 13.465 |

### Optional hub labels, distance

| Engine | Median | Mean | p95 | p99 | Batch mean | Median range | Passes |
|---|---:|---:|---:|---:|---:|---:|---:|
| hub | 0.752 | 0.781 | 1.052 | 1.262 | 0.769 | 0.742 to 0.822 | 24 |
| faster-hub | 0.692 | 0.709 | 0.892 | 1.022 | 0.694 | 0.681 to 0.731 | 24 |

| Engine | 64 median | 64 p95 | 4,096 median | 4,096 p95 | 65,536 median | 65,536 p95 |
|---|---:|---:|---:|---:|---:|---:|
| hub | 0.742 | 1.002 | 0.861 | 1.182 | 0.942 | 1.233 |
| faster-hub | 0.622 | 0.852 | 0.651 | 0.902 | 0.632 | 0.862 |

### CH and CCH, per-engine order, path

| Engine | Median | Mean | p95 | p99 | Batch mean | Median range | Passes |
|---|---:|---:|---:|---:|---:|---:|---:|
| blood-four | 34.996 | 34.836 | 49.193 | 57.257 | 33.918 | 33.453 to 42.881 | 28 |
| wasm | 44.033 | 44.045 | 60.483 | 70.292 | 44.851 | 43.251 to 60.193 | 28 |
| rk | 15.780 | 16.114 | 23.674 | 28.443 | 16.340 | 15.338 to 21.891 | 28 |
| rk-cch | 38.192 | 38.621 | 57.858 | 66.775 | 38.088 | 37.079 to 44.474 | 28 |
| rk-perfect | 26.489 | 27.011 | 40.225 | 48.070 | 26.821 | 25.788 to 33.532 | 28 |
| fast | 24.045 | 24.248 | 34.635 | 40.867 | 24.067 | 23.464 to 31.219 | 28 |
| faster | 51.768 | 52.184 | 80.501 | 95.970 | 52.616 | 50.445 to 72.616 | 28 |
| rode | 39.654 | 39.865 | 59.973 | 68.298 | 39.717 | 38.763 to 46.397 | 28 |
| rs | 28.954 | 29.071 | 39.374 | 44.794 | 29.278 | 28.463 to 33.112 | 28 |
| kit | 21.481 | 21.752 | 30.808 | 36.248 | 21.513 | 20.829 to 24.416 | 28 |
| kit-perfect | 16.921 | 17.025 | 23.744 | 27.922 | 16.965 | 16.361 to 22.963 | 28 |
| kit-directed | 16.892 | 17.100 | 24.085 | 28.574 | 17.129 | 16.551 to 21.971 | 28 |

| Engine | 64 median | 64 p95 | 4,096 median | 4,096 p95 | 65,536 median | 65,536 p95 |
|---|---:|---:|---:|---:|---:|---:|
| blood-four | 4.047 | 7.023 | 15.479 | 24.215 | 30.126 | 43.321 |
| wasm | 5.090 | 8.526 | 19.376 | 30.036 | 38.132 | 52.538 |
| rk | 2.785 | 5.019 | 8.456 | 14.958 | 14.688 | 22.041 |
| rk-cch | 11.893 | 23.484 | 17.773 | 27.542 | 32.721 | 46.196 |
| rk-perfect | 3.546 | 6.683 | 13.225 | 23.234 | 26.329 | 41.247 |
| fast | 3.867 | 7.054 | 13.245 | 23.273 | 22.442 | 33.172 |
| faster | 5.079 | 9.608 | 22.392 | 47.399 | 46.918 | 79.219 |
| rode | 12.133 | 24.316 | 18.074 | 29.145 | 34.074 | 47.389 |
| rs | 16.411 | 28.864 | 20.469 | 32.390 | 27.752 | 37.951 |
| kit | 2.976 | 6.993 | 11.622 | 20.268 | 21.891 | 31.790 |
| kit-perfect | 2.825 | 5.651 | 9.017 | 14.507 | 16.010 | 22.863 |
| kit-directed | 2.936 | 5.881 | 9.158 | 14.508 | 16.161 | 23.033 |

### Optional hub labels, path

| Engine | Median | Mean | p95 | p99 | Batch mean | Median range | Passes |
|---|---:|---:|---:|---:|---:|---:|---:|
| hub | 3.076 | 3.156 | 4.077 | 5.861 | 3.045 | 3.025 to 4.409 | 28 |
| faster-hub | 10.790 | 11.157 | 18.124 | 22.051 | 11.243 | 10.620 to 15.669 | 28 |

| Engine | 64 median | 64 p95 | 4,096 median | 4,096 p95 | 65,536 median | 65,536 p95 |
|---|---:|---:|---:|---:|---:|---:|
| hub | 1.383 | 2.184 | 2.514 | 4.058 | 3.466 | 5.721 |
| faster-hub | 1.533 | 2.294 | 4.558 | 8.556 | 8.787 | 13.615 |

### CH and CCH, common cch order, distance

| Engine | Median | Mean | p95 | p99 | Batch mean | Median range | Passes |
|---|---:|---:|---:|---:|---:|---:|---:|
| rs-common | 12.514 | 13.143 | 21.490 | 25.257 | 13.192 | 12.414 to 13.666 | 12 |
| rk-cch-common | 10.871 | 11.377 | 17.933 | 20.999 | 11.320 | 10.721 to 11.742 | 12 |
| rk-perfect-common | 20.489 | 21.161 | 32.962 | 40.075 | 20.939 | 20.008 to 22.182 | 12 |
| kit | 10.810 | 11.285 | 18.304 | 21.511 | 11.309 | 10.720 to 11.852 | 12 |
| kit-perfect | 7.765 | 7.989 | 12.233 | 14.527 | 8.034 | 7.615 to 9.297 | 12 |
| kit-directed | 7.835 | 8.092 | 12.394 | 14.718 | 8.155 | 7.804 to 9.458 | 12 |

| Engine | 64 median | 64 p95 | 4,096 median | 4,096 p95 | 65,536 median | 65,536 p95 |
|---|---:|---:|---:|---:|---:|---:|
| rs-common | 11.922 | 26.329 | 12.414 | 23.494 | 13.917 | 22.663 |
| rk-cch-common | 10.299 | 22.102 | 10.840 | 19.707 | 11.982 | 18.545 |
| rk-perfect-common | 2.935 | 5.600 | 10.851 | 19.657 | 21.410 | 34.444 |
| kit | 2.064 | 5.461 | 7.244 | 15.830 | 12.423 | 19.927 |
| kit-perfect | 2.003 | 4.288 | 5.550 | 10.340 | 8.577 | 13.686 |
| kit-directed | 2.014 | 4.659 | 5.501 | 10.430 | 8.626 | 13.526 |

### CH and CCH, common cch order, path

| Engine | Median | Mean | p95 | p99 | Batch mean | Median range | Passes |
|---|---:|---:|---:|---:|---:|---:|---:|
| rode-common | 40.716 | 40.793 | 61.084 | 69.350 | 40.762 | 40.336 to 43.071 | 14 |
| rs-common | 23.644 | 24.048 | 33.803 | 38.983 | 23.880 | 23.284 to 24.657 | 14 |
| rk-cch-common | 38.893 | 39.074 | 58.189 | 65.834 | 38.949 | 38.472 to 39.864 | 14 |
| rk-perfect-common | 26.630 | 27.127 | 39.694 | 47.179 | 27.108 | 26.450 to 29.014 | 14 |
| kit | 20.989 | 21.157 | 29.846 | 34.875 | 21.158 | 20.849 to 22.452 | 14 |
| kit-perfect | 16.722 | 16.813 | 23.354 | 26.931 | 16.729 | 16.360 to 16.992 | 14 |
| kit-directed | 16.662 | 16.766 | 23.203 | 26.790 | 16.757 | 16.380 to 17.443 | 14 |

| Engine | 64 median | 64 p95 | 4,096 median | 4,096 p95 | 65,536 median | 65,536 p95 |
|---|---:|---:|---:|---:|---:|---:|
| rode-common | 12.303 | 24.616 | 18.324 | 29.045 | 34.445 | 48.270 |
| rs-common | 12.643 | 27.091 | 15.829 | 26.980 | 22.533 | 33.904 |
| rk-cch-common | 12.123 | 23.444 | 17.994 | 27.622 | 33.483 | 46.838 |
| rk-perfect-common | 3.507 | 6.592 | 13.395 | 23.033 | 26.550 | 41.398 |
| kit | 2.945 | 6.753 | 11.492 | 20.058 | 21.550 | 31.469 |
| kit-perfect | 2.845 | 5.601 | 8.937 | 14.337 | 15.980 | 22.602 |
| kit-directed | 2.886 | 5.470 | 9.057 | 14.487 | 15.780 | 22.552 |

### Preparation and first calls

| Engine | Stages in seconds | Snapshot bytes | Ready MiB | Peak MiB | Clock ns | First distance µs | First path µs |
|---|---:|---:|---:|---:|---:|---:|---:|
| blood-four | load 0.1923 | 65,903,744 | 99.6 | 99.6 | 20 | 63.660 | 57.147 |
| fast | build 6.0485, serialize 0.0344 | 62,829,848 | 200.9 | 206.6 | 20 | n/a | 113.774 |
| faster | build 2.6764, serialize 0.0435 | 33,254,734 | 155.2 | 167.2 | 20 | 198.292 | 102.262 |
| faster-hub | build 3.0100, labels 5.4613, serialize 1.0387 | 694,589,226 | 1765.3 | 1923.2 | 20 | 1.323 | 40.045 |
| hub | build 4.6719, serialize 0.7669 | 827,882,352 | 869.2 | 869.2 | 20 | 1.754 | 9.388 |
| kit | build 0.1648, customize 0.0570, order-input 0.0030, serialize 0.0147 | 26,064,392 | 134.7 | 134.7 | 20 | 28.153 | 42.339 |
| kit-directed | build 0.1679, customize 0.3567, order-input 0.0027, serialize 0.0110 | 19,723,688 | 255.6 | 255.6 | 20 | 24.186 | 35.196 |
| kit-perfect | build 0.1686, customize 0.1523, order-input 0.0032, serialize 0.0116 | 19,723,688 | 158.7 | 180.4 | 20 | 23.103 | 35.316 |
| rk | build 6.9542, serialize 0.0042 | 27,557,256 | 99.1 | 129.2 | 20 | 45.145 | 28.744 |
| rk-cch | build 0.0868, customize 0.0365, order 5.4183, serialize 0.0020 | 19,283,904 | 87.1 | 87.1 | 20 | 36.288 | 72.216 |
| rk-cch-common | build 0.0986, customize 0.0347, order 0.0001, serialize 0.0021 | 19,283,904 | 89.6 | 89.6 | 20 | 50.935 | 100.388 |
| rk-perfect | build 0.0865, customize 0.2395, order 4.8696, serialize 0.0037 | 36,533,816 | 127.3 | 127.3 | 20 | 62.197 | 39.003 |
| rk-perfect-common | build 0.0973, customize 0.2262, order 0.0001, serialize 0.0056 | 36,533,816 | 124.4 | 124.4 | 20 | 63.058 | 34.915 |
| rode | build 0.1303, customize 0.0432, order 6.6046, serialize 0.0112 | 19,283,224 | 137.1 | 159.4 | 20 | n/a | 127.759 |
| rode-common | build 0.1407, customize 0.0303, order 0.0002, serialize 0.0109 | 19,283,944 | 130.3 | 156.4 | 20 | n/a | 85.750 |
| rs | build 0.0410, customize 0.0574, order 0.6987, serialize 0.0111 | 18,251,368 | 100.5 | 100.5 | 20 | 34.184 | 51.466 |
| rs-common | build 0.0474, customize 0.0498, order 0.0004, serialize 0.0115 | 19,283,944 | 91.9 | 92.0 | 20 | 42.910 | 49.302 |
| wasm | allocateCopy 0.0364, compile 0.0004, instantiate 0.0003, validate 0.4535 | 65,903,744 | 225.1 | 255.0 | 30 | 1,162.151 | 241.393 |

The Wasm layout call took 37 ns on average.

Blood CH preparation took 20.2260 seconds. Packing took 0.2945 seconds.

KIT reads a precomputed RoutingKit order. Its order-input time excludes computing it. RoutingKit spent 4.8696 to 5.4183 seconds on that step here. Shared-order rows also use a prepared permutation. The hub build adds to the 20.5206 seconds for Blood contraction and packing.

### Reference sample of 128 trips from 128 distinct sources

The reference clock measured 20 ns. The packed CH here uses the original binary heap. It is a separate sample from the four-way trial.

| Engine | Median µs | p95 µs |
|---|---:|---:|
| Target-terminating Dijkstra | 11,962.676 | 25,698.629 |
| Packed CH baseline | 23.154 | 35.417 |
| Full-row pkg/graph | 14,215.500 | 16,383.344 |

## BAY

### CH and CCH, per-engine order, distance

| Engine | Median | Mean | p95 | p99 | Batch mean | Median range | Passes |
|---|---:|---:|---:|---:|---:|---:|---:|
| blood-four | 12.704 | 13.098 | 19.677 | 24.977 | 13.345 | 11.691 to 17.452 | 24 |
| wasm | 14.888 | 15.419 | 22.933 | 28.683 | 15.631 | 13.986 to 20.198 | 24 |
| rk | 7.905 | 8.372 | 12.714 | 16.000 | 8.538 | 7.264 to 9.628 | 24 |
| rk-cch | 7.003 | 7.481 | 12.112 | 15.348 | 7.253 | 6.342 to 10.039 | 24 |
| rk-perfect | 13.836 | 14.678 | 23.705 | 29.495 | 14.303 | 12.653 to 18.675 | 24 |
| faster | 28.583 | 30.014 | 48.781 | 63.699 | 30.181 | 25.227 to 38.271 | 24 |
| rs | 9.418 | 9.964 | 16.220 | 19.737 | 10.106 | 8.606 to 12.764 | 24 |
| kit | 7.133 | 7.568 | 12.403 | 15.279 | 7.604 | 6.692 to 10.099 | 24 |
| kit-perfect | 5.310 | 5.560 | 8.636 | 10.229 | 5.352 | 4.909 to 6.362 | 24 |
| kit-directed | 5.230 | 5.514 | 8.496 | 10.239 | 5.608 | 4.819 to 6.322 | 24 |

| Engine | 64 median | 64 p95 | 4,096 median | 4,096 p95 | 65,536 median | 65,536 p95 |
|---|---:|---:|---:|---:|---:|---:|
| blood-four | 3.226 | 5.711 | 8.636 | 16.111 | 12.704 | 20.148 |
| wasm | 3.957 | 7.093 | 10.320 | 19.477 | 15.128 | 25.708 |
| rk | 2.555 | 4.558 | 5.851 | 10.680 | 7.795 | 12.714 |
| rk-cch | 6.412 | 12.534 | 6.682 | 12.444 | 7.244 | 10.620 |
| rk-perfect | 2.875 | 5.481 | 8.726 | 17.292 | 13.655 | 23.133 |
| faster | 4.709 | 8.987 | 17.643 | 38.181 | 27.762 | 53.810 |
| rs | 8.716 | 19.155 | 9.137 | 19.657 | 10.089 | 15.889 |
| kit | 1.883 | 4.589 | 5.440 | 10.781 | 7.985 | 11.692 |
| kit-perfect | 1.914 | 3.727 | 4.248 | 8.045 | 5.551 | 8.125 |
| kit-directed | 1.884 | 3.947 | 4.238 | 7.855 | 5.481 | 8.096 |

### Optional hub labels, distance

| Engine | Median | Mean | p95 | p99 | Batch mean | Median range | Passes |
|---|---:|---:|---:|---:|---:|---:|---:|
| hub | 0.671 | 0.694 | 0.972 | 1.132 | 0.656 | 0.631 to 1.052 | 24 |
| faster-hub | 0.642 | 0.656 | 0.852 | 0.962 | 0.622 | 0.611 to 0.982 | 24 |

| Engine | 64 median | 64 p95 | 4,096 median | 4,096 p95 | 65,536 median | 65,536 p95 |
|---|---:|---:|---:|---:|---:|---:|
| hub | 0.671 | 0.952 | 0.782 | 1.072 | 0.832 | 1.112 |
| faster-hub | 0.612 | 0.851 | 0.631 | 0.901 | 0.612 | 0.872 |

### CH and CCH, per-engine order, path

| Engine | Median | Mean | p95 | p99 | Batch mean | Median range | Passes |
|---|---:|---:|---:|---:|---:|---:|---:|
| blood-four | 29.765 | 30.040 | 44.383 | 52.328 | 30.330 | 28.623 to 35.406 | 28 |
| wasm | 39.013 | 40.033 | 58.860 | 70.592 | 39.049 | 36.939 to 50.885 | 28 |
| rk | 12.884 | 12.989 | 18.424 | 21.440 | 13.086 | 12.293 to 18.945 | 28 |
| rk-cch | 33.753 | 34.870 | 57.066 | 66.194 | 35.170 | 32.951 to 38.682 | 28 |
| rk-perfect | 19.406 | 19.778 | 28.774 | 33.833 | 19.946 | 18.545 to 27.341 | 28 |
| fast | 19.126 | 19.394 | 28.143 | 33.222 | 19.408 | 18.584 to 29.595 | 28 |
| faster | 39.824 | 40.308 | 60.343 | 73.287 | 42.512 | 38.752 to 45.805 | 28 |
| rode | 34.975 | 36.175 | 59.701 | 69.550 | 35.599 | 33.713 to 42.980 | 28 |
| rs | 21.330 | 21.794 | 32.531 | 37.770 | 21.852 | 20.789 to 25.016 | 28 |
| kit | 17.903 | 18.139 | 26.319 | 30.727 | 17.891 | 16.951 to 20.438 | 28 |
| kit-perfect | 14.787 | 15.129 | 22.061 | 25.668 | 15.122 | 14.116 to 17.823 | 28 |
| kit-directed | 14.688 | 14.943 | 21.961 | 25.457 | 14.584 | 14.027 to 19.646 | 28 |

| Engine | 64 median | 64 p95 | 4,096 median | 4,096 p95 | 65,536 median | 65,536 p95 |
|---|---:|---:|---:|---:|---:|---:|
| blood-four | 3.496 | 6.022 | 11.802 | 20.267 | 22.221 | 31.238 |
| wasm | 4.709 | 7.814 | 15.238 | 24.726 | 29.124 | 40.295 |
| rk | 2.515 | 4.329 | 6.492 | 10.910 | 10.489 | 15.679 |
| rk-cch | 7.263 | 13.154 | 11.942 | 18.895 | 24.105 | 35.507 |
| rk-perfect | 2.965 | 5.620 | 9.507 | 18.114 | 16.651 | 24.025 |
| fast | 3.256 | 5.871 | 9.668 | 15.900 | 15.319 | 22.382 |
| faster | 4.379 | 8.175 | 17.172 | 32.761 | 30.938 | 51.005 |
| rode | 7.233 | 13.094 | 11.872 | 19.437 | 24.696 | 36.368 |
| rs | 8.586 | 18.224 | 11.622 | 20.979 | 17.623 | 24.636 |
| kit | 2.445 | 4.839 | 8.415 | 14.107 | 14.387 | 20.849 |
| kit-perfect | 2.465 | 4.298 | 6.923 | 11.281 | 11.942 | 17.253 |
| kit-directed | 2.465 | 4.348 | 7.023 | 11.341 | 11.812 | 17.072 |

### Optional hub labels, path

| Engine | Median | Mean | p95 | p99 | Batch mean | Median range | Passes |
|---|---:|---:|---:|---:|---:|---:|---:|
| hub | 3.066 | 3.122 | 4.147 | 5.720 | 3.045 | 3.006 to 3.597 | 28 |
| faster-hub | 12.564 | 13.030 | 21.520 | 26.369 | 13.164 | 12.033 to 16.080 | 28 |

| Engine | 64 median | 64 p95 | 4,096 median | 4,096 p95 | 65,536 median | 65,536 p95 |
|---|---:|---:|---:|---:|---:|---:|
| hub | 1.302 | 2.205 | 2.455 | 4.047 | 3.206 | 6.021 |
| faster-hub | 1.522 | 2.444 | 4.339 | 7.945 | 8.947 | 14.086 |

### CH and CCH, common cch order, distance

| Engine | Median | Mean | p95 | p99 | Batch mean | Median range | Passes |
|---|---:|---:|---:|---:|---:|---:|---:|
| rs-common | 6.953 | 7.435 | 12.333 | 14.887 | 7.430 | 6.903 to 7.504 | 12 |
| rk-cch-common | 6.332 | 6.686 | 10.529 | 12.514 | 6.663 | 6.302 to 6.812 | 12 |
| rk-perfect-common | 12.484 | 13.021 | 20.418 | 24.525 | 13.128 | 12.423 to 13.385 | 12 |
| kit | 6.472 | 6.835 | 11.081 | 13.335 | 6.869 | 6.341 to 6.592 | 12 |
| kit-perfect | 4.829 | 5.064 | 7.784 | 9.307 | 5.050 | 4.759 to 5.350 | 12 |
| kit-directed | 4.799 | 5.026 | 7.684 | 9.137 | 4.959 | 4.729 to 5.370 | 12 |

| Engine | 64 median | 64 p95 | 4,096 median | 4,096 p95 | 65,536 median | 65,536 p95 |
|---|---:|---:|---:|---:|---:|---:|
| rs-common | 6.232 | 13.736 | 6.562 | 12.864 | 7.194 | 11.060 |
| rk-cch-common | 5.841 | 11.401 | 5.981 | 11.261 | 6.583 | 9.508 |
| rk-perfect-common | 2.414 | 4.909 | 7.624 | 14.998 | 12.243 | 18.124 |
| kit | 1.593 | 3.837 | 4.709 | 9.268 | 6.943 | 10.300 |
| kit-perfect | 1.623 | 3.316 | 3.747 | 7.053 | 4.969 | 7.324 |
| kit-directed | 1.633 | 3.386 | 3.747 | 7.004 | 5.009 | 7.374 |

### CH and CCH, common cch order, path

| Engine | Median | Mean | p95 | p99 | Batch mean | Median range | Passes |
|---|---:|---:|---:|---:|---:|---:|---:|
| rode-common | 36.969 | 38.237 | 63.128 | 74.529 | 37.993 | 34.956 to 60.182 | 14 |
| rs-common | 18.505 | 18.826 | 27.812 | 32.321 | 19.031 | 18.053 to 30.617 | 14 |
| rk-cch-common | 35.186 | 36.394 | 59.622 | 70.983 | 36.429 | 33.723 to 57.518 | 14 |
| rk-perfect-common | 19.527 | 20.088 | 30.006 | 36.057 | 19.815 | 18.825 to 31.789 | 14 |
| kit | 17.773 | 18.067 | 26.530 | 30.728 | 18.207 | 16.892 to 27.361 | 14 |
| kit-perfect | 14.898 | 15.157 | 22.362 | 26.980 | 14.830 | 14.337 to 23.534 | 14 |
| kit-directed | 14.498 | 14.870 | 21.610 | 25.417 | 14.713 | 14.026 to 30.697 | 14 |

| Engine | 64 median | 64 p95 | 4,096 median | 4,096 p95 | 65,536 median | 65,536 p95 |
|---|---:|---:|---:|---:|---:|---:|
| rode-common | 9.017 | 15.980 | 16.310 | 27.301 | 34.735 | 62.427 |
| rs-common | 8.235 | 16.611 | 12.904 | 23.183 | 20.358 | 35.386 |
| rk-cch-common | 9.077 | 17.142 | 16.451 | 28.253 | 34.624 | 61.505 |
| rk-perfect-common | 4.188 | 8.175 | 13.656 | 25.779 | 22.712 | 36.999 |
| kit | 3.236 | 6.642 | 11.181 | 18.855 | 19.877 | 31.770 |
| kit-perfect | 3.356 | 5.870 | 9.557 | 15.389 | 16.311 | 27.141 |
| kit-directed | 3.276 | 6.272 | 9.898 | 16.190 | 16.571 | 28.313 |

### Preparation and first calls

| Engine | Stages in seconds | Snapshot bytes | Ready MiB | Peak MiB | Clock ns | First distance µs | First path µs |
|---|---:|---:|---:|---:|---:|---:|---:|
| blood-four | load 0.1473 | 63,458,808 | 102.3 | 102.3 | 20 | 31.458 | 52.227 |
| fast | build 3.1828, serialize 0.0303 | 62,062,064 | 218.8 | 218.8 | 20 | n/a | 49.322 |
| faster | build 1.7081, serialize 0.0396 | 32,820,047 | 164.8 | 179.3 | 20 | 39.484 | 52.048 |
| faster-hub | build 3.1408, labels 4.2247, serialize 0.8233 | 620,127,389 | 1703.8 | 1735.5 | 20 | 0.911 | 104.014 |
| hub | build 3.3625, serialize 0.6557 | 710,682,528 | 757.2 | 757.2 | 20 | 2.144 | 12.854 |
| kit | build 0.1744, customize 0.0439, order-input 0.0032, serialize 0.0130 | 22,429,064 | 130.9 | 131.0 | 30 | 19.647 | 42.329 |
| kit-directed | build 0.1791, customize 0.2531, order-input 0.0035, serialize 0.0102 | 18,774,440 | 233.7 | 233.7 | 20 | 15.369 | 33.904 |
| kit-perfect | build 0.1777, customize 0.1023, order-input 0.0036, serialize 0.0108 | 18,774,440 | 168.9 | 168.9 | 20 | 17.383 | 39.374 |
| rk | build 3.4826, serialize 0.0031 | 27,149,800 | 107.7 | 134.9 | 20 | 14.247 | 21.770 |
| rk-cch | build 0.0976, customize 0.0258, order 4.4615, serialize 0.0019 | 16,500,484 | 92.8 | 92.9 | 20 | 15.309 | 54.863 |
| rk-cch-common | build 0.0954, customize 0.0250, order 0.0002, serialize 0.0016 | 16,500,484 | 85.8 | 85.8 | 20 | 16.120 | 58.599 |
| rk-perfect | build 0.1040, customize 0.1738, order 4.7954, serialize 0.0047 | 33,926,760 | 124.6 | 124.6 | 20 | 42.420 | 38.202 |
| rk-perfect-common | build 0.0953, customize 0.1583, order 0.0002, serialize 0.0032 | 33,926,760 | 117.9 | 117.9 | 20 | 31.119 | 30.296 |
| rode | build 0.1162, customize 0.0250, order 6.0099, serialize 0.0094 | 16,501,664 | 131.7 | 151.1 | 20 | n/a | 74.599 |
| rode-common | build 0.1249, customize 0.0321, order 0.0012, serialize 0.0090 | 16,500,524 | 119.8 | 144.0 | 20 | n/a | 66.815 |
| rs | build 0.0397, customize 0.0368, order 0.7786, serialize 0.0086 | 15,887,516 | 96.5 | 96.5 | 20 | 19.266 | 52.999 |
| rs-common | build 0.0494, customize 0.0367, order 0.0005, serialize 0.0090 | 16,500,524 | 88.2 | 88.2 | 20 | 19.797 | 53.871 |
| wasm | allocateCopy 0.0346, compile 0.0005, instantiate 0.0001, validate 0.3573 | 63,458,808 | 224.8 | 243.5 | 20 | 671.144 | 173.003 |

The Wasm layout call took 28 ns on average.

Blood CH preparation took 9.2727 seconds. Packing took 0.2857 seconds.

KIT reads a precomputed RoutingKit order. Its order-input time excludes computing it. RoutingKit spent 4.4615 to 4.7954 seconds on that step here. Shared-order rows also use a prepared permutation. The hub build adds to the 9.5584 seconds for Blood contraction and packing.

### Reference sample of 128 trips from 128 distinct sources

The reference clock measured 20 ns. The packed CH here uses the original binary heap. It is a separate sample from the four-way trial.

| Engine | Median µs | p95 µs |
|---|---:|---:|
| Target-terminating Dijkstra | 13,703.759 | 30,990.594 |
| Packed CH baseline | 13.295 | 19.216 |
| Full-row pkg/graph | 16,923.165 | 20,385.066 |
