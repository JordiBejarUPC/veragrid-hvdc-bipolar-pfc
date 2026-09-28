# Upstream pull-request payload

This private folder is the complete staging payload for a small future pull
request to `modelica/fmi-standard.org`. It must not be submitted until the
public `examplesURL` is live and the pull request is separately authorized.

## Exact operations

1. Open the existing upstream `static/assets/tools.json`.
2. Insert the single JSON object from
   [`tools-list-entry.candidate.json`](tools-list-entry.candidate.json) into
   its existing tools array. This file is a fragment; never replace the whole
   upstream file.
3. Copy [`eroots-analytics.svg`](eroots-analytics.svg) to the exact upstream
   path `static/assets/images/logos/eroots-analytics.svg`.
4. Change nothing else.

The snapshots here must remain byte-identical to the public candidate and logo
owned by `examples/fmi/veragrid_standard_examples/tools_page`. See
[`SUBMISSION_READINESS.md`](SUBMISSION_READINESS.md) for the pre-submit checks.
