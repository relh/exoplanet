# TIC 80387959 historical photometry and source audit

The two later QLP sectors reproduce the original prediction test from the archive light curves. The source producing the dip remains uncertain. This December replay reuses observations inspected in October.

| Measurement | December result | What it establishes |
|---|---|---|
| Original two-sector BLS, S36/37 | Leading peak 4.192181860 d. The harmonics at 8.385507490 d and 2.096241189 d also recur in the search output. | The original search, its alternative detrending, and its three sets of diagnostic results are reproducible. All 48 short-block permutation maxima fell below the observed maximum. These selected-data controls do not estimate a survey-wide false-alarm rate. |
| Earlier S63 prediction | 740 ± 105 ppm. Timing spread 0.05258 d exceeded the 0.0368 d tolerance. | This was an inconclusive timing test. S63 was subsequently included in training. |
| Four-sector training | P = 4.192168718052227 d, reference midpoint 1575.375831123655 BTJD, duration 0.092736 d | Repeating the original refinement on S10/36/37/63 recovers the frozen parameters and timing profile. The saved freeze hash agrees in both later-sector records. The recorded acquisition times follow the freeze. |
| S90 at the frozen clock | 620.59 ± 98.07 ppm, 4 of 5 events individually supported. Timing spread 0.024768 d. | The observed weighted depth and the prediction-precision test pass the original gates. |
| S100 at the same clock | 651.27 ± 113.57 ppm, 2 of 3 events individually supported. Timing spread 0.026792 d. | Both later epochs pass the frozen 0.046368 d timing limit. This spread describes propagation of an earlier clock. It is not an independently measured timing residual. |
| Retrospective local fits | S10, 36, 37, 63, 90, 100 depths of 1038, 813, 904, 807, 613, 582 ppm. All individual-event omissions retain positive depth. | Independent normal-equation checks and full replays reproduce all 24 shape, parity, and half-phase models. The lower later depths cannot isolate a physical change across reductions and apertures. |
| Correlated-noise test | S100 local fit 581.78 ± 133.13 ppm after time averaging. Worst omitted-event depth/error ratio 2.96. | Residual correlation reduces the apparent precision. The time-averaging envelope supplies a sensitivity diagnostic. |
| Extraction, shape and phase variation | Six paired-product models, six conditional circular fits and 16 orbital harmonic fits reproduced. | Matched S36 and S37 products disagree in the sign of the pipeline depth difference. The circular model assumes an undiluted on-target event. Orbital variability depends on reduction and baseline. |
| Pixel-source fits | S36/37/100 stacks favor the target. S63 favors TIC 80387965 and S90 favors TIC 80387961. Omitting one event can switch the preferred host in every sector. | Five raw pixel stacks, all 28 individual events and omission fits, and all 820 injected-source classifications in 205 comparison windows reproduce. Target-injection successes per 41 windows were 21, 29, 24, 23 and 28. The fixed-template and motion-sensitivity replays also match across the same 414 matched event controls. |
| Neighbor budget | TIC 80387965 lies 13.7635 arcsec away. At equal relative throughput an intrinsic eclipse of 1.414–1.723% on this neighbor could explain the aperture dip. | A neighboring eclipsing system remains photometrically possible. The throughput calculation gives a required eclipse, not an observed one. |
| SkyMapper and velocities | SkyMapper samples just one robust eclipse epoch on a more distant neighbor. RAVE provides one spectrum of the bright target with RV 5.94 ± 0.87 km/s. The Gaia aggregate agrees within 1.17 combined formal errors. | The external records do not establish a repeated resolved eclipse, a secure host, or a velocity orbit. |

Eight downloaded light curves and three downloaded SPOC pixel stamps match the original SHA-256 digests. The old staged TESScut URLs for S90 and S100 returned 404. The original cutout requests produced replacement FITS containers with different file hashes. Their derived difference and uncertainty images, per-event measurements, and source fits reproduced numerically. The December manifest retains both hashes. No original measurement, probability, or source identification was upgraded.

The first proposal figure contains 24 display bins per sector. Reading coordinates directly from the PDF drawing and recomputing them from the light curves gives a maximum discrepancy below 0.00002 ppm. The second figure’s six depths and conditional error bars agree to the displayed integer ppm. The figures present two analyses of some of the same exposures.

## Reproduction and boundaries

From the repository root, run the scripts below with Python 3.12, the dependencies in the repository lockfile, and OPENBLAS_NUM_THREADS=1. The figure verifier also calls MuPDF's mutool. The joint aperture-budget verifier expects the separate secondary-target restoration to have completed. Temporary raw files and isolated copies live in ignored data/ddt-recheck-primary.

1. Run replay.py for the [eight light curve hashes](raw-manifest.json), training clock, frozen depths and [retrospective checks](replay.json).
2. Run diagnostics.py for [search and model robustness](diagnostics.json).
3. Run pixels.py, then templates.py and controls.py for the [pixel data and event omissions](pixels.json), [mission grid and empirical injections](templates.json), and [motion controls](controls.json).
4. Run host_budget.py and figures.py for the [joint neighbor budgets](host-budget.json) and [plotted coordinates](figures.json).

This branch of the audit covers the historical photometric and host claims relevant to the DDT proposal. It did not recalculate the mission pipelines from detector telemetry, rerun population searches, or establish that a planet or its host has been identified. Sector 111 photometry and observing geometry have separate audit records.
