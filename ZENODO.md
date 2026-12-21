# Zenodo archiving and DOI releases

This is a public research-dataset repository. The public archive must contain the actual reviewed scientific inputs to interpretation and the derived tables, rather than just a website or a pointer to unpublished results. The GitHub integration archives the tagged repository snapshot; put the reviewed files in the tagged tree, not only in separately attached release assets, an unmerged branch, or the GitHub Pages branch. Do not tag an empty scaffold.

## One-time connection (repository owner)

1. Sign in to [Zenodo](https://zenodo.org/) using or linking the author's GitHub account.
2. In the [GitHub integration](https://zenodo.org/account/settings/github/), sync repositories and enable **jackrobling/planet-hunting** only. Do not enable another repository. Confirm scope and visibility.
3. The root [Zenodo metadata](.zenodo.json) supplies creator, dataset type, description, access, keywords, and license; [CITATION.cff](CITATION.cff) is retained for GitHub citation. Zenodo gives the JSON metadata precedence. No real DOI or release version is claimed until issued.

Official references: [enable a repository](https://help.zenodo.org/docs/vcs/enable-repository/), [Zenodo JSON metadata](https://help.zenodo.org/docs/vcs/describe-software/zenodo-json/), [archive a release](https://help.zenodo.org/docs/vcs/archive-software/vcs-upload/), [manage versions](https://help.zenodo.org/docs/deposit/manage-versions/).

## Reviewed release checklist

- Complete the scientific and disclosure review specified in [PUBLICATION.md](PUBLICATION.md). Obtain owner approval for the exact package manifest digest(s), supplemental files and public contents before committing findings. Check the entire public tag tree, including hidden files, metadata, source credits, rights, and existing tracked assets; a tag archive is not just its diff.
- Use a unique date-based tag e.g. `v2026.12.20.1` (illustrative, not an existing tag). Put normalized run packages under `releases/<tag>/runs/<run-id>/`, candidate dossiers and figures under `releases/<tag>/evidence/`, plus `README.md` release notes and `release.json`. Keep previous version directories intact. Include only reviewed portable reproduction scripts where needed and separately cleared to redistribute. Preserve the original unreviewed package manifest unchanged; owner authorization is recorded outside that manifest in the release review. Do not archive entire working caches or private repositories.
- Build release.json using the format below. Verify locally with `python verify_release.py releases/<tag>`. Inspect content against the original data and approval record independently: checksum verification is not scientific or privacy validation. Credit the exact primary archive products and catalogue sources and preserve their terms.
- Commit and review the exact tree through a public PR **only after** research disclosure is approved. Ensure the release title, description, metadata and tag match the dataset. On main, tag the reviewed commit and create the **published** GitHub release. Avoid routine software-only releases on the connected repository; they can create DOI records automatically.
- Once Zenodo processes the release, check the DOI landing page, download the archive and confirm the exact tag, all reviewed package files, file hashes, authorship, resource type Dataset, version, CC BY 4.0 scope, related links and credits. Zenodo's integration is software-oriented; if a record is incorrectly classified, correct the metadata using the record editor if supported. If the integration cannot produce an appropriately typed/complete dataset, do not create duplicate DOIs: coordinate a manual Dataset deposit of the approved version and link it to its GitHub release instead.
- Add only the verified version-specific DOI to the public release notes and site; the concept DOI points to the series, not necessarily the bytes analyzed. On subsequent releases create new versions; record correction history and never retag or replace a historical dataset. Avoid editing a historical package solely to add its later-assigned DOI.

## Release inventory format (illustrative)

The root of a versioned release directory contains `release.json`. The manifest is itself not included in the inventory. Each run entry references the exact SHA-256 of that run's original `manifest.json` (which checks all declared CSVs and run metadata). List all reviewed supplemental files, including the release README, with paths relative to the release directory and SHA-256 hashes. Do not use placeholders in a real release.

```json
{
  "version": "v2026.12.20.1",
  "runs": [
    {
      "run_id": "example-run",
      "manifest_sha256": "<actual 64-character SHA-256>"
    }
  ],
  "supplements": [
    {
      "path": "README.md",
      "sha256": "<actual 64-character SHA-256>"
    },
    {
      "path": "evidence/example.png",
      "sha256": "<actual 64-character SHA-256>"
    }
  ]
}
```

The release README states scope/selection, release date, version and method identifiers, coverage, data source acknowledgements, units/schema, key results and negative controls, validation limits, and relevant correction history. Do not treat a review-only package or a GitHub release as peer review.
