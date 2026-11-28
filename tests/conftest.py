"""Test configuration: property tests draw the same examples in every run."""

from hypothesis import settings

settings.register_profile("repo", derandomize=True, deadline=None, database=None)
settings.load_profile("repo")
