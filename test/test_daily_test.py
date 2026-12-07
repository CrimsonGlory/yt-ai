#!/usr/bin/env python3
"""Unit tests for daily-test commit splitting and push guards."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from devscripts import daily_test as dt


def test_is_daily_test_subject():
    assert dt.is_daily_test_subject('[daily-test] Fix Foo')
    assert dt.is_daily_test_subject('[daily-test] Update changelog and site metadata')
    assert not dt.is_daily_test_subject('[upstream] Merge yt-dlp master (abc)')
    assert not dt.is_daily_test_subject('Fix Foo')


def test_split_reset_base_all_daily_test():
    old = 'aaa'
    rows = [
        ('ccc', '[daily-test] Fix Bar'),
        ('bbb', '[daily-test] Fix Foo'),
    ]
    assert dt.split_reset_base(old, rows) == old


def test_split_reset_base_stops_at_upstream_merge():
    old = 'aaa'
    rows = [
        ('eee', '[daily-test] Fix Bar'),
        ('ddd', '[daily-test] Fix Foo'),
        ('ccc', '[upstream] Merge yt-dlp master (abc)'),
        ('bbb', '[daily-test] Fix Older'),
    ]
    assert dt.split_reset_base(old, rows) == 'ccc'


def test_split_reset_base_empty():
    assert dt.split_reset_base('aaa', []) == 'aaa'


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ['git', *args], cwd=str(repo), check=True,
        capture_output=True, text=True)


def _init_repo(tmp_path: Path) -> Path:
    repo = tmp_path / 'repo'
    repo.mkdir()
    _git(repo, 'init', '-b', 'master')
    _git(repo, 'config', 'user.name', 'Test')
    _git(repo, 'config', 'user.email', 'test@example.com')
    return repo


def _write(repo: Path, rel: str, content: str) -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding='utf-8')


def _head(repo: Path) -> str:
    return _git(repo, 'rev-parse', 'HEAD').stdout.strip()


def _subjects(repo: Path) -> list[str]:
    out = _git(repo, 'log', '--format=%s').stdout.splitlines()
    return [ln.strip() for ln in out if ln.strip()]


@pytest.fixture
def split_repo(tmp_path, monkeypatch):
    repo = _init_repo(tmp_path)
    monkeypatch.setattr(dt, 'REPO', repo)
    _write(repo, 'yt_dlp/extractor/foo.py', 'foo = 1\n')
    _write(repo, 'yt_dlp/extractor/bar.py', 'bar = 1\n')
    _write(repo, '.github/workflows/core.yml', 'name: core\n')
    _git(repo, 'add', '-A')
    _git(repo, 'commit', '-m', 'init')
    old_head = _head(repo)

    _write(repo, '.github/workflows/core.yml', 'name: core-upstream\n')
    _git(repo, 'add', '--', '.github/workflows/core.yml')
    _git(repo, 'commit', '-m', '[upstream] Merge yt-dlp master (abc123)')
    upstream = _head(repo)

    _write(repo, 'yt_dlp/extractor/foo.py', 'foo = 2\n')
    _write(repo, 'yt_dlp/extractor/bar.py', 'bar = 2\n')
    _git(repo, 'add', '--', 'yt_dlp/extractor/foo.py', 'yt_dlp/extractor/bar.py')
    _git(repo, 'commit', '-m', '[daily-test] Fix 2 failing tests')
    return repo, old_head, upstream


def test_splitter_does_not_reset_through_upstream_merge(split_repo):
    repo, old_head, upstream = split_repo
    created = dt.finalize_per_fix_commits(old_head)
    subjects = _subjects(repo)
    assert '[upstream] Merge yt-dlp master (abc123)' in subjects
    assert subprocess.run(
        ['git', 'merge-base', '--is-ancestor', upstream, 'HEAD'],
        cwd=str(repo)).returncode == 0
    assert (repo / '.github/workflows/core.yml').read_text(encoding='utf-8') == (
        'name: core-upstream\n')
    assert '[daily-test] Fix 2 failing tests' not in subjects
    daily = [s for s in subjects if s.startswith('[daily-test]')]
    assert sorted(daily) == ['[daily-test] Fix bar', '[daily-test] Fix foo']
    assert len(created) == 2


def test_splitter_leaves_already_split_commits_after_upstream(tmp_path, monkeypatch):
    repo = _init_repo(tmp_path)
    monkeypatch.setattr(dt, 'REPO', repo)
    _write(repo, 'yt_dlp/extractor/foo.py', 'foo = 1\n')
    _git(repo, 'add', '-A')
    _git(repo, 'commit', '-m', 'init')
    old_head = _head(repo)

    _write(repo, '.github/workflows/core.yml', 'name: core\n')
    _git(repo, 'add', '-A')
    _git(repo, 'commit', '-m', '[upstream] Merge yt-dlp master (abc123)')
    upstream = _head(repo)

    _write(repo, 'yt_dlp/extractor/foo.py', 'foo = 2\n')
    _git(repo, 'add', '--', 'yt_dlp/extractor/foo.py')
    _git(repo, 'commit', '-m', '[daily-test] Fix foo')
    grok = _head(repo)

    created = dt.finalize_per_fix_commits(old_head)
    assert created == [f'{grok} [daily-test] Fix foo']
    assert _head(repo) == grok
    assert subprocess.run(
        ['git', 'merge-base', '--is-ancestor', upstream, 'HEAD'],
        cwd=str(repo)).returncode == 0
