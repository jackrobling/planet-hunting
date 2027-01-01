# Which star dimmed in the ZTF images?

This is a summary of the registered test for TIC 73349772 (A) and TIC 802509465 (B). The pair, TESS prediction, static references, ZTF exposure times, seeing and flags were known before the test. No ZTF brightness results were used in its design.

## Prediction and selection

Hold the TESS prediction fixed at 4.98697646742586 days, epoch 2940.129423353341 BTJD and duration 1.0729845240712166 hours. Integrate a box over propagated timing errors. Use barycentric TDB at mid-exposure. The metadata audit before the decision established that the MJD field marked exposure start. The matching code was corrected to use midpoints, consistent with the headers and HJD. There was no period scan, phase adjustment or second decision.

Use eight DR24 catalogue IDs in fields 815 and 1847, bands g and r, with the original release counts. Require one matching exposure within three seconds, zero catalogue flags, finite magnitude, positive uncertainty below 0.1 mag, INFOBITS below 33554432, seeing above zero and at most 2.7 arcsec, and at least 20 eligible rows per field and band. Four of 3,863 rows had no matching exposure information. This blocks a complete source decision.

## Catalogue and image checks

1. Fit A minus B in simultaneous magnitudes, then each star separately. A positive contrast means A dims relative to B. Use up to 40 nearest controls in time and seeing outside 12 hours, keeping at least six rows aside in smaller groups. Subtract local field and filter baselines, center by the group median, limit influence at five noise units and use the largest of 3 millimagnitudes, robust scatter and reported uncertainty as the floor. Fit the fixed time probabilities out to two timing errors beyond the box. Take the larger of event-cluster uncertainty and formal error inflated by shifted-score scatter, using the larger of ordinary and robust scatter and no factor below one.
2. Offset the clock by j/1024 of a cycle for j from 20 through 1004. Use a two-sided rank with one added to both counts. Of 985 offsets, 712 yielded a usable comparison. The sensitivity exercise used 3,000 correlated timing draws, noise from shifted scores, expected TESS depths of 0.26945% on A or 0.89093% on B, and the higher of three standard deviations and the 99.1st percentile. This exercises the contrast statistic alone.
3. Fit both moving Gaia positions to 60 selected case exposures and three controls each. Use a common shift, a pixel-integrated elliptical Moffat profile, separate amplitudes, a background plane and robust residuals. Require at least two accepted controls within 0.4 arcsec of case seeing. Compare with their median and estimate scatter by dropping one cycle at a time. Model reinjections check leakage between the two stars. Image and catalogue estimates share exposures and cannot be treated as independent.

## Decision rule

Require complete inputs, at least five nominal paired cycles and at least five with timing probability of 0.25 or more. Both absolute paired contrast and proposed-star dimming must reach three standard errors, both shifted tails at most 1%, with consistent contrast sign and three or more cycles per band. Image contrast must agree in sign and reach two jackknife errors across at least five cycles. Meeting these thresholds would prompt source review only. The incomplete, conflicting results support no source assignment, no exclusion and no change to the earlier TESS estimates.
