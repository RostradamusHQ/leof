# Sentinel's independent regression tests (unmodified)

The files in this folder, except this ATTRIBUTION.md, are **Sentinel's independent acceptance tests** from the
RC4 acceptance audit (deliverable SEN-LOEF-rc4-regression-tests.zip, folder tests/). They were written by
Sentinel, not by the LOEF developers, and are kept **byte-for-byte unmodified** so that they stay independent.
README.md is Sentinel's own README.

| File | sha256 (identical to the Sentinel deliverable) |
|---|---|
| README.md | 6261df6170b8c3edb3289fa0882dd8c62f6ca6d34552918568325093fd7154f7 |
| sentinel_accuracy.py | 528aaa5fbf518a94702834eb882722050b5182c654307d78cfa501e1abbe7bf5 |
| sentinel_browser.js | 33f6774c6b7f425566623ef771557ad587f48ceeac621be92ab3d84c4aa2aa2b |
| sentinel_players.py | 772082f8871394f90da7774b55e04568470719adc7eaaad45919a1bc73ee6e46 |
| sentinel_refresh_tests.py | 937fbe87cdb0c7b88c8d0fbeb5364384cbdf47c8c0c1545fdd40370ca7b7ec6c |

Do not edit these files. If an adjustment is ever needed, put it in a separate adapter. The adapter used by
the permanent QA suite is scripts/qa/sentinel_adapter.py. It runs Sentinel's refresh harness for
scenario S10 (validate after the 2026 season is marked complete) and S09 (week 14 completes) and asserts the
behaviour Sentinel's README expects after the corrections:
- S10: validate passes.
- S09: Week 14 rows appear in the developer accuracy suites.

sentinel_accuracy.py, sentinel_players.py and sentinel_browser.js need Sentinel's capture layout or Playwright
and are run by hand (see Sentinel's README). They are not part of run_all.
