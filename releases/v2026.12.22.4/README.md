# TIC 154904433.01: a planet candidate on a 21.7-hour orbit around a nearby red dwarf

Version 4, 22 December 2026. The [first version](https://github.com/jackrobling/planet-hunting/releases/tag/v2026.12.22.1) was published on 22 December 2026 at 22:00 UTC.

**Correction.** Versions 1 to 3 state that no earlier report was found. That is wrong. Eumemic's automated search detected this signal earlier ([public tables](https://github.com/eumemic/exoplanets/tree/main/results_public), 8 October 2026: period 0.9036666 d, SNR 10.7) and rejected it on one of 17 tests. It is not on Eumemic's follow-up or candidate lists. We missed it because the tables are compressed and our searches did not read them. We know of no earlier report that proposes this signal as a planet candidate.

Also new in version 4: the test that the signal failed in Eumemic's search, repeated here. The measured values of the planet are the same as in version 3.

A repeating dip in the brightness of the red dwarf TIC 154904433 fits a planet of about 1.5 Earth radii that orbits every 0.9037 days. **It is a candidate. It has not been confirmed or statistically validated.** `runs/tic154904433-candidate-r3/novelty.csv` lists the sources searched for earlier reports.

![Folded light curve](evidence/fig1_folded.png)

## The star

| | |
|---|---|
| Names | TIC 154904433, Gaia DR3 1728746468608256896, 2MASS J13091868+8801462 |
| Position (J2000, 2MASS) | RA 13h 09m 18.7s, Dec +88° 01′ 46″ |
| Distance | 90 pc (294 light-years), from the Gaia parallax |
| Brightness | Tmag 13.18, G 14.39 |
| Radius, mass, temperature | 0.452 ± 0.014 R☉, 0.449 M☉, 3375 K |

## The signal

Fit of one transit model to all 12 TESS sectors (2019 to 2024), with a stellar-density prior and a circular orbit.

| | |
|---|---|
| Period | 0.9036663 ± 0.0000019 d |
| Mid-transit (BJD_TDB) | 2459785.6686 ± 0.0012 |
| Depth, (Rp/R*)² | 913 ± 98 ppm |
| Duration, T14 | 1.03 ± 0.05 h |
| Planet radius | 1.49 ± 0.09 R⊕ |
| Impact parameter | 0.27 ± 0.18 |
| Orbital distance | 0.0140 ± 0.0007 AU |
| Equilibrium temperature, zero albedo | 925 ± 19 K |
| Signal-to-noise ratio, 12 sectors | 11.2 |

## Evidence

| Test | Data | Result |
|---|---|---|
| Discovery | Sectors 59, 73, 74, 79, 86 (2022 to 2024) | SNR 7.33 and SDE 9.23. The search threshold is 7.3 |
| Blind test | Sectors 40, 47, 52 (2021 to 2022) | Dip present at the predicted period: SNR 5.0, best of 30 false periods 4.5. One ephemeris fits both data sets |
| Registered test | Sectors 19, 20, 25, 26 (2019 to 2020) | SNR 5.76 at the predicted times. None of 2,000 random timings reaches it; the highest is 3.52 |
| Consistency | 12 sectors | Depths agree (χ² 11.6 for 11 degrees of freedom). Odd and even transits differ by 0.2σ. No dip at phase 0.5 |
| Second method | Aperture flux from the pixel files, 285 single transits, a straight line fitted locally around each | Depth 907 ± 87 ppm, 10.4 times its error |
| Shape | 12 sectors | With the density left free, the transit gives 0.77 +0.40 −0.52 times the density expected for the star |
| Steady depth | LEO-Vetter test "inconsistent transit SNRs", 298 single transits, two detrending methods | Passes: 8.2 and 8.3, pass mark 7.8. Of 400 artificial planets with constant depth in the same data, 53% and 51% fail |
| Position | Images of 12 sectors | The dip is present in the images at SNR 10.1. It fits the image of the star far better than that of the neighbour Gaia DR3 1728746498671565184: χ² difference 45, pass mark 9, at least 35 with any one sector left out, and 42 with the central 5 × 5 pixels only. No known neighbour is left as a possible source |
| False positives | TRICERATOPS, 8 sectors | FPP 0.037 without position information; 0.034 with the neighbours excluded. Nearly all of the 0.034 is a planet that orbits an unseen bound companion of the star |

For both tests of the dip the prediction was recorded before any of the test data were downloaded. For the registered test, the statistic and the pass mark were recorded as well. The records are `evidence/registration_blind_test.json` and `evidence/registration_third_test.json`. The SHA-256 of the second is `60fdbb843c327b7f35cf596776c5746c9f6d1d88a4e7c3d3640a462fb00d3f61`. Their dates rest on this project's own records until version 1 of this release.

For the position test, the method and the pass mark were recorded in `evidence/registration_pixel_test.json` before the real dip was measured. In a trial with 300 artificial dips on each star, the method favoured the right star every time, and 599 of the 600 passed the mark of 9.

![Position](evidence/fig6_pixel_test.png)

![Three data sets](evidence/fig2_three_data_sets.png)

## Reasons for caution

- **The measured position is 4.8″ from the star**, a quarter of a TESS pixel. 8% of 500 artificial dips on the star land at least as far away. Gaia lists no other star within 16″.
- **The fit to the images is poor for a dip on the star.** χ² is 797 for 588 pixels; 3% of the artificial dips fit as badly. A free position improves χ² by 7.9, which 4% of them exceed. The neighbour fits much worse, at 843. Sectors 19 (χ² 113 for 49 pixels) and 79 (90 for 49) fit worst. A star of G 10.2, 111″ away, lies near the corner of the images and explains part of this; the excess in sector 19 is not fully explained. With the central 5 × 5 pixels, a free position improves χ² by only 3.5. A faint source closer to the star than Gaia can separate would also shift the position.
- **An older method does not decide.** The shift of the light centre, measurable in 7 sectors, puts the neighbour 2.6σ from the source. It sees the dip only weakly.
- **No imaging or spectroscopy.** A close companion star is not excluded. If one exists, the planet is larger than stated.
- **The status "likely planet"** (FPP < 0.5 and NFPP < 0.001; Giacalone et al. 2021) holds with the neighbours excluded. Validation needs FPP < 0.015. TRICERATOPS takes the signal as real, and its results are less certain at low signal-to-noise ratio.
- **The discovery was marginal and one of many.** 6,138 stars were searched, and 18 signals reached the blind test. Earlier versions of the search measured SNR 7.27 and passed this star over. The version that found it weights each sector by its noise. It was adopted on artificial transits before this signal was seen.
- **One earlier automated search rejected the signal.** Eumemic's search failed it on "inconsistent transit SNRs", a test of LEO-Vetter (Kunimoto et al. 2025). The signal passes the same formula here. The two results differ because the light curves were prepared differently; Eumemic's value was not reproduced. The test has little power for this signal: its transits are too weak to be seen singly, and about half of all artificial planets with constant depth fail.
- **Another earlier report may exist.** The full table of the NEMESIS II survey (arXiv:2611.21758), 525 signals of nearby M dwarfs in sectors 1 to 26, was not public on 22 December 2026.

## Observations that would settle it

- High-resolution imaging, to find or exclude a close companion.
- A transit of the target itself: 0.09% deep and one hour long. `evidence/transits_predicted_2027.csv` lists every transit of 2027; the timing uncertainty is 5 to 6 minutes. The star is 2° from the north celestial pole and can be observed all year from the northern hemisphere.

## Check it

`evidence/check_signal.py` needs only Python, numpy and pandas. It measures the dip in `evidence/lightcurve.csv.gz`, compares it with 2,000 random phases, and repeats the registered test from the archive flux. `evidence/check_pixel_test.py` repeats the position test from `pixel_test_images_full_precision.csv` and `pixel_test_covariance.csv`. `evidence/check_transit_consistency.py` repeats the LEO-Vetter test and the artificial planets, in about 10 minutes.

| File in `evidence/` | Contents |
|---|---|
| `lightcurve.csv.gz` | 56,046 brightness measurements: archive flux, detrended flux, uncertainty, phase |
| `transits_observed.csv`, `depth_by_sector.csv`, `odd_even_secondary.csv` | The dip in 298 single transits, in each sector, and at other phases. These are mean depths over the transit window, which are smaller than the fitted depth |
| `transit_fit.csv`, `transit_fit_posterior_sample.csv` | Fitted values, and 4,000 samples of the fit |
| `registration_*.json`, `result_*.json`, `registered_test_controls.csv` | The two predictions, their results, and the 2,000 random timings |
| `registration_pixel_test.json`, `result_pixel_test.json`, `pixel_test_*.csv` | The position test: rule, result, artificial dips, images of the lost light, noise matrices, and map |
| `position_fit.json`, `position_by_sector.csv`, `neighbours.csv`, `position_fit_update.json` | The older position method, as in version 1, Gaia neighbours, and the same method repeated with the 12-sector period and depth |
| `triceratops_summary.json`, `triceratops_scenarios.csv`, `triceratops_neighbours_excluded.json` | False-positive probabilities by scenario, five runs |
| `result_transit_consistency.json`, `transit_consistency_artificial_*.csv` | The LEO-Vetter test of steady depth: result and artificial planets |
| `transits_predicted_2027.csv` | Predicted transits |
| `fig1` to `fig6` | Figures |

`runs/tic154904433-candidate-r3/` holds the same result as normalized tables, with the archive file names, addresses and SHA-256 of all light curves and pixel files.

## Credits and terms

Author: Jack Robling. Light curves and pixel data: TESS-SPOC (Caldwell et al. 2020), from the Mikulski Archive for Space Telescopes, [doi:10.17909/t9-wpz1-8s54](https://doi.org/10.17909/t9-wpz1-8s54). Star: TESS Input Catalog, Gaia DR3, 2MASS. First known detection of the signal: Eumemic. Tools: LEO-Vetter formulas (Kunimoto et al. 2025, MIT licence), TRICERATOPS (Giacalone et al. 2021), PyTransit (Parviainen 2015), emcee (Foreman-Mackey et al. 2013), Astropy. Tables, figures and text: CC BY 4.0. This work used Claude (Anthropic) for programming and analysis. The results are not peer reviewed.
