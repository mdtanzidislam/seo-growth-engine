# Technical and internal-link work

`site_check.py` reads each page in the sitemap as a crawler would: server HTML, no JavaScript. Take its findings in this order.

## 1. Can the page be indexed?

| Finding | Check, then act |
|---|---|
| `listed_but_noindex` | Intended? Remove it from the sitemap. Not intended? Remove noindex. |
| `in_sitemap_but_blocked_by_robots` | Blocking and listing contradict each other. Note that a blocked page cannot have its noindex read. |
| `canonical_points_elsewhere` | Correct only for true duplicates. |
| `listed_page_error`, `listed_page_redirects` | List only final URLs that return 200. |
| `several_canonicals` | Usually two SEO plugins or a theme and a plugin both writing tags. |
| `could_not_read` | Often a firewall. Confirm in a browser and with URL Inspection in Search Console. |

Search Console's URL Inspection shows what Google actually holds. Prefer it over the crawl when they disagree.

## 2. Can it be found and understood through links?

- `broken_internal_link`, `internal_link_redirects`: correct the link at its source, starting with the most linked. A template link fixes many pages at once.
- `no_internal_links_found`: decide first whether the page deserves to exist. If yes, link to it from two to five closely related pages, inside the text.
- `only_1_or_2_internal_links`: worth fixing when the page is also near page one in the search data.
- `more_than_4_clicks_from_home`: add a hub or category route for pages that matter.
- `only_generic_anchor_text`: describe the destination in natural words. Do not repeat one exact keyword everywhere.

For each proposed link give: source page, sentence it goes in, anchor, destination, why a reader would click. Link counts include menus and footers, so look at the real page before calling it well linked.

## 3. Page elements

Duplicate titles matter most when the pages compete. A missing description is minor. Several H1 tags are untidy and rarely the cause of a drop. Say so rather than inflating the list.

## 4. Speed

Judge by field data from real visitors (Core Web Vitals in Search Console or PageSpeed Insights), by template. A lab score alone is not a ranking diagnosis. Fix the largest cause on the worst template with real traffic.

## 5. Moves and redesigns

Map every old URL that has traffic or links to its closest new page, one hop, 301. Test the map before launch, keep the old sitemap for checking, snapshot with `guard.py`, and keep redirects long term. Avoid changing URLs, design and content all at once; if traffic drops nobody will know why.
