# Changelog

## 0.9.0

First public beta.

- Find: reads Search Console in the user's browser or from exports, diagnoses declines, finds near-page-one queries, weak CTR and overlapping pages
- Site check: indexing signals, duplicates, broken internal links, orphans, click depth
- Guard: before and after comparison around site updates
- Diagnose: splits a click change into demand, ranking and result page, compares pages shown in AI answers with the rest, and cross-checks GA4 and Bing
- Timeline: finds the day clicks broke and lists Google updates that overlap
- Next action: one step from just a site name, and a reminder when a change is ready to measure
- Works with connected data tools (Semrush, Ahrefs, Ubersuggest, Search Console) and without them
- Prove: compares changed pages with unchanged ones, with a check for pages that were only bouncing back from a dip
- Benchmarked against plain Claude; results, including a loss, are in the README
- Know: 146 sources and 60 findings, graded by strength of proof
