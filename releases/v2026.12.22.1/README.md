# TIC 154904433.01: a planet candidate on a 21.7-hour orbit around a nearby red dwarf

Released 22 December 2026. A repeating dip in the brightness of the red dwarf TIC 154904433 fits a planet of about 1.5 Earth radii that orbits every 0.9037 days. **It is a candidate. It has not been confirmed or statistically validated.** No earlier report was found on 22 December 2026 in the sources listed in `runs/tic154904433-candidate/novelty.csv`.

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
| Shape | 12 sectors | With the density left free, the transit gives 0.77 +0.40 −0.52 times the density expected for the star |
| Position | Sectors 47 to 86 | Source 1.4σ from the star. Four of five neighbours able to cause the dip are excluded at 3σ |
| False positives | TRICERATOPS, 8 sectors | FPP 0.037, NFPP 0.0031. With the position measurement, FPP 0.034 and NFPP 0.00002 |

For both tests the prediction was recorded before any of the test data were downloaded. For the registered test, the statistic and the pass mark were recorded as well. The records are `evidence/registration_blind_test.json` and `evidence/registration_third_test.json`. The SHA-256 of the second is `60fdbb843c327b7f35cf596776c5746c9f6d1d88a4e7c3d3640a462fb00d3f61`. Their dates rest on this project's own records; this release is the first external date.

![Three data sets](evidence/fig2_three_data_sets.png)

## Reasons for caution

- **A neighbour is not excluded.** Gaia DR3 1728746498671565184 (G 19.9, 17.5″ away) lies 2.9σ from the measured source position. It would have to dim by 15% to cause the dip. The dip has a signal-to-noise ratio of only 2.8 in the pixel data, so the position is loosely measured.
- **No imaging or spectroscopy.** A close companion star is not excluded. If one exists, the planet is larger than stated.
- **The status "likely planet"** (FPP < 0.5 and NFPP < 0.001; Giacalone et al. 2021) holds only with the position measurement. Validation needs FPP < 0.015. TRICERATOPS takes the signal as real, and its results are less certain at low signal-to-noise ratio.
- **The discovery was marginal and one of many.** 6,138 stars were searched, and 18 signals reached the blind test. Earlier versions of the search measured SNR 7.27 and passed this star over. The version that found it weights each sector by its noise. It was adopted on artificial transits before this signal was seen.
- **An earlier report may exist.** The table of the NEMESIS II survey (arXiv:2611.21758), 525 signals of nearby M dwarfs in sectors 1 to 26, was not public on 22 December 2026.

## Observations that would settle it

- High-resolution imaging, to find or exclude a close companion.
- Photometry of the neighbour at G 19.9 during a predicted transit.
- A transit of the target itself: 0.09% deep and one hour long. `evidence/transits_predicted_2027.csv` lists every transit of 2027; the timing uncertainty is 5 to 6 minutes. The star is 2° from the north celestial pole and can be observed all year from the northern hemisphere.

## Check it

`evidence/check_signal.py` needs only Python, numpy and pandas. It measures the dip in `evidence/lightcurve.csv.gz`, compares it with 2,000 random phases, and repeats the registered test from the archive flux.

| File in `evidence/` | Contents |
|---|---|
| `lightcurve.csv.gz` | 56,046 brightness measurements: archive flux, detrended flux, uncertainty, phase |
| `transits_observed.csv`, `depth_by_sector.csv`, `odd_even_secondary.csv` | The dip in 298 single transits, in each sector, and at other phases. These are mean depths over the transit window, which are smaller than the fitted depth |
| `transit_fit.csv`, `transit_fit_posterior_sample.csv` | Fitted values, and 4,000 samples of the fit |
| `registration_*.json`, `result_*.json`, `registered_test_controls.csv` | The two predictions, their results, and the 2,000 random timings |
| `position_fit.json`, `position_by_sector.csv`, `neighbours.csv` | Source position and Gaia neighbours |
| `triceratops_summary.json`, `triceratops_scenarios.csv` | False-positive probabilities by scenario, five runs |
| `transits_predicted_2027.csv` | Predicted transits |
| `fig1` to `fig5` | Figures |

`runs/tic154904433-candidate/` holds the same result as normalized tables, with the archive file names, addresses and SHA-256 of all light curves and pixel files.

## Credits and terms

Author: Jack Robling. Light curves and pixel data: TESS-SPOC (Caldwell et al. 2020), from the Mikulski Archive for Space Telescopes, [doi:10.17909/t9-wpz1-8s54](https://doi.org/10.17909/t9-wpz1-8s54). Star: TESS Input Catalog, Gaia DR3, 2MASS. Tools: TRICERATOPS (Giacalone et al. 2021), PyTransit (Parviainen 2015), emcee (Foreman-Mackey et al. 2013), Astropy. Tables, figures and text: CC BY 4.0. This work used Claude (Anthropic) for programming and analysis. The results are not peer reviewed.
