import os
import subprocess
import sys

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


def test_smoke_quiet_pretty_suppresses_output(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, MagicMock
    import asyncio
    import inspect

    import click

    from bowtie import _cli

    mock_impl = MagicMock()
    mock_impl.report_id = "test-impl"
    mock_impl.info.name = "test-impl"
    mock_impl.info.language = "python"
    mock_impl.smoke = AsyncMock(return_value=SimpleNamespace(success=True))

    class _FakeStart:
        async def __aiter__(self):
            yield None, mock_impl

    mock_stdout = MagicMock()
    monkeypatch.setattr(_cli, "STDOUT", mock_stdout)

    smoke_fn = inspect.unwrap(_cli.smoke.callback)

    exit_code = asyncio.run(
        smoke_fn(
            start=_FakeStart,
            format="pretty",
            echo=lambda *_, **__: None,
            failures_only=False,
        ),
    )
    assert exit_code == 0
    mock_stdout.print.assert_not_called()

    exit_code = asyncio.run(
        smoke_fn(
            start=_FakeStart,
            format="pretty",
            echo=click.echo,
            failures_only=False,
        ),
    )
    assert exit_code == 0
    mock_stdout.print.assert_called_once()

    class _FakeMultiStart:
        async def __aiter__(self):
            yield None, mock_impl
            yield None, mock_impl

    mock_stdout.reset_mock()
    exit_code = asyncio.run(
        smoke_fn(
            start=_FakeMultiStart,
            format="pretty",
            echo=lambda *_, **__: None,
            failures_only=False,
        ),
    )
    assert exit_code == 0
    mock_stdout.print.assert_not_called()

    exit_code = asyncio.run(
        smoke_fn(
            start=_FakeMultiStart,
            format="pretty",
            echo=click.echo,
            failures_only=False,
        ),
    )
    assert exit_code == 0
    expected_prints = 2
    assert mock_stdout.print.call_count == expected_prints
