from decimal import Decimal
import json

import pytest

from bowtie import HOMEPAGE, REPO, _json
from bowtie._commands import (
    CaseResult,
    SeqCase,
    SeqResult,
    TestResult,
)
from bowtie._core import Dialect, ImplementationInfo, TestCase
from bowtie._report import Report, RunMetadata
from bowtie._suite import validation_cases_from

DIALECT_2020 = Dialect.by_alias()["2020"]

# Make pytest ignore these classes matching Test*
TestCase.__test__ = False
TestResult.__test__ = False


def test_preserves_high_precision_decimals_round_trip():
    raw = (
        '{"a": 0.123456789123456789, '
        '"b": 0.123456789123456790, '
        '"c": 972783798187987123879878123.188781369, '
        '"d": 1.00, '
        '"s": "0.123456789123456789", '
        '"nested": [1, true, false, null, {"x": 0.0000000000000000001}]}'
    )
    parsed = _json.loads(raw)
    assert isinstance(parsed["a"], Decimal)
    assert parsed["a"] != parsed["b"]
    assert parsed["c"] == Decimal("972783798187987123879878123.188781369")
    assert parsed["d"] == 1.0
    assert parsed["s"] == "0.123456789123456789"

    dumped = _json.dumps(parsed)
    assert "0.123456789123456789" in dumped
    assert "0.123456789123456790" in dumped
    assert "972783798187987123879878123.188781369" in dumped
    assert _json.loads(dumped) == parsed
    assert json.dumps(parsed["s"]) == '"0.123456789123456789"'


def test_dumps_indent_and_sort_keys():
    data = _json.loads('{"b": [1.5, 2], "a": 0.123456789123456789}')
    assert _json.dumps(data, indent=2, sort_keys=True) == (
        '{\n  "a": 0.123456789123456789,\n  "b": [\n    1.5,\n    2\n  ]\n}'
    )


def test_dumps_rejects_non_finite_decimal():
    with pytest.raises(ValueError, match="not JSON compliant"):
        _json.dumps(Decimal("NaN"))
    with pytest.raises(ValueError, match="not JSON compliant"):
        _json.dumps(Decimal("Infinity"))


def test_parse_float_zero_vs_underflow():
    parsed = _json.loads('{"pos": 0.0, "neg": -0.0, "underflow": 1e-400}')
    assert type(parsed["pos"]) is float
    assert type(parsed["neg"]) is float
    assert isinstance(parsed["underflow"], Decimal)
    assert parsed["underflow"] == Decimal("1e-400")


def test_validation_cases_preserve_bignum_decimals(tmp_path):
    suite_file = tmp_path / "bignum.json"
    suite_file.write_text(
        "{\n"
        '  "tests": [\n'
        "    {\n"
        '      "description": "uniqueItems high precision",\n'
        '      "schema": {"uniqueItems": true},\n'
        '      "tests": [\n'
        "        {\n"
        '          "description": "distinct decimals are valid",\n'
        '          "data": [0.123456789123456789, 0.123456789123456790],\n'
        '          "valid": true\n'
        "        },\n"
        "        {\n"
        '          "description": "const high precision",\n'
        '          "data": 972783798187987123879878123.188781369,\n'
        '          "valid": false\n'
        "        }\n"
        "      ]\n"
        "    }\n"
        "  ]\n"
        "}\n",
    )

    (case,) = validation_cases_from([suite_file], dialect=DIALECT_2020)
    first, second = case.tests
    assert first.instance == [
        Decimal("0.123456789123456789"),
        Decimal("0.123456789123456790"),
    ]
    assert first.instance[0] != first.instance[1]
    assert second.instance == Decimal("972783798187987123879878123.188781369")

    # Serializing the case (as sent to harnesses & reports) keeps exact digits.
    serialized = _json.dumps(case.without_expected_results())
    assert "0.123456789123456789" in serialized
    assert "0.123456789123456790" in serialized
    assert "972783798187987123879878123.188781369" in serialized

    # Report serialization round-trips exact decimals as well.
    impl = ImplementationInfo(
        name="foo",
        language="python",
        homepage=HOMEPAGE,
        issues=REPO / "issues",
        source=REPO,
        dialects=frozenset([DIALECT_2020]),
    )
    meta = RunMetadata(dialect=DIALECT_2020, implementations={"foo": impl})
    report = Report.from_input(
        [
            meta.serializable(),
            SeqCase(seq=1, case=case).serializable(),
            SeqResult(
                seq=1,
                implementation="foo",
                expected=[t.expected() for t in case.tests],
                result=CaseResult(
                    results=[TestResult.VALID, TestResult.INVALID],
                ),
            ).serializable(),
            {"did_fail_fast": False},
        ],
    )
    lines = list(report.serialized())
    assert any("0.123456789123456789" in line for line in lines)
    assert any("0.123456789123456790" in line for line in lines)
    assert any(
        "972783798187987123879878123.188781369" in line for line in lines
    )
    reloaded = Report.from_serialized(lines)
    assert reloaded == report
    assert isinstance(
        TestCase.from_dict(
            dialect=DIALECT_2020,
            **_json.loads(_json.dumps(case.serializable())),
        )
        .tests[1]
        .instance,
        Decimal,
    )
