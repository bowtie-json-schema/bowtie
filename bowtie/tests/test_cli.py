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


def _make_summary_report(*, with_registry: bool):
    from bowtie import HOMEPAGE, REPO
    from bowtie._commands import CaseResult, SeqCase, SeqResult, TestResult
    from bowtie._core import Dialect, ImplementationInfo, TestCase
    from bowtie._report import Report, RunMetadata

    dialect = Dialect.by_alias()["2020"]
    impl = ImplementationInfo(
        name="foo",
        language="python",
        homepage=HOMEPAGE,
        issues=REPO / "issues",
        source=REPO,
        dialects=frozenset([dialect]),
    )
    registry = (
        {"https://example.com/extra.json": {"type": "string"}}
        if with_registry
        else {}
    )
    case = TestCase.from_dict(
        dialect=dialect,
        description="registry test case",
        schema={"$ref": "https://example.com/extra.json"}
        if with_registry
        else {"type": "string"},
        tests=[
            {"description": "a string", "instance": "hello", "valid": True},
        ],
        registry=registry,
    )
    metadata = RunMetadata(dialect=dialect, implementations={"foo": impl})
    return Report.from_input(
        [
            metadata.serializable(),
            SeqCase(seq=1, case=case).serializable(),
            SeqResult(
                seq=1,
                implementation="foo",
                expected=[t.expected() for t in case.tests],
                result=CaseResult(results=[TestResult.VALID]),
            ).serializable(),
            {"did_fail_fast": False},
        ],
    )


def test_results_summary_includes_registry_when_present():
    from io import StringIO

    from rich.console import Console

    from bowtie._cli import _results_table, _results_table_in_markdown

    report = _make_summary_report(with_registry=True)
    md = _results_table_in_markdown(report, report.cases_with_results())
    assert "### Registry:" in md
    assert "https://example.com/extra.json" in md
    assert '"type": "string"' in md

    buf = StringIO()
    Console(file=buf, width=120, color_system=None).print(
        _results_table(report, report.cases_with_results()),
    )
    pretty = buf.getvalue()
    assert "Registry:" in pretty
    assert "https://example.com/extra.json" in pretty


def test_results_summary_omits_registry_when_empty():
    from io import StringIO

    from rich.console import Console

    from bowtie._cli import _results_table, _results_table_in_markdown

    report = _make_summary_report(with_registry=False)
    md = _results_table_in_markdown(report, report.cases_with_results())
    assert "Registry:" not in md

    buf = StringIO()
    Console(file=buf, width=120, color_system=None).print(
        _results_table(report, report.cases_with_results()),
    )
    assert "Registry:" not in buf.getvalue()
