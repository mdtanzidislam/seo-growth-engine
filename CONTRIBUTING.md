# Contributing

The most useful contribution is evidence.

## Add a finding

Open a pull request that adds a row to `skills/seo-growth-engine/assets/knowledge.json` with:

    python3 skills/seo-growth-engine/scripts/learn.py add my-finding.json

- One claim per finding, in your own words
- Link to the original study, not an article about it
- Choose the method honestly. No control group means `case`
- Failed tests and "no difference" results are as welcome as wins
- Say so if you or the publisher sell what the finding praises

`references/learning.md` has the format and the grades.

## Change code

Keep to the Python standard library. Add a test and run `python3 skills/seo-growth-engine/tests/test_engine.py`.

Never include client names, Search Console data or access keys.
