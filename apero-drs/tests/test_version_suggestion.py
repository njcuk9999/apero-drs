#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for suggested APERO version calculation."""

import os
import subprocess
from pathlib import Path

from apero.tools.module.documentation import drs_changelog
from apero.tools.recipes.dev import apero_version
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


def test_move_tag_to_head_can_be_restored(tmp_path: Path) -> None:
    """The current tag can be moved to HEAD and restored exactly."""
    repository = tmp_path / 'repository'
    repository.mkdir()
    subprocess.run(
        ['git', 'init'], cwd=repository, check=True, capture_output=True
    )
    subprocess.run(
        ['git', 'config', 'user.email', 'test@example.com'],
        cwd=repository, check=True, capture_output=True
    )
    subprocess.run(
        ['git', 'config', 'user.name', 'Test User'],
        cwd=repository, check=True, capture_output=True
    )
    tracked_file = repository / 'tracked.txt'
    tracked_file.write_text('first\n')
    subprocess.run(
        ['git', 'add', 'tracked.txt'], cwd=repository, check=True,
        capture_output=True
    )
    subprocess.run(
        ['git', 'commit', '-m', 'First'], cwd=repository, check=True,
        capture_output=True
    )
    subprocess.run(
        ['git', 'tag', '-a', '0.8.342', '-m', 'Version 0.8.342'],
        cwd=repository, check=True, capture_output=True
    )
    original_reference = subprocess.check_output(
        ['git', 'rev-parse', '0.8.342'], cwd=repository, text=True
    ).strip()
    tracked_file.write_text('second\n')
    subprocess.run(
        ['git', 'commit', '-am', 'Second'], cwd=repository, check=True,
        capture_output=True
    )
    head = subprocess.check_output(
        ['git', 'rev-parse', 'HEAD'], cwd=repository, text=True
    ).strip()

    cwd = Path.cwd()
    try:
        os.chdir(repository)
        saved_reference = apero_version.move_tag_to_head('0.8.342')
        tagged_head = subprocess.check_output(
            ['git', 'rev-parse', '0.8.342^{}'], text=True
        ).strip()
        assert saved_reference == original_reference
        assert tagged_head == head
        apero_version.restore_tag_reference('0.8.342', saved_reference)
        restored_reference = subprocess.check_output(
            ['git', 'rev-parse', '0.8.342'], text=True
        ).strip()
        assert restored_reference == original_reference
    finally:
        os.chdir(cwd)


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


def test_merge_empty_unreleased_section(tmp_path: Path) -> None:
    """An empty unreleased section should be removed when a tag exists."""
    changelog = tmp_path / 'changelog.md'
    content = (
        '(unreleased)\n'
        '------------\n'
        '\n'
        '0.8.342 (2026-11-27)\n'
        '--------------------\n'
        '- Existing change. [Author]\n'
    )
    changelog.write_text(content)

    drs_changelog.merge_unreleased_into_latest(str(changelog))

    merged = changelog.read_text()
    assert '(unreleased)' not in merged
    assert '- Existing change.' in merged


def test_merge_unreleased_without_tag_is_noop(tmp_path: Path) -> None:
    """A changelog without a tagged section should remain unchanged."""
    changelog = tmp_path / 'changelog.md'
    content = '(unreleased)\n------------\n- New change. [Author]\n'
    changelog.write_text(content)

    drs_changelog.merge_unreleased_into_latest(str(changelog))

    assert changelog.read_text() == content
