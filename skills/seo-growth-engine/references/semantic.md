# Semantic structure and query patterns

Use this when planning a topic, structuring a page, or splitting Search Console queries by need.

**Grade of this advice:** much of semantic SEO comes from search patents and practitioners' experience. A patent shows an idea a search engine described. It does not show that the idea is live or how much it matters. Treat the structural advice below as good editing that is worth testing, not as a ranking formula. Do not quote made-up authority equations or exact word counts as facts.

## Map the topic

1. **Main entity:** the one thing the page or section is about, named consistently.
2. **Attributes readers compare or ask about:** cost, size, time, safety, steps, exceptions.
3. **Relations:** what it belongs to, what it is confused with, what comes before and after it.
4. **Boundary:** neighbouring subjects this site should not cover. A clear boundary prevents thin, off-topic pages.

One page serves one main need. Give an attribute its own page only when people search for it separately and there is enough to say.

## Structure a page

- First sentence of a definition: `[Thing] is a [category] that [what sets it apart].`
- Turn the main sub-needs into headings, in the order a reader needs them. Questions work well when people really ask them.
- Answer directly under the heading, then give conditions, evidence and exceptions.
- When comparing A and B, cover the same points in the same order for both.
- State numbers with unit, condition and source.
- Link related pages where the reader needs them, with anchor text that names the destination.

## Search Console regex filters

Set the query filter to "Custom (regex)". These use RE2 syntax and are not case sensitive.

| Need | Pattern |
|---|---|
| Questions | `^(what\|how\|why\|when\|where\|who\|which\|can\|does\|is\|are\|will\|should)\b` |
| Four or more words | `^\S+(\s+\S+){3,}$` |
| Seven or more words, often conversational | `^\S+(\s+\S+){6,}$` |
| Comparing | `\b(best\|top\|vs\|versus\|compare\|alternatives?\|reviews?\|difference)\b` |
| Buying | `\b(buy\|price\|cost\|cheap\|discount\|deal\|coupon\|near me)\b` |
| Fixing a problem | `\b(fix\|repair\|error\|not working\|problem\|broken\|stuck)\b` |
| Freshness expected | `\b(20[2-9][0-9]\|new\|latest\|today\|update)\b` |

In the table `\|` stands for a plain `|`. Remove the backslash before use. For other languages, translate the words.

Exclude the brand first. Then compare each group year over year: losses in question queries with steady position point to answers on the result page, while losses in comparison queries with worse position point to competitors.
