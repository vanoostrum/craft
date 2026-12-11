# Copyright (C) 2026 Theo van Oostrum
"""The nextjs profile holds the rules of its spec that no other profile has."""

from tests.skill_text import NEXTJS, after, profile_rule


def test_nextjs_version_rule_names_the_changes_of_15_and_16() -> None:
    """Async request APIs from 15; `proxy.ts` and no `next lint` from 16."""
    text = profile_rule(NEXTJS, "The APIs of the installed Next.js version.")
    from_15 = after(text, "From 15, ", "From 16, ")
    from_16 = after(text, "From 16, ")
    for api in ["`params`", "`searchParams`", "`cookies()`", "`headers()`"]:
        assert api in from_15, api
    assert "async" in from_15
    assert "`proxy.ts` replaces `middleware.ts`" in from_16
    assert "`next lint` is gone" in from_16


def test_nextjs_rethrow_rule_names_unstable_rethrow() -> None:
    """A `catch` around `notFound()` or `redirect()` rethrows the control flow."""
    assert "`unstable_rethrow(error)`" in profile_rule(
        NEXTJS, "Rethrow Next.js control flow."
    )
