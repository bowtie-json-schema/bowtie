import json
import os
import subprocess
import sys

from click.testing import CliRunner

from bowtie import _cli, _github
from bowtie._core import Implementation

# PYTHONUTF8 ensures the subprocess uses UTF-8 I/O regardless of locale.
# Without it, Windows may use a locale-specific encoding (e.g. cp1252) and
# Click/Rich Unicode output will fail with UnicodeDecodeError.
_UTF8_ENV = dict(os.environ, PYTHONUTF8="1")


def test_help_is_not_truncated():
    """
    Click will truncate short help messages if they are too long.

    That should never happen.
    """

    result = subprocess.run(
        [sys.executable, "-m", "bowtie", "--help"],
        capture_output=True,
        check=True,
        env=_UTF8_ENV,
    )
    stdout = result.stdout.decode("utf-8").strip()
    truncated = [
        line  # [1:]: ignore the Usage: line
        for line in stdout.splitlines()[1:]
        if "..." in line
    ]
    assert not truncated, stdout


def test_commands_are_sorted_into_bins():
    """
    We want rich-click to be used to help users figure out which commands are
    relevant to them.

    Ideally it (or we) should have an API to *ensure* every subcommand we
    create goes in a bin, but until then let's assert against the "catch-all"
    bin appearing.
    """

    result = subprocess.run(
        [sys.executable, "-m", "bowtie", "--help"],
        capture_output=True,
        check=True,
        env=_UTF8_ENV,
    )
    stdout = result.stdout.decode("utf-8").strip()
    assert not any("─ Commands ─" in i for i in stdout.splitlines()), stdout


def test_versions_defaults_to_all_known(monkeypatch):
    monkeypatch.setenv("CI", "1")
    monkeypatch.setattr(
        Implementation,
        "known",
        classmethod(lambda cls: frozenset({"alpha", "beta"})),
    )
    monkeypatch.setattr(
        _github,
        "fetch_versions_of",
        lambda name: {"alpha": ["2.0.0", "1.0.0"], "beta": []}[name],
    )

    result = CliRunner().invoke(_cli.main, ["versions", "--format", "json"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == {
        "alpha": ["2.0.0", "1.0.0"],
        "beta": [],
    }


def test_versions_rate_limit_error(monkeypatch):
    def fail(name):
        raise _github.RateLimitExceeded("API rate limit exceeded")

    monkeypatch.setattr(_github, "fetch_versions_of", fail)

    result = CliRunner().invoke(
        _cli.main,
        ["versions", "-i", "js-ajv", "--format", "json"],
    )
    assert result.exit_code == _cli.EX.TEMPFAIL
    assert "rate limit" in result.output.lower()


def test_versions_github_unavailable_error(monkeypatch):
    def fail(name):
        raise _github.GitHubUnavailable("connection failed")

    monkeypatch.setattr(_github, "fetch_versions_of", fail)

    result = CliRunner().invoke(
        _cli.main,
        ["versions", "-i", "js-ajv", "--format", "json"],
    )
    assert result.exit_code == _cli.EX.UNAVAILABLE
    assert "could not fetch" in result.output.lower()
