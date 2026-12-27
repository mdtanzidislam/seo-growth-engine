# Data: what each table unlocks

With a browser connected, read these tables on screen (`browser.md`). The export route is the fallback.

| File | How to get it | Unlocks |
|---|---|---|
| Pages tab, Compare on | Search Console > Performance > Date > Compare > Export | Declines |
| Page + query rows, two periods | Search Console API, Looker Studio table export, or a Sheets add-on | All of the above plus overlap, CTR gaps, near page one |
| Page + query + date rows | Same sources | Also week-by-week switching between two of your pages |
| Page + date rows | Same sources | `prove.py measure` |

The standard Search Console download puts pages and queries in separate files. They cannot be joined afterwards, so overlap checks need one of the other routes.

## Rules for clean comparisons

- Use equal-length periods with the same weekdays (28 days against the previous 28).
- For seasonal topics compare with the same weeks last year (`--yoy` on a dated file).
- Use final data only. The most recent two or three days are usually incomplete.
- Same search type, country and device filters in both files.

## Definitions the script uses

- **Decline:** at least 30 clicks before, and down 20% or more.
  - `gone`: no impressions now
  - `ranking_loss`: average position worse by 1.0 or more
  - `demand_or_coverage_loss`: impressions down 20% or more, position steady
  - `click_loss`: rank and impressions steady, CTR down 15% or more
- **Near page one:** position 4 to 20 with 200 or more impressions. The upper bound assumes the site's own CTR near position 3.
- **Low CTR:** below 60% of this site's own CTR at the same position, and unlikely to be chance.
- **Overlap:** two or more pages each with 15% or more of a query's impressions. It is a candidate only.

Thresholds are starting points. Lower `--min-impr` and `--min-clicks` for small sites, and say that the findings are then noisier.

## Limits to state when they matter

- Search Console leaves out rare queries, so query sums are lower than page totals.
- Average position hides variation by country, device and result type.
- Search Console has a separate generative AI report (beta in December 2026). Check its date range before comparing: a jump can come from wider AI coverage, a reporting change, or both.
