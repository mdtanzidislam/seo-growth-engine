# Decide: one action per page

Work down this list and stop at the first match.

1. **Fix technical.** The page is not indexed, has the wrong canonical, redirects, is blocked, returns an error or lost its main content. Repair it and wait for a recrawl before judging the content.
2. **Leave.** Small or noisy change, a seasonal pattern that repeats last year's, a change under eight weeks old still being measured, or two of your pages both on page one.
3. **Re-aim.** The result page now answers a different need (tools instead of articles, videos, product listings, forum threads). Either serve the new need or target a query whose results still match your format.
4. **Merge.** Two of your pages serve the same need and neither does it well.
5. **Differentiate.** Two pages overlap but serve different needs. Sharpen title, H1, opening and internal anchors on each.
6. **Improve snippet.** Position is steady but CTR is low against your own pages.
7. **Refresh.** Same need, you lost ground, and you can name what the winners do better.

## Read the live results before 3 to 7

Search the main query in the target country, signed out where possible. Write down:
- dominant format, and what sits above the first normal result
- who now ranks above the page and what a reader gets there that yours lacks
- how fresh the winners are, and whether freshness matters for this query
- questions the results leave unanswered

If you could not view live results, say so and lower your confidence.

## Same need or different need?

Open the results for both queries. If most of the top ten are the same URLs, search engines treat them as one need. If the two lists barely share a URL, keep separate pages. In between, decide by what a reader wants to do next.

## Merge safely

1. Choose the surviving URL by relevance first, then external links, then clicks. Keep the URL unless it is misleading.
2. List what the retiring page has that is worth keeping: ranking queries, unique sections, images, comments.
3. Move that material into the survivor **before** redirecting.
4. 301 the old URL directly to the survivor, one hop.
5. Update internal links, navigation and the sitemap.
6. Snapshot with `guard.py`, then log both URLs with `prove.py`.

A canonical tag is not a substitute for merging two different articles. Do not redirect an old page to the homepage or to an unrelated article.

## Deleting

Low traffic alone is not a reason. Check links, conversions, direct visits and seasonality first. Return 410 or 404 only when nothing relevant could receive the redirect.
