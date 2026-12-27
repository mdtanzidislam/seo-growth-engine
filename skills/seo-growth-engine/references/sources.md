# Data sources: use what the user has

Work with whatever is available and name what is missing. Nothing here is required except Search Console, and even that has a fallback.

## Order of trust

1. **First-party:** Search Console, GA4, Bing Webmaster Tools, server logs, the site itself
2. **Observed by you today:** live search results, competitor pages
3. **Vendor estimates:** search volume, difficulty, traffic estimates, authority scores, backlink indexes

Never mix levels in one number. Label estimates with vendor, country and date.

## Connected tools

Look at the tools available in this session before opening a browser. Match by what a tool does, not by its name.

| Need | Typical connected tools | Without one |
|---|---|---|
| Clicks, impressions, position | a Search Console connector | read it in the browser (`browser.md`) or use exports |
| Visits, engagement, key events | a Google Analytics connector | GA4 in the browser |
| Keyword volume and difficulty | Semrush, Ahrefs, SE Ranking, DataForSEO, Ubersuggest | write "not available"; rank by impressions and relevance |
| Backlinks | the same tools | Search Console's Links report |
| Large crawls | Screaming Frog, Sitebulb | `site_check.py` for up to a few hundred pages |
| Publishing | a WordPress or other CMS tool, or the site's repository | give the user a change sheet |

Vendor tools often charge credits per row. Say what a call will use, ask for few rows, and get a yes before anything that costs money.

## GA4

What to read, always with the same dates as Search Console and a last-year comparison:

1. **Sessions by default channel group** (Reports > Acquisition > Traffic acquisition). Save as `channel,now,before`.
2. **Sessions by landing page, organic search only** (Reports > Engagement > Landing page, filter: session default channel group = Organic Search). Save as `page,now,before`.
3. Engaged sessions and key events for the top landing pages, to see which clicks are worth winning back.

Watch for: property and time zone, thresholding or "(other)" rows, sampling notice, consent mode changes, and `(not set)` landing pages. Organic Search in GA4 includes Bing and other engines, so split by source when the gap matters.

## Bing Webmaster Tools

1. **Search Performance:** clicks and impressions by page for the same dates. Save as `page,now,before`. If the history does not reach last year, compare with the earliest matching period and say so.
2. **AI Performance:** pages cited in Copilot and Bing's AI answers, and the queries behind them. These are citations, not clicks. Report them on their own.

If the site is not verified in Bing, say that it can be added and carry on without it. Do not add or verify a site for the user without a yes.

## Reading any of these in the browser

Check account and property first. Read tables as text or through the page's own cells, save them as the small CSV files above, and compare the totals with the screen.

### GA4 by address (tested December 2026)

`A` is the account number and `P` the property number, both visible in the address of any report (`#/aApP/...`). Dates are `YYYYMMDD`; `date10` and `date11` are the comparison.

```
https://analytics.google.com/analytics/web/#/aApP/reports/explorer?params=_u..nav%3Dmaui%26_u.date00%3DSTART%26_u.date01%3DEND%26_u.date10%3DSTART2%26_u.date11%3DEND2&r=lifecycle-traffic-acquisition-v2
```

- Search engines side by side: add `%26_r.explorerCard..seldim%3D%5B%22sessionSourceMedium%22%5D` inside `params`
- Landing pages: use `r=landing-page`, with `%26_r.explorerCard..rowsPerPage%3D250`
- Only Google organic: add `%26_r..dataFilters%3D%5B%7B%22type%22:1,%22fieldName%22:%22sessionSourceMedium%22,%22evaluationType%22:1,%22expressionList%22:%5B%22google%20%2F%20organic%22%5D,%22complement%22:false,%22isCaseSensitive%22:true,%22expression%22:%22%22%7D%5D`

Wait about 15 seconds, then check on screen that the dates and the filter chip appear. GA4 can change these addresses; if one does not work, set the report by hand. Each item takes four table rows with a comparison (name, now, before, change). Read them like this:

```js
const c=[...document.querySelectorAll('table')].map(t=>[...t.rows].map(r=>[...r.cells].map(x=>x.innerText.trim().replace(/\s+/g,' ')))).sort((a,b)=>b.length-a.length)[0];
const n=s=>+(s||'0').split(' ')[0].replace(/,/g,''), out=[c[1].slice(1,3).join(' ')]; let b='';
for(let i=0;i<c.length;i++) if(/^\d+$/.test(c[i][0])){const l=[c[i][1],n(c[i+1][2]),n(c[i+2][2])].join('|'); if((b+l).length>900){out.push(b);b=''} b+=l+'\n'}
out.push(b); out
```

GA4 landing pages come without the trailing slash; the scripts match them anyway. Many `(not set)` landing pages, or Direct rising with very short visits, are findings about data quality. Report them, and do not count them as search traffic.

### Bing Webmaster Tools

If it opens its public start page, the user is not signed in there. Say so and use GA4's Bing rows. The Bing steps above come from its documentation and have not been run on a live account yet. If a screen differs, read what is there and say so.
