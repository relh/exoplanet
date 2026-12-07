# TIC 80387959 in Sector 111

A new extraction of the archived TICA images measured dimming in each of the two reported windows. The smaller aperture gave a combined **738 ± 165 ppm (4.47σ)**, below the original 5σ criterion. Both apertures include the target and its close neighbor. These results reproduce the sign, event counts, and threshold outcome of the original report. The original smaller-aperture numbers (850 ± 200 and 540 ± 210 ppm) came from the PI's account. Its extraction recipe was unavailable for an exact numerical replay.

| Fixed detector aperture | November 27 depth | December 1 depth | Combined depth | Depth/error |
|---|---:|---:|---:|---:|
| 3 × 3 pixels | 933 ± 223 ppm | 501 ± 246 ppm | 738 ± 165 ppm | 4.47 |
| 5 × 5 pixels | 794 ± 283 ppm | 419 ± 300 ppm | 617 ± 206 ppm | 3.00 |

Each event contained **40** in-window exposures and **80 on each baseline side**. Both apertures use the same images. The width of the small aperture did not resolve the 14-arcsecond pair. Conditional uncertainties assume that residual variations in the selected baseline provide a meaningful estimate of in-window scatter. Ten-exposure time averaging on the two baseline sides gave no increase in the errors. This check uses only sixteen blocks per event. Long-timescale correlated noise and detector systematics remain possible. No phase or noise model was tuned to pass the threshold.

![Sector 111 pixel photometry](sector111-events.png)

Each gray point is one 200-second cadence. Blue points are 30-minute display averages after subtracting the local linear trend in the 3 × 3 aperture. The shaded region is the duration fixed in October. Event depth and errors were computed from the original time samples. A visual match does not determine which star produced the signal.

## Data and timing

The [MAST orbit 1a bundle](https://archive.stsci.edu/hlsp/tica) contains 2,945 camera 4 CCD 3 images. Its first integration starts November 26 and its last ends December 3, 2026. The December 5 window falls outside this release. The [target list](https://tess.mit.edu/public/target_lists/2m/all_targets_S111_v1.csv) identifies camera 4 CCD 3. This check uses full-frame images. Subsequent products that share these exposures must be accounted for as overlapping observations.

The [plan](plan.md) selected 502 candidate headers by their cadence sequence and exact times then placed 482 frames within ±3 durations at the two epochs (241 each). All 482 met the documented flag filters. Times were corrected using the dot product of the spacecraft barycentric position and target unit vector, divided by the speed of light. The correction near the two centers was −200 and −179 seconds. The aperture anchor, (1825, 2009) in zero-based detector coordinates, and its complete background annulus were on active science pixels. The linear baseline excludes the central ±1 duration. Its uncertainty enters each mean depth, with inverse-variance weighting across events. The original ephemeris was already known, along with the PI-reported depths, before this independent extraction.

## Replay

The saved source list is parsed as text. Download the two files named under `bundle` and `target_list` in [manifest.json](manifest.json) to `data/ddt-recheck-tica/list.txt` and `data/ddt-recheck-tica/target-list.csv`, checking their SHA-256 hashes there. From the repository root run:

```sh
uv run python results/ddt-recheck-20261207/tica/extract.py
uv run python results/ddt-recheck-20261207/tica/measure.py
uv run python results/ddt-recheck-20261207/tica/verify_pixels.py
MPLBACKEND=Agg uv run python results/ddt-recheck-20261207/tica/plot.py
```

The manifest records each source URL, byte interval and SHA-256 for the response body. Raw intervals are retained in ignored data/. The [cadence table](photometry.csv) preserves the times, flags, aperture sums, and selection. The [measurement record](measurements.json) preserves both noise estimates. A second slope solver and finite-difference error calculation verify the depth and covariance. A fixed 600 ppm synthetic dip was recovered to numerical precision. The [full-frame check](verification.json) compares both apertures against direct indexing of a complete FITS image near each predicted center and verifies source byte-range hashes. These are checks on arithmetic and extraction.
