# SEO Growth Engine

**Find out why your clicks dropped, and check whether the fix worked.**

Most SEO tools hand you a list of tips. This agent skill reads the data you already have (Search Console, GA4, Bing), finds where your search traffic is leaking, fixes it with you, and then tests whether the fix worked. Every tactic it suggests carries a grade that tells you how strong the evidence is.

> Status: public beta (0.9.0). It has been run on real data from two sites so far: Search Console on both, GA4 on one.

## What it does

| Step | Question it answers |
|---|---|
| **Find** | On which day did it break? Which pages lost clicks, and was it rank, season, AI answers, or a tracking fault? |
| **Decide** | What is the one thing to do next? Refresh, merge, fix, or leave alone? |
| **Fix** | What exactly should change on the page? |
| **Protect** | Did a plugin update or redesign break your SEO? |
| **Prove** | Did the work help, compared with pages you did not touch? |
| **Know** | What does Google say, and what has actually been tested? |

## Install

**Claude Code**

    /plugin marketplace add mdtanzidislam/seo-growth-engine
    /plugin install seo-growth-engine@tanzid-seo

**Claude app:** download `seo-growth-engine.skill` from [Releases](https://github.com/mdtanzidislam/seo-growth-engine/releases) and upload it where you manage your skills.

**Other agents that read SKILL.md:** copy `skills/seo-growth-engine` into your agent's skills folder.

## Try it

Keep Search Console open and signed in, connect a browser tool, and ask:

> My organic traffic feels flat. Read my Search Console and tell me what is really happening.

> I am about to update my WordPress plugins. Take an SEO snapshot first.

> Does adding schema help me get cited in AI Overviews?

> Just the site name: example.com. What is the one thing I should do next?

No browser tool? Search Console exports work too. If you have Semrush, Ahrefs, Ubersuggest or a Search Console connector, it uses them; it does not need them.

## Does it beat plain Claude? We tested

**Not on the tests we ran.** We made up two sites with known answers and gave the same data to plain Claude (Sonnet) and to Claude with a skill, two runs each. We designed the tests ourselves, and they are small.

| Test | Plain Claude | `marketingskills` | This skill |
|---|---|---|---|
| Why did clicks drop? (6 planted problems) | all found, both runs | all found, both runs | all found, both runs |
| Which of 12 changes worked? | 12 of 12, twice | not tested | 11 of 12, twice |

The second result was our mistake: the measuring script called one random jump a win. We made its rule stricter and checked the new rule on 40 fresh simulated sites, where it wrongly marked 4% of changes that did nothing and found 88% of real effects. The table keeps the original score.

So if you already have clean exports in hand, a strong model may do as well without this skill. What the skill adds is the work around that: the steps for getting the data out of your browser, a record of what you changed and when, a reminder to measure it, a check before and after site updates, and graded sources. We have not tested those parts against plain Claude.

## Why compare with last year

A real pattern this skill is built to catch, shown with made-up numbers:

| | Clicks | Average position |
|---|---|---|
| Last month | 9,400 | 7.0 |
| This month | 10,000 | 6.9 |
| Same month last year | 21,000 | 8.2 |

Against last month the site looks healthy. Against last year it lost half its clicks while ranking better. That is not a content problem you can rewrite away, and most audits miss it.

Comparing periods is not enough either. A site far below last year can look like a slow decline when most of the loss came within a few days, during a Google core update. So the skill also reads daily clicks, finds the day it broke, and checks whether other search engines fell at the same time.

## How evidence is graded

| Grade | Meaning | How to use it |
|---|---|---|
| A | Google or Bing says so | Follow it |
| B | Tested with a control group, or a review of such tests | Try it and measure |
| C | Seen across many sites, not tested | A reason to test |
| D | One site's story or a news report | An idea |
| E | Opinion | Background |

    python3 skills/seo-growth-engine/scripts/learn.py ask schema

## Privacy and safety

- Python standard library only. No API key, no account, no tracking
- The scripts request only the site you point them at
- Nothing on your site changes without your approval

## Limits

- No keyword volume or backlink data of its own. It reads your tools for that
- The scripts read server HTML and do not run JavaScript. The site check has been tested on sample sites, not yet on a large live one
- The browser steps for Search Console and GA4 were tested on a real account. The Bing Webmaster Tools steps have not been yet
- "Likely helped" is evidence, not proof of cause. In simulated sites, about 4 in 100 changes that did nothing were still marked helped or hurt; real sites are messier
- The sudden-step finder still reported about one false step per five flat site-years in simulation, and missed some 30% falls. Look at the chart too
- The source list was compiled in December 2026. At release, 24 of the 146 sources had been opened directly; the rest came from indexes, reference lists and search results

## Contributing

Tests that failed are as welcome as tests that worked. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Author

Built by [Tanzid Al Tuhin](https://tanzidaltuhin.com), SEO specialist.

Written from scratch after studying public SEO skills, including claude-seo, RomeoSEO/seo-skills, superseo-skills, Illyism/seo-skills and iannuttall/seo. No text or code was copied from them. [MIT license](LICENSE).
