#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for suggested APERO version calculation."""

from pathlib import Path

from apero.tools.module.documentation import drs_changelog
from apero.tools.recipes.dev.apero_version import suggest_version_from_dates


def test_suggest_version_counts_distinct_commit_days() -> None:
    """Each distinct commit day should add one subversion."""
    commit_dates = [
        '2026-11-01',
        '2026-11-01',
        '2026-11-02',
        '2026-11-05',
    ]

    suggested_tag = suggest_version_from_dates(
        '0.8.120', commit_dates
    )

    assert suggested_tag == '0.8.123'


def test_suggest_version_advances_when_no_commits_exist() -> None:
    """A suggestion should still be the next version if there are no commits."""
    suggested_tag = suggest_version_from_dates('0.8.120', [])

    assert suggested_tag == '0.8.121'


def test_merge_unreleased_into_latest(tmp_path: Path) -> None:
    """Unreleased entries should move beneath the newest tagged section."""
    changelog = tmp_path / 'changelog.md'
    content = (
        'Changelog\n'
        '=========\n'
        '\n'
        '(unreleased)\n'
        '------------\n'
        '- New change. [Author]\n'
        '\n'
        '0.8.342 (2026-11-27)\n'
        '--------------------\n'
        '- Existing change. [Author]\n'
        '\n'
        '0.8.341 (2026-11-26)\n'
        '--------------------\n'
        '- Older change. [Author]\n'
    )
    changelog.write_text(content)

    drs_changelog.merge_unreleased_into_latest(str(changelog))

    merged = changelog.read_text()
    assert '(unreleased)' not in merged
    assert merged.index('- New change.') < merged.index('- Existing change.')
    assert merged.index('0.8.342') < merged.index('- New change.')
    assert merged.index('- Existing change.') < merged.index('0.8.341')


def test_merge_unreleased_without_tag_is_noop(tmp_path: Path) -> None:
    """A changelog without a tagged section should remain unchanged."""
    changelog = tmp_path / 'changelog.md'
    content = '(unreleased)\n------------\n- New change. [Author]\n'
    changelog.write_text(content)

    drs_changelog.merge_unreleased_into_latest(str(changelog))

    assert changelog.read_text() == content
