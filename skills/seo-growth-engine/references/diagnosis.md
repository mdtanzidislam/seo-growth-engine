# Why did clicks drop?

This is the question the skill is built for. Work through it in this order, because each step can make the later ones pointless.

## 1. Is it a loss at all?

Compare with the same weeks last year **and** with the recent period. State both. A site can be up on last month and down by half on last year.

Then find the day. A comparison of two periods hides when it happened, and a site can lose half its traffic in three days:

```bash
python3 scripts/timeline.py --daily daily.csv
```

`daily.csv` holds date and clicks for as long as Search Console keeps them (16 months; the `breakdown=date` table). The script reports sudden steps only and lists Google updates that overlap. A sudden step points to an event: an update, a release, a robots or redirect change, a hosting fault. No step points to slow causes. Compare the four weeks after the step with the four weeks before it, on the same weekdays, not only with last year. About one flat site in five still gets one false step a year, so check the chart.

## 2. Is the measuring right?

Compare Search Console clicks with GA4 organic sessions. They never match exactly; look at the change, not the level.

| Search Console | GA4 organic | Reading |
|---|---|---|
| down | down by about the same | the loss is real |
| steady | down | tracking, consent or tag problem. Find which templates went dark |
| down | steady | different dates, site or search engines, or changed channel rules |
| down | every channel down | outage, tracking or demand, not only search |

## 3. Is it only Google?

Bing on the same pages and weeks is a useful outside check. Bing steady while Google falls points toward Google itself. Both falling points to demand, season or a broken site. Both falling, but Google much more, means a shared part and a Google part: say so instead of picking one. Ignore Bing when it had fewer than about 100 clicks.

No Bing Webmaster Tools? GA4 sessions by source / medium give the same check (`google / organic`, `bing / organic`, `duckduckgo / organic`, `yahoo / organic`). Yahoo and DuckDuckGo draw largely on Bing, so they are not independent votes. Pass that table to `--channels`.

## 4. Split the loss

```bash
python3 scripts/diagnose.py --now now.csv --before last-year.csv --recent last-month.csv \
  --ai ai.csv --ga4 ga4.csv --channels channels.csv --bing bing.csv --brand "brand" --json diagnosis.json
```

- **demand:** the pages were shown less often
- **ranking:** positions got worse, valued with this site's own CTR curve
- **result page:** clicks lost although position held. AI answers, ads, other features or a weaker snippet
- **disappeared / new:** queries or pages present in only one period

The parts add up exactly to the change. The boundary between ranking and result page is an estimate, better with page + query rows than with page rows. A page that sinks is also shown less. The script counts that as ranking, and uses rows that kept their position to estimate how far demand itself moved. Still check `demand` against Google Trends.

## 5. Is it AI answers?

"AI took our clicks" is easy to say and hard to show. With `--ai` the script compares pages often shown in Google's AI features with pages rarely shown there. If both lost the same share of CTR, AI is not the main cause. If exposed pages lost clearly more, the case is stronger. It is still an association: exposed pages are often informational and may differ in other ways.

## 6. Say it plainly

Give, in this order: what happened, the largest cause with clicks and confidence, what was ruled out, what is still unknown, and one next action. Name the pages. Never add up causes the script did not separate, and never blame a Google update on dates alone. Dates plus lower positions plus a much smaller fall in other engines is a reasonable case; write "likely", and say what else happened that week.

## What to do for each cause

| Cause | Do | Do not |
|---|---|---|
| Pages missing | Fix indexing first | Rewrite them |
| Tracking | Repair the tag, mark the gap in reports | Report a traffic loss |
| Demand | Check the trend, move effort to living topics | Refresh dying topics |
| Ranking | Study who overtook you, then refresh or merge | Change pages that held |
| Result page | Give a reason to click beyond the answer, improve the snippet, build direct and email audiences | Rewrite for rank that you already have |
