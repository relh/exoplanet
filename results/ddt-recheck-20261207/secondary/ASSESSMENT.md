# TIC 402358350 remeasurement, 7 December 2026

**The eight usable dips reproduce. The Sector 81 prediction still fails its timing-precision criterion, and the pixels leave the host ambiguous.** This retrospective replay covers the secondary target’s historical photometry, principal source tests and Figure 3 in the DDT justification.

## What was measured again

- We restored the eight public TESS-SPOC FITS files for Sectors 40, 41, 54 and 81. The four light curves and four target-pixel files match their October SHA-256 hashes. The light curves pass the repository's byte-level FITS checksum tests across all 12 HDUs. Astropy's ordinary extension checksum check emitted warnings on these files, which have CHECKSUM without DATASUM. [Archive URLs, lengths and hashes](retrieval.json)
- The original two-sector screening over 72,143 trial periods reproduced its winning 11.772739609-day peak and all three screened peaks' diagnostics and flags, including the unfavorable alternatives. That initial box fit gave 473.1 ± 43.5 ppm. [Discovery replay](discovery.json)
- Rebuilding the original and expanded timing grids from FITS reproduced the adopted period of 11.769544332 d, reference midpoint of 2392.992869 BTJD and duration of 3.456 h. The earlier Sector 54 measurement at the original clock was 418.1 ± 74.4 ppm and had insufficient timing precision. Only after that test did Sector 54 join the training data. [Historical clock verifiers replayed](checks.json)
- An independent implementation reconstructed all 96 positive event-depth estimates across both flux products and six baseline choices per product. Combined depth varies from **589.86 to 659.17 ppm**. Individual event estimates range from 426 to 1,040 ppm. Omitting one event at a time leaves combined depths of 569.26–706.19 ppm. Nine events were predicted, of which eight had usable coverage. S40 cycle 1 fell in a gap. [Per-event measurements and control windows](measurements.json)
- The archived independent QR verifier recomputed 756 event, control and injected fits, passing 13,615 checks. A second verifier reproduced 204 combined measurements. One displaced S40 cycle 0 window, shifted by one quarter period, was deeper than the corresponding real event under five of six SAP baselines. S54 cycle 34 had no coverage-matched control. SAP and corrected SAP reuse the same exposures. Time-averaging tests broadened the combined uncertainties to 41–93 ppm. [Replay results](checks.json)
- Re-rendering Figure 3 from raw light curves through the original fits, baseline subtraction, display bins and plotting code reproduced the entire submitted figure byte for byte. Its plotted error bars give the conditional within-bin flux errors. [Figure comparison](figure.json)

### Sector 81 at the predictions fixed before access

| Clock family | Detrending window | Depth ± formal error (ppm) | Supported events | Timing spread (d) |
|---|---:|---:|---:|---:|
| Expanded primary | 1.5 d | 634.63 ± 72.23 | 2 | 0.09142 |
| Expanded sensitivity | 2.5 d | 656.08 ± 72.03 | 2 | 0.17910 |
| Original | 1.5 d | 273.56 ± 64.40 | 1 | 1.18683 |
| Original | 2.5 d | 488.42 ± 64.23 | 2 | 1.16456 |

The expanded primary spread exceeds its half-duration limit of 0.072 d. It is the propagated range of allowed predictions under the selected timing model. Describing 0.09142 d as an observed transit timing shift would misstate the test. Repeating the four reductions uses the same Sector 81 observations. [Original measurement and decision rules](../../heldout-402358350-s81-20261011/ASSESSMENT.md)

### Which star dimmed?

Refitting the calibrated pixel-response models to the original target pixels reproduced all 3,265 ordered source hypotheses across the tested full stamps, individual events and event omissions. The recorded chi-square values matched. S40 changes its preferred host when scene-motion terms enter the fit. S54 favors TIC 1918682448 on the expanded clock and TIC 1918682563 on the original clock. S81 favors TIC 402358350 on the whole stamp, with structured residuals and a ranking that depends on the fitted area. The model criteria have no empirical calibration as host probabilities. [Source refits](source-refits.json)

All four nonlinear circular transit fits also reproduced the optimizer’s recorded parameters and data chi-square. Those fits assume an undiluted target-host transit. They establish compatibility with that assumption. Half-phase checks, pointing and background checks, alternate flux reductions, and the tests for a nearby pulsator were replayed. ZTF/Gaia checks for two nearby stars retained the timing and coverage limitations. All 72 ZTF comparisons for TIC 74037550 and all 48 ZTF comparisons for TIC 1918682563 were inconclusive. Historical catalog checks use their recorded snapshots. [Transit refits](physical-refits.json) · [All 26 verifier results](checks.json)

## Reproduction and scope

Run from the repository root using Python 3.13 and the locked package versions. These scripts restore only previously opened products. Isolated epoch-specific cache views allow the historical scripts to run, including their cache guards. Those views reproduce the calculation and do not recreate a pre-access freeze. The original archive supplies the historical chronology. The broader target search, fresh catalog queries, new observing sectors and new telescope observations are outside these secondary-target scripts. Upstream TESS-SPOC extraction and detector calibration remain shared dependencies. Project-wide statistical model comparisons and pointing checks are covered separately.

```sh
UV_PROJECT_ENVIRONMENT=data/ddt-recheck-secondary/env313 uv sync --python 3.13 --frozen
for stage in replay discovery measure refit; do
  OPENBLAS_NUM_THREADS=1 data/ddt-recheck-secondary/env313/bin/python "results/ddt-recheck-20261207/secondary/$stage.py" || break
done
```
