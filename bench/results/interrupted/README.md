# Interrupted New York run

The first reservation ended before the driver finished. The command returned 143. The router processes remained live briefly after the reservation ended, so I stopped their process group. Another project had already entered the shared slots. The partial run contains 596 pass records. Its gzip stream was interrupted, and it has no completion record or verified post-run checks. No data from this attempt enters the comparison.

The replacement starts at pass zero on the same frozen inputs, code and binaries. The [reservation guard](../../../tools/reservation.py) waits on the coordinator process while the driver runs. If that process exits, it stops the process group. This change leaves the in-process clocks and the measured programs untouched.
