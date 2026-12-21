# Research data dictionary

This describes **proposed version 1** of the normalized exchange for reviewed releases. Earlier site CSVs use their original formats; do not infer missing rows or fields. A release should specify the actual schema version and list its tables. Each run/revision is immutable and contains a run.json plus manifest.json listing SHA-256, bytes and CSV row counts. Exact observation IDs, dates, splits, and methods permit independent checks. Identifiers are strings; retain leading digits and avoid spreadsheet conversion of 64-bit Gaia IDs.

| File | Columns |
|---|---|
| targets.csv | tic, gaia_dr3, ra_deg, dec_deg, selection_tier, search_status |
| observations.csv | tic, sector, split, product_id, product_version, source_url, sha256, status |
| signals.csv | signal_id, tic, period_d, epoch_btjd, duration_h, depth_ppm, snr, sde, sampled_events, disposition, reason |
| holdout.csv | signal_id, protocol_version, discovery_period_d, holdout_sectors, window_snr, empirical_p_upper, control_count, joint_period_d, joint_snr, disposition, reason |
| localization.csv | signal_id, method, sectors, east_arcsec, north_arcsec, sigma_east_arcsec, sigma_north_arcsec, covariance_en_arcsec2, stamp_depth_ppm, stamp_depth_se_ppm, offset_sigma, candidate_host_tic, candidate_host_gaia_dr3, disposition, reason |
| controls.csv | control_id, control_type, protocol_version, tic, period_d, depth_ppm, duration_h, outcome, reason |
| novelty.csv | signal_id, catalog, checked_date, source_url, result, matched_id, matched_period_d, separation_arcsec, coverage_note |

Run metadata: schema_version, run_id, run_date, run_status, methods_version, software_version, selection, limitations and tables. A table has status (complete, partial, not_applicable, unavailable, failed) and note. Complete header-only means zero rows after a completed check. Missing CSV for a failed/unavailable/not-applicable table is a coverage gap, not a negative result. Empty numeric cells mean unknown. Partial tables require a reason. Dates are ISO 8601, coordinates are degrees, transit period days, epoch BTJD (BJD TDB minus 2457000), duration hours, depth parts per million, offsets arcseconds, covariance arcseconds squared. Sector lists are semicolon-separated. TIC and Gaia identifiers identify catalog sources, while signal_id is local to the versioned run. A TIC may have multiple signals; do not collapse on TIC alone. SNR/SDE definitions depend on the recorded methods version. Sampled windows are not individually significant transits.

- **Search status:** searched, no_usable_data, skipped, failed. Observation split: discovery, holdout, control, diagnostic. Status: used, unavailable, failed, skipped.
- **Signal disposition:** threshold_crossing, weak_lead, candidate, known_signal, off_target, eclipsing_binary, variability, systematic, rejected, unresolved, control. None implies statistical validation.
- **Holdout:** recovered, not_recovered, inadequate_coverage, unresolved. empirical_p_upper represents the reported empirical upper/resolution bound, not the probability of a planet. Record control count and protocol version; distinguish pre-specified and exploratory tests.
- **Localization:** on_target_consistent, off_target, unresolved. Sky offsets refer to the nominal target; 1-sigma errors and covariance refer to the stated method. A candidate host association is conditional and not a confirmation.
- **Controls:** injection, inverted, shuffled, dummy_ephemeris, known_object, pixel_injection. Outcomes recovered, not_recovered, crossing, no_crossing, passed, failed, unresolved. Use all trials including failed/unavailable ones in denominators where appropriate.
- **Novelty:** match, no_match, partial, unavailable, failed, ambiguous. No_match indicates no match in that specific search, not absolute novelty.

The release notes are authoritative for any additional derived measurements, cuts, survey selection, method changes and limitations. Use the exact release tag when citing quantities and preserve uncertainty definitions. See the [methods page](https://jackrobling.github.io/planet-hunting/methods.html) for pipeline background.
