# Prove: measuring and reporting honestly

## How the test works

For each logged change the script takes 28 days before it, skips 7 days, then takes 28 days after. Where the data allows it uses 56 days on a side, which finds more real effects. It works out how unchanged pages moved over the same days and asks how far this page is from that trend, given how much pages of its size normally jump around.

- **likely helped:** at least 10% above trend, and at least 2.4 times the normal random movement
- **likely hurt:** the mirror image
- **no clear effect:** anything between. A note says "leans up" or "leans down" when it came close; measure those again later
- **too early / not enough history / too few clicks / too few unchanged pages:** no verdict is possible

**Dip check.** A page picked right after a bad month tends to bounce back untouched. When the page had dropped 15% or more just before the change and is now only back to its earlier level, the script does not count it as a win. It needs 56 days of history before the change, so export at least that much.

In 40 simulated sites with known answers, 4 in 100 changes that did nothing were still marked helped or hurt, and 88 in 100 real effects (+30%, +50% or -40%) were found. Those sites are simpler than real ones, so expect somewhat worse. One "likely helped" is encouraging; several similar changes that mostly helped is a pattern worth repeating.

## What it cannot tell you

- Pages picked **because** they had just dropped often recover somewhat by themselves. The dip check catches clear cases only. Say this when reporting refreshes of declining pages.
- Several changes on one page in the same window cannot be separated.
- Seasonal pages move differently from the rest of the site. Compare year on year too.
- A redirected page's clicks move to the survivor. For merges, add both old pages together before judging.

Log on the day a change goes live. For the hypothesis, write what should move and by when: "Position for 'best X' returns to top 5 by mid-May".

## Client report

Keep it to one or two pages, in the client's language and without jargon.

1. **Bottom line:** two or three sentences. What happened to search traffic, and why, with confidence stated.
2. **Results:** a small table with this period, previous period, same period last year. Name the source and dates.
3. **Work done and what it did:** change, date, verdict. Include neutral and negative results.
4. **Problems prevented or fixed**
5. **Next month:** up to five actions, each with the reason and who does it
6. **Needed from you:** decisions or access

Do not claim credit for a sitewide rise that unchanged pages shared. Clients who see honest "no effect" lines trust the wins.
