# Route atlas for static hosting

Open the site and Toronto loads automatically. Select New York or Bay Area to switch. The browser fetches only the selected region and keeps its verified compressed files in memory until the tab closes or reloads. A large local map can evict those files to stay within the memory limit. Queries, route drawing and timing stay in the browser. The server only serves static files.

## Build

Use the repository's pinned Blood 0.0.25, wasm-ld, Node and Python 3.11 or newer on the shared Linux host. The wrapper checks host load and requests a Blood slot. Run it from an ordinary shell, outside any other reservation.

```sh
./tools/build_web --verify
```

Use `./tools/build_web` for a build without the Chromium checks. For verification, install Chromium and Playwright as described in the [offline instructions](MAP.md#verify-offline). The pinned Toronto inputs are in [data/toronto](../data/toronto). The other two maps need the [pinned DIMACS source files](REGIONS.md), which the script downloads on first use. The driver refuses to package a changed index. After changing the graph or router, regenerate and recheck the affected maps before updating any pins.

For a manual preview, serve only the generated directory on loopback.

```sh
python3 -m http.server 8080 --bind 127.0.0.1 --directory build/web-demo
```

Visit [the local preview](http://127.0.0.1:8080/) on the same machine. The preview needs a secure context such as localhost or HTTPS for the browser's SHA-256 API. The [offline page](MAP.md) remains the option for opening from disk.

## Static package

The build produces two ZIP files. `build/web-demo.zip` contains the site with `index.html` at its root. `build/route-atlas.zip` is for offline use. Extract it and open `map.html`, then select the engine and the two files inside TO, NY or BAY.

Extract the web ZIP before copying individual files to a host. The publish directory is `build/web-demo/`. Keep its contents together, with `index.html` at the root of the site or its subdirectory. No backend, remote tiles, API key or build step on the host is required. It works as a static artifact for Cloudflare Pages, Vercel or GitHub Pages. Keep the repository, raw inputs, tests and other build products outside the site.

Serve the `.bin` files as ordinary binary data. Each holds an independent gzip stream, so do not mark the stored bytes as HTTP gzip content encoding. The page requests the WebAssembly module and map parts relative to the page. Each filename includes the first 16 characters of the file's SHA-256 digest. The browser checks each response's length and SHA-256 before use, caps each inflated chunk at its declared size, then validates the complete index and its coordinates in WebAssembly. An interrupted load cannot publish over a newer selection. Only the active region owns a live router. The page needs a browser with WebAssembly, BigInt, Canvas, Web Crypto, fetch streams and DecompressionStream.

The builder uses 8 MiB uncompressed chunks. It rejects any output file over 24 MiB, below the [Cloudflare Pages file limit](https://developers.cloudflare.com/pages/platform/limits/#file-size). Keep the [OpenStreetMap credit and license](../data/toronto/NOTICE.txt) on the map and include the machine-readable Toronto road data and notice with the site.

## Toronto

Choose **Try a one-way street** and use the arrow between A and B. The example frames both directions so the detour fits on screen. Clear the route to choose points yourself. The travel-time estimate uses street lengths and posted or assumed speeds. The exact millisecond total appears beside the segment count. Traffic, signals, scheduled closures, lane changes and turn restrictions are outside this model. New York and Bay Area continue to use DIMACS cost units.

Run `./tools/verify_regions TO` for the full Toronto checks. These need a C++17 compiler for the independent reference search. They cover 10,000 trips, including both directions of the example, with native CH, both packed search modes and Node WebAssembly. Two independent Dijkstra implementations check the costs. The verification also covers original-edge sequences, corrupted data, mismatched coordinates and the [pinned reference answers](../data/toronto/verification.json).

The reference searches and WebAssembly agreed on all 10,000 trips, including 72 unreachable destinations. On Adelaide Street West, nodes 3919 to 3950 follow nine eastbound segments in 80,963 ms. None has a direct reverse edge. The trip back follows twelve segments in 109,902 ms.

## Browser checks

The [Playwright suite](../tests/map/hosted.mjs) served the site at `/atlas/` on a temporary loopback port. It used Chromium at 1366 by 830 and a touch-enabled mobile viewport at 390 by 844 with two device pixels per CSS pixel. Each viewport matched 528 native calls byte for byte. The suite also checked the vertices drawn in both directions on all three maps. It recorded no console errors, failed HTTP responses or requests outside the site.

The first visit fetched a 52,685-byte page, a 75,321-byte routing engine and 10,314,528 bytes of Toronto data. New York used 27,892,834 compressed bytes and Bay Area used 27,819,421. The largest individual file was 4,226,494 bytes. With the browser's HTTP cache disabled, returning to each map made zero new requests.

The suite checked the attribution files and the local file picker. Separate tests damaged a download, exceeded the declared decompression size and switched maps during download and router creation. The page offered a retry after a bad download and closed the superseded router before it could replace the selected map. For the offline checks, see [the separate file-based test](MAP.md#verify-offline).
