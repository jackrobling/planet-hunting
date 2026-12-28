# Independent checks of 25 transit signals on nearby M dwarfs in TESS data

27 December 2026 (version `v2026.12.27.3`, correcting `v2026.12.27.2`).

25 signals on M dwarfs within 100 parsecs were found in one set of TESS sectors and then passed at least one test in other sectors. 23 of them were reported by others first. **12 are likely planets, 11 are open, and 2 come from a neighbouring star. None is confirmed or validated.** The open signals need follow-up observations, and the table below lists what to check.

**Corrections to earlier versions**

- `v2026.12.27.2` moved TIC 286763141 (TOI-6284.02) from likely planet to open because of a pixel detection chi2 of 29.1, below the 40 from which the position errors were checked. That value came from an earlier version of the position fit that is not used in this release. The version used for every position here, and for the check on confirmed planets, gives 48.0. The star is a likely planet again, by the same rule as the others. Nothing else about the signals changed.
- `v2026.12.27.1` did not say in its text that the check on confirmed planets counts only the 51 of 60 with a detection chi2 of 40 or more. This is now stated under Methods and in the table. `evidence/position_check_survey_stars.csv` gives the value for each of the 25 signals; the lowest are 48.0 (TIC 286763141) and 81.8 (TIC 399726097).

## Likely planets, not validated

False-positive probability (FPP) below 0.5, nearby false-positive probability (NFPP) below 0.001, also when a 4 percent chance of a useless position is allowed, pixel `detection_chi2 >= 40` (within the confirmed-planet calibration domain), and no undecided test left open.

| TIC | Period (d) | FPP | NFPP | NFPP with 4% position failure | Tests in other sectors | Earlier reports, first one first |
|---|---|---|---|---|---|---|
| 154904433 | 0.90366 | 0.034 | < 0.0001 | 0.0001 | blind: 1 passed | Eumemic (2026-10-08) |
| 32032816 | 8.14031 | 0.081 | < 0.0001 | 0.0002 | blind: 1 passed; fixed-time: 1 passed | Lastovka, Barclay, Wilson and Gilbert 2026 (2026-10-20); Tessa (2026-11-03); Gathright 2026, Transit Trials (2026-11-28, search peak only) |
| 264003924 | 0.33504 | 0.133 | < 0.0001 | 0.0003 | blind: 1 passed; repeat, not blind: 9 passed | Eumemic (2026-10-08); Goyal 2026 (2026-11-16); Claybrook 2026 (2026-12-02); Sharma 2026, Skydex (2026-12-10); ExoFOP file TIC264003924_vetting.pdf (2026-12-11); Faschian 2026 (2026-12-16) |
| 154809195 | 4.83620 | 0.048 | < 0.0001 | < 0.0001 | blind: 1 passed; fixed-time: 1 passed | Montalto 2022 (DIAmante), CTOI 154809195.01 (2022-10-20); Kunimoto et al. 2025 (LEO-Vetter) (2025-09-12); Eumemic (2026-10-08) |
| 9066956 | 0.71345 | 0.037 | < 0.0001 | < 0.0001 | blind: 1 passed; fixed-time: 1 passed; repeat, not blind: 2 passed | Edwards 2026 (TessHunter) (2026-10-06); Benoit 2026 (PHANTOM) (2026-10-23); Barve 2026 (Tessa) (2026-11-04); Park 2026 (2026-11-16); Velardo and Conzo 2026 (2026-12-06); Kriebel 2026 (2026-12-20) |
| 167088080 | 0.97995 | 0.130 | < 0.0001 | 0.0006 | blind: 1 passed; fixed-time: 1 passed; repeat, not blind: 9 passed, 1 failed | Eumemic (2026-10-08); ad-astra (specbug) (2026-10-14); Goyal 2026 (2026-11-16); Gathright 2026, Transit Trials (2026-11-28); Claybrook 2026 (2026-12-02) |
| 286763141 | 5.24460 | 0.032 | < 0.0001 | 0.0005 | blind: 1 passed; fixed-time: 1 passed | Tschudi 2026, TOI-6284.02 (2026-07-26); Eumemic (2026-10-08); Morawski 2026 (2026-10-14); garvitkaushik-123/exoplanet-search (2026-11-05); HakimG, Planet Hunters Talk (2026-11-09); Claybrook 2026 (2026-12-01) |
| 372784556 | 0.49813 | 0.090 | < 0.0001 | < 0.0001 | blind: 1 failed; fixed-time: 1 passed; repeat, not blind: 3 passed, 3 failed | Eumemic (2026-10-08); Reckling 2026 (2026-10-23); Reckling 2026, table of 88 signals (2026-11-25); Claybrook 2026 (2026-12-02); Hoyer 2026 (2026-12-10) |
| 289623211 | 2.30312 | 0.092 | < 0.0001 | < 0.0001 | blind: 1 passed; fixed-time: 1 passed | Eumemic (2026-10-08); Tessa (2026-11-03); Park 2026 (2026-11-17); Gathright 2026, Transit Trials (2026-11-28); Claybrook 2026 (2026-12-02); Lebryk 2026 (2026-12-18) |
| 416713645 | 1.61255 | 0.163 | < 0.0001 | < 0.0001 | blind: 1 passed | Lafarga et al. 2026 (RAVEN) (2026-03-23); Eumemic (2026-10-08); Reckling 2026, table of 88 signals (2026-11-25); Claybrook 2026 (2026-12-01); Hoyer 2026 (2026-12-10) |
| 31703582 | 2.02391 | 0.048 | 0.0003 | 0.0003 | blind: 1 passed | Goyal 2026 (2026-11-16) |
| 198079261 | 2.81763 | 0.139 | < 0.0001 | 0.0005 | blind: 1 passed | Lastovka, Barclay, Wilson and Gilbert 2026 (2026-10-20); Park 2026 (2026-10-23); Reckling 2026, supplement (2026-11-01); Gathright 2026, Transit Trials (2026-11-28) |

## Open

| TIC | Period (d) | FPP | NFPP | NFPP with 4% position failure | Tests in other sectors | Earlier reports, first one first |
|---|---|---|---|---|---|---|
| 356199013 | 3.71846 | 0.130 | 0.064 | 0.087 | blind: 1 passed; fixed-time: 1 passed; repeat, not blind: 7 passed | Goyal 2026 (2026-11-16); Gathright 2026, Transit Trials (2026-11-28, search peak only) |
| 118244692 | 0.42333 | 0.055 | < 0.0001 | < 0.0001 | blind: 1 passed; fixed-time: 1 undecided | Eumemic (2026-10-08); Reckling 2026, table of 88 signals (2026-11-25); Claybrook 2026 (2026-12-02); Faschian 2026 (2026-12-16) |
| 399726097 | 0.96677 | 0.069 | 0.029 | 0.030 | blind: 1 passed; fixed-time: 1 undecided | Eumemic (2026-10-08); Brkic365/exoplanet-hunt (2026-11-23); Claybrook 2026 (2026-12-01) |
| 456905345 | 3.59170 | 0.160 | 0.0002 | 0.0004 | blind: 1 passed; fixed-time: 1 undecided; repeat, not blind: 6 passed | Eumemic (2026-10-08); Wachter 2026 (2026-11-20); Claybrook 2026 (2026-12-01) |
| 186700494 | 0.68618 |  |  |  | blind: 1 passed | none found |
| 232623462 | 1.84559 | 0.061 | 0.0071 | 0.0077 | blind: 1 passed; fixed-time: 1 passed | Gathright 2026, Transit Trials (2026-11-28, search peak only) |
| 79490453 | 8.37435 | 0.070 | 0.0008 | 0.0021 | blind: 1 passed | Barve 2026 (Tessa) (2026-11-04); Claybrook 2026 (2026-12-01); Faschian 2026 (2026-12-16); Kriebel 2026 (2026-12-20) |
| 142615362 | 0.65388 | 0.116 | < 0.0001 | 0.0039 | blind: 1 passed | Gathright 2026, Transit Trials (2026-11-26, search peak only) |
| 306635997 | 1.82316 | 0.090 | 0.0018 | 0.0032 | blind: 1 passed | HERESY Lab case H-004, as cited by Goyal 2026 (2026-10-23); Goyal 2026 (2026-11-16); Park 2026 (2026-11-17); Gathright 2026, Transit Trials (2026-11-28, search peak only) |
| 346444896 | 0.27019 | 0.155 | 0.0014 | 0.0039 | blind: 1 passed | none found |
| 101653309 | 0.70345 | 0.074 | 0.0026 | 0.0028 | blind: 1 failed; fixed-time: 1 passed; repeat, not blind: 1 passed | Eumemic (2026-10-08); Pinho 2026 (2026-10-19); raidwaleed/astro-hunter (2026-12-22) |

- TIC 356199013: Open. Radius 2.3 Earth radii. The dip lies 0.6 sigma from the star, with 6 arcsec added to the error on each axis; 1 neighbour within 3 sigma could make it. False-positive probability 0.130, nearby false-positive probability 0.0642; 0.0871 if a 4 percent chance of a useless position is allowed; 0.6373 without the position. The limit of 0.001 is not met. The dip lasts 1.11 times the longest transit of a circular orbit. Earlier reports: Goyal 2026 (2026-11-16); Gathright 2026, Transit Trials (2026-11-28, search peak only).
- TIC 118244692: Open. Radius 1.2 Earth radii. The dip lies 0.2 sigma from the star, with 6 arcsec added to the error on each axis; 0 neighbours within 3 sigma could make it. False-positive probability 0.055, nearby false-positive probability below 0.0001; below 0.0001 if a 4 percent chance of a useless position is allowed; below 0.0001 without the position. The fixed-time test was undecided (2.5 sigma, 4.0 expected) and early and late depths differ by 2.3 sigma, so the signal stays open although it meets the odds. Earlier reports: Eumemic (2026-10-08); Reckling 2026, table of 88 signals (2026-11-25); Claybrook 2026 (2026-12-02); Faschian 2026 (2026-12-16).
- TIC 399726097: Open. The dip lies 1.6 sigma from the star, with 6 arcsec added to the error on each axis; 3 neighbours within 3 sigma could make it. False-positive probability 0.069, nearby false-positive probability 0.0285; 0.0296 if a 4 percent chance of a useless position is allowed; 0.0551 without the position. A G 19.5 star at 9 arcsec fits the position better than the target and would need an eclipse of 15.8 percent. The fixed-time test was undecided (2.8 sigma, 3.1 expected). Earlier reports: Eumemic (2026-10-08); Brkic365/exoplanet-hunt (2026-11-23); Claybrook 2026 (2026-12-01).
- TIC 456905345: Open. Radius 2.2 Earth radii. The dip lies 0.3 sigma from the star, with 6 arcsec added to the error on each axis; 2 neighbours within 3 sigma could make it. False-positive probability 0.160, nearby false-positive probability 0.0002; 0.0004 if a 4 percent chance of a useless position is allowed; 0.0074 without the position. The fixed-time test was undecided (0.8 sigma, 3.4 expected), so the signal stays open. Earlier reports: Eumemic (2026-10-08); Wachter 2026 (2026-11-20); Claybrook 2026 (2026-12-01).
- TIC 186700494: Open. The dip lies 2.1 sigma from the star, with 6 arcsec added to the error on each axis; 6 neighbours within 3 sigma could make it. Two stars fit the position better than the target: G 16.6 at 15 arcsec and G 17.2 at 20 arcsec. No false-positive probability was computed. No earlier report found in the sources that were read.
- TIC 232623462: Open. Radius 1.4 Earth radii. The dip lies 0.9 sigma from the star, with 6 arcsec added to the error on each axis; 2 neighbours within 3 sigma could make it. False-positive probability 0.061, nearby false-positive probability 0.0071; 0.0077 if a 4 percent chance of a useless position is allowed; 0.0238 without the position. The limit of 0.001 is not met. An earlier check called this signal off target, because its aperture sat on a bright neighbour; that was wrong. The fixed-time test in sectors 14 to 26 passed at 3.8 sigma, 4.1 expected. Earlier reports: Gathright 2026, Transit Trials (2026-11-28, search peak only).
- TIC 79490453: Open. Radius 2.2 Earth radii. The dip lies 0.5 sigma from the star, with 6 arcsec added to the error on each axis; 2 neighbours within 3 sigma could make it. False-positive probability 0.070, nearby false-positive probability 0.0008; 0.0021 if a 4 percent chance of a useless position is allowed; 0.0321 without the position. Meets the limit of 0.001 with the measured position, but not with that allowance. Earlier reports: Barve 2026 (Tessa) (2026-11-04); Claybrook 2026 (2026-12-01); Faschian 2026 (2026-12-16); Kriebel 2026 (2026-12-20).
- TIC 142615362: Open. Radius 1.5 Earth radii. The dip lies 0.4 sigma from the star, with 6 arcsec added to the error on each axis; 0 neighbours within 3 sigma could make it. False-positive probability 0.116, nearby false-positive probability below 0.0001; 0.0039 if a 4 percent chance of a useless position is allowed; 0.0963 without the position. Meets the limit of 0.001 with the measured position, but not with that allowance. Earlier reports: Gathright 2026, Transit Trials (2026-11-26, search peak only).
- TIC 306635997: Open. Radius 1.0 Earth radii. The dip lies 0.3 sigma from the star, with 6 arcsec added to the error on each axis; 1 neighbour within 3 sigma could make it. False-positive probability 0.090, nearby false-positive probability 0.0018; 0.0032 if a 4 percent chance of a useless position is allowed; 0.0356 without the position. The limit of 0.001 is not met. Earlier reports: HERESY Lab case H-004, as cited by Goyal 2026 (2026-10-23); Goyal 2026 (2026-11-16); Park 2026 (2026-11-17); Gathright 2026, Transit Trials (2026-11-28, search peak only).
- TIC 346444896: Open. Radius 1.1 Earth radii. The dip lies 0.5 sigma from the star, with 6 arcsec added to the error on each axis; 2 neighbours within 3 sigma could make it. False-positive probability 0.155, nearby false-positive probability 0.0014; 0.0039 if a 4 percent chance of a useless position is allowed; 0.0647 without the position. The limit of 0.001 is not met. No earlier report found in the sources that were read.
- TIC 101653309: Open. Radius 1.3 Earth radii. The dip lies 0.2 sigma from the star, with 6 arcsec added to the error on each axis; 3 neighbours within 3 sigma could make it. False-positive probability 0.074, nearby false-positive probability 0.0026; 0.0028 if a 4 percent chance of a useless position is allowed; 0.0071 without the position. Failed its first blind test, in sector 27, on 22 December. Passed a registered test in sector 13 the same day. The check of 24 December used sector 13 again and adds no evidence. Earlier reports: Eumemic (2026-10-08); Pinho 2026 (2026-10-19); raidwaleed/astro-hunter (2026-12-22).

## Dip from a neighbouring star

- TIC 167723381: Off target. The dip lies 4.6 sigma from the star, with 6 arcsec added to the error on each axis; 2 neighbours within 3 sigma could make it. The known neighbour TIC 167723385 lies at the measured position. Earlier reports: Pinho 2026, planet-hunt (2026-10-12); Gathright 2026, Transit Trials (2026-11-28, as a neighbour); Goyal 2026, version 3 (2026-12-04, as a neighbour); furaga 2026 (2026-12-12, as a neighbour).
- TIC 229479346: Off target. The dip lies 5.3 sigma from the star, with 6 arcsec added to the error on each axis; 4 neighbours within 3 sigma could make it. The source is a G 17.9 star at 32 arcsec. Earlier reports: Yavuz 2026 (Planodia), sector 54 (2026-10-27); Antimatter543/oddball-worlds (2026-11-16); Gathright 2026, Transit Trials (2026-11-28, as a neighbour); mat092011/planet-hunter (2026-12-13, as a neighbour).

## Follow-up targets

First transit after 10 January 2027. The timing error is approximate. A seeing-limited light curve at the predicted time shows which star dims. The table with coordinates, BJD times and Gaia numbers is `evidence/follow_up_targets.csv`. For TIC 154904433, release `v2026.12.22.4` provides a tighter 12-sector ephemeris (`2027-01-10 09:09 UTC ± 4.9 min`).

| TIC | Status | Tmag | Next mid-transit (UTC) | Error (h) | Duration (h) | Depth (ppm) | Neighbours to check | Best-fitting neighbour | Eclipse it would need (%) |
|---|---|---|---|---|---|---|---|---|---|
| 9066956 | Likely planet | 13.9 | 2027-01-10 03:48 | 0.1 | 0.63 | 4866 | 1 | G 18.9 at 13 arcsec | 15.5 |
| 31703582 | Likely planet | 14.1 | 2027-01-10 20:07 | 0.2 | 0.82 | 2428 | 2 | G 19.6 at 8 arcsec | 13.0 |
| 32032816 | Likely planet | 13.7 | 2027-01-16 11:11 | 0.4 | 1.36 | 2206 | 2 | G 20.2 at 11 arcsec | 28.1 |
| 154809195 | Likely planet | 13.1 | 2027-01-14 01:18 | 0.4 | 1.39 | 3072 | 0 | none |  |
| 154904433 | Likely planet | 13.2 | 2027-01-10 09:05 | 0.5 | 0.91 | 998 | 1 | G 19.9 at 18 arcsec | 16.3 |
| 167088080 | Likely planet | 13.4 | 2027-01-10 20:21 | 0.1 | 0.59 | 936 | 1 | G 19.8 at 17 arcsec | 11.5 |
| 198079261 | Likely planet | 15.0 | 2027-01-10 04:30 | 0.3 | 0.61 | 6876 | 0 | none |  |
| 264003924 | Likely planet | 12.8 | 2027-01-10 06:05 | 0.2 | 0.63 | 595 | 2 | G 20.8 at 13 arcsec | 34.0 |
| 286763141 | Likely planet | 9.7 | 2027-01-10 03:10 | 0.5 | 1.63 | 286 | 3 | G 19.2 at 17 arcsec | 64.5 |
| 289623211 | Likely planet | 12.4 | 2027-01-11 22:25 | 0.3 | 0.76 | 561 | 1 | G 19.7 at 19 arcsec | 14.0 |
| 372784556 | Likely planet | 12.0 | 2027-01-10 11:31 | 0.3 | 0.81 | 797 | 0 | none |  |
| 416713645 | Likely planet | 12.3 | 2027-01-11 05:50 | 0.4 | 0.66 | 1501 | 0 | none |  |
| 79490453 | Open | 14.0 | 2027-01-12 06:57 | 0.3 | 1.2 | 7255 | 2 | G 19.0 at 12 arcsec | 21.7 |
| 101653309 | Open | 11.9 | 2027-01-10 06:33 | 0.2 | 0.78 | 698 | 3 | G 18.4 at 6 arcsec | 10.2 |
| 118244692 | Open | 12.2 | 2027-01-10 08:27 | 0.2 | 0.66 | 892 | 0 | none |  |
| 142615362 | Open | 13.6 | 2027-01-10 00:31 | 0.3 | 0.51 | 1214 | 0 | none |  |
| 186700494 | Open | 11.3 | 2027-01-10 05:43 | 0.7 | 1.73 | 410 | 6 | G 16.6 at 15 arcsec | 1.7 |
| 232623462 | Open | 14.2 | 2027-01-11 07:03 | 0.3 | 0.88 | 2131 | 2 | G 21.0 at 14 arcsec | 35.7 |
| 306635997 | Open | 14.2 | 2027-01-10 10:16 | 0.3 | 0.78 | 1594 | 1 | G 20.7 at 9 arcsec | 20.9 |
| 346444896 | Open | 13.5 | 2027-01-10 04:53 | 0.1 | 0.28 | 1133 | 2 | G 19.4 at 10 arcsec | 8.1 |
| 356199013 | Open | 15.7 | 2027-01-11 21:41 | 0.5 | 1.24 | 10169 | 1 | G 16.2 at 14 arcsec | 0.4 |
| 399726097 | Open | 13.2 | 2027-01-10 01:18 | 0.3 | 0.84 | 1630 | 3 | G 19.5 at 9 arcsec | 15.8 |
| 456905345 | Open | 12.6 | 2027-01-10 13:45 | 0.4 | 1.04 | 1816 | 2 | G 18.8 at 14 arcsec | 21.8 |

## Failed and repeated tests

- TIC 372784556: Likely planet, not validated. Radius 1.5 Earth radii. The dip lies 0.3 sigma from the star, with 6 arcsec added to the error on each axis; 0 neighbours within 3 sigma could make it. False-positive probability 0.090, nearby false-positive probability below 0.0001; below 0.0001 if a 4 percent chance of a useless position is allowed; below 0.0001 without the position. Failed its only blind test in sectors 27 to 55 on 21 December; 3 of 6 later repeats on the same data, not blind, passed. The fixed-time test in unopened sectors passed on 23 December. Earlier reports: Eumemic (2026-10-08); Reckling 2026 (2026-10-23); Reckling 2026, table of 88 signals (2026-11-25); Claybrook 2026 (2026-12-02); Hoyer 2026 (2026-12-10).
- TIC 167088080: Likely planet, not validated. Radius 1.0 Earth radii. The dip lies 0.5 sigma from the star, with 6 arcsec added to the error on each axis; 1 neighbour within 3 sigma could make it. False-positive probability 0.130, nearby false-positive probability below 0.0001; 0.0006 if a 4 percent chance of a useless position is allowed; 0.0142 without the position. Passed a blind check under protocol 1. Not recovered on 24 December under protocol 3 in sectors 1 to 13 (coherence 0.33, 0.50 needed). The fixed-time test in the same sectors had passed at 4.5 sigma. Same data, two rules. Earlier reports: Eumemic (2026-10-08); ad-astra (specbug) (2026-10-14); Goyal 2026 (2026-11-16); Gathright 2026, Transit Trials (2026-11-28); Claybrook 2026 (2026-12-02).
- TIC 9066956: Likely planet, not validated. Radius 2.7 Earth radii. The dip lies 0.5 sigma from the star, with 6 arcsec added to the error on each axis; 1 neighbour within 3 sigma could make it. False-positive probability 0.037, nearby false-positive probability below 0.0001; below 0.0001 if a 4 percent chance of a useless position is allowed; below 0.0001 without the position. Checked again on 24 December in sector 2, whose data had been opened the day before; that check adds no evidence. Velardo and Conzo (arXiv:2612.10001) claim statistical validation with a false-positive probability of 0.0114; the value here is 0.037, above the limit of 0.015 for validation. Earlier reports: Edwards 2026 (TessHunter) (2026-10-06); Benoit 2026 (PHANTOM) (2026-10-23); Barve 2026 (Tessa) (2026-11-04); Park 2026 (2026-11-16); Velardo and Conzo 2026 (2026-12-06); Kriebel 2026 (2026-12-20).
- TIC 286763141: Likely planet, not validated. Radius 0.8 Earth radii. The dip lies 1.0 sigma from the star, with 6 arcsec added to the error on each axis; 3 neighbours within 3 sigma could make it. False-positive probability 0.032, nearby false-positive probability below 0.0001; 0.0005 if a 4 percent chance of a useless position is allowed; 0.0130 without the position. The signal is weak in the pixels (detection chi2 48.0, the lowest of the 25 signals; the calibration holds from 40). The star also has TOI-6284.01, another signal. Earlier reports: Tschudi 2026, TOI-6284.02 (2026-07-26); Eumemic (2026-10-08); Morawski 2026 (2026-10-14); garvitkaushik-123/exoplanet-search (2026-11-05); HakimG, Planet Hunters Talk (2026-11-09); Claybrook 2026 (2026-12-01).

## Method

- Search: box least squares on TESS-SPOC and QLP full-frame light curves (plus official SPOC 2-minute light curves where used in fixed-time tests).
- Blind test: period, epoch and duration registered before the test sectors were downloaded; recovery judged against random periods on the same star (30 or 100). Under the present protocol 83 signals were tested blind and 16 passed. Of 251 artificial false signals none passed, so at most 1.0 of the 83 is expected to pass by chance (95 percent).
- Fixed-time test: depth at the predicted times against 400 random phases, registered before the sectors were opened. Passed: 3 sigma or more.
- Position: one sky position fitted to the light lost in transit in the pixels of all sectors. 6 arcsec are added to the error on each axis.
- Check of the position errors: 60 confirmed planets (none among the survey stars) are listed in `evidence/position_check_confirmed_planets.csv` and `controls.csv`. Of these, 51 met `detection_chi2 >= 40` and were counted: with 6 arcsec added, 49 lie within 3 sigma of their star, while TOI-6083.01 (`8.2 sigma`) and TOI-1221.01 (`7.3 sigma`) do not, and the cause is not known; with 2 arcsec added, 7 of the 51 lie beyond 3 sigma. The remaining 9 planets had `detection_chi2 < 40` and were excluded from that rate (1 of 9, TOI-5529.01 at `chi2 = 22.7`, lay `4.8 sigma` from its star at 6 arcsec). A more detailed error model failed its registered test on the same planets and is not used.
- Position-failure allowance: the 4 percent rate in `NFPP with 4% position failure` (`0.96 * NFPP + 0.04 * NFPP_without_position`) is the observed point estimate (`2/51 = 3.9%`), not an upper confidence bound (one-sided 95 percent upper bound `12.6%`). Including all 60 planets (`3/60 = 5.0%`) keeps all 12 likely planets below `0.001`; at the 95 percent upper bound (`12.6%`), TIC 167088080 (crosses `0.001` at `7.1%`), TIC 286763141 (`7.6%`) and TIC 198079261 (`8.6%`) would rise above `0.001`, while the other 9 remain below `0.001`.
- FPP and NFPP: TRICERATOPS, 3 to 5 runs of 1,000,000 draws. Every star, the target included, is weighted by its distance from the measured position.
- TIC 154904433: release `v2026.12.22.4` compares the target and its G 19.9 neighbour directly in the pixels across 12 sectors, includes a second blind test in sectors 19, 20, 25 and 26, and provides a tighter 12-sector ephemeris (`2027-01-10 09:09 UTC ± 4.9 min`). Those results stand and are not repeated here.
- Earlier reports: 49 sources. Read in part or not available: GitHub, wide search; NEMESIS II, arXiv:2611.21758; SIMBAD; T16 2026, arXiv:2604.18579; Tessa, github Rishi943/tessa; Zenodo 23541981; Zenodo 23854096; Zenodo 24201238; Zenodo 25058713; Zenodo, wide search. "None found" is no claim of priority.

## Files

`runs/recovered-signals-20261227-r7`: `targets.csv`, `observations.csv` (light curves with SHA-256), `signals.csv`, `holdout.csv` (every test, failed ones included), `localization.csv`, `controls.csv`, `novelty.csv`, `run.json`, `manifest.json`. `evidence`: `follow_up_targets.csv`, `false_positive_odds.csv`, `position_check_confirmed_planets.csv`, `position_check_survey_stars.csv`.

Light curves and pixel data: TESS-SPOC, QLP and SPOC 2-minute products, from MAST. Tables and text: CC BY 4.0. Results are not peer reviewed.
