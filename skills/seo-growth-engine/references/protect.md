# Protect: catch breakage around site changes

1. Choose 20 to 100 URLs: the top pages by clicks, plus one or two of every template (post, category, home, product, author, forum thread).
2. Snapshot just before the change. Confirm the baseline itself is healthy; a baseline of 403 errors protects nothing.
3. Make sure a backup exists and someone knows how to restore it.
4. After the change, clear caches, snapshot again, and diff.
5. For CRITICAL items on many URLs, recommend rolling back first and diagnosing second.

| Finding | Usual cause |
|---|---|
| noindex on every page | "Discourage search engines" setting, or staging settings copied to live |
| Canonical to another host | Staging domain left in the database or SEO plugin |
| Schema or title missing | SEO plugin disabled, or theme override |
| Page text down over 40% | Content now loaded by JavaScript, or a builder shortcode broke |
| Internal links down over 40% | Menu, related-posts block or footer lost |

The script reads the HTML the server sends. It does not run JavaScript or measure speed or appearance. Check key templates in a browser too.

## Regular rhythm

- Before and after every update: guard
- Weekly: guard on the top pages
- Monthly: find_opportunities and site_check
- About six weeks after each change: prove
