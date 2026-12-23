# Browser trial with live trajectories

Live at <https://bwbrook.github.io/py-pva/>, published from `main` by `.github/workflows/pages.yml`.

Run it from a checkout, then open <http://localhost:8931>:

    uv run python scripts/build_web.py
    python -m http.server 8931 -d dist_web

## Agreement with the command line

Seed 8727, 1,000 replicates, Pyodide 314.0.8 in the desktop app's Chromium browser, Mac mini.

| Scenario | Extinct (both) | Median final total, native / browser | Seconds, native / browser |
| --- | --- | --- | --- |
| No management | 580 | 0 / 0 | 3.5 / 7.3 |
| Pig control | 363 | 33 / 33 | 3.8 / 8.1 |
| Captive breeding + pig control | 6 | 288.5 / 289 | 4.7 / 9.9 |
| Rodent eradication (5 years) | 0 | 1904 / 1904 | 0.7 / 1.5 |
| Future baseline (75 years) | 0 | 2183 / 2181 | 8.4 / 17.4 |

These counts predate the trimming change in
[the engine changes](2026-12-23_engine-for-builder.md), after which they are 536, 363, 4, 0 and 0.

Random draws are identical on both platforms. `np.exp` and matrix multiplication differ in the last digit, which
occasionally changes one binomial or Poisson outcome and so the rest of that trajectory. With 300 replicates, total
abundance was identical throughout for the first two scenarios and rodent eradication; 10 trajectories differed for
captive breeding and 47 for the future baseline. Results are therefore reproducible bit for bit on one platform, and
statistically equivalent across platforms.

## Checks and limits

- Tested in the desktop app's browser at desktop and phone widths: run, stop, rerun, hover. Loading took about 3 seconds
  with a fast connection.
- `tests/test_live.py` checks that streamed trajectories and final figures equal an ordinary run. The page itself has no
  automated test.
- On a MacBook Neo in Safari, 1,000 pig-control futures took 7.9 seconds. Firefox is untested.
- Stop replaces the worker, because Python cannot be interrupted mid-run without special server headers.
- If speed becomes a problem, replicates have independent seeds and could be shared among several workers.
