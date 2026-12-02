"""Real adapters for the tools used in production.

Each one reads its key from the environment and calls the vendor's real endpoint shape.
None of them is used by the demo or the tests: `sources.FixtureSources`, `RuleJudge` and
`RuleSiteClassifier` are the defaults, so everything runs offline with no keys.
"""
