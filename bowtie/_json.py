"""
JSON helpers that preserve exact decimal literals using `decimal.Decimal`.
"""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING, cast
import json

if TYPE_CHECKING:
    from typing import Any

JSONDecodeError = json.JSONDecodeError


def _parse_float(token: str) -> float | Decimal:
    """
    Keep a float when binary64 preserves the decimal digits, else `Decimal`.
    """
    as_float = float(token)
    as_decimal = Decimal(token)
    if as_decimal.is_finite() and (
        (as_float == 0 and as_decimal != 0)
        or as_decimal != Decimal(str(as_float))
    ):
        return as_decimal
    return as_float


def loads(s: str | bytes | bytearray) -> Any:
    """
    Parse JSON while preserving high-precision decimals as `Decimal`.
    """
    return json.loads(s, parse_float=_parse_float)


def load(fp: Any) -> Any:
    """
    Parse JSON from a file object while preserving high-precision decimals.
    """
    return json.load(fp, parse_float=_parse_float)


def _encode_dict(
    value: dict[Any, Any],
    *,
    indent: int | None,
    sort_keys: bool,
    depth: int,
) -> str:
    items = (
        sorted(value.items(), key=lambda item: item[0])
        if sort_keys
        else value.items()
    )
    if not items:
        return "{}"
    next_depth = depth + 1
    if indent is None:
        inner = ", ".join(
            f"{json.dumps(k)}: "
            f"{_encode(v, indent=None, sort_keys=sort_keys, depth=0)}"
            for k, v in items
        )
        return f"{{{inner}}}"
    pad = " " * (indent * next_depth)
    end_pad = " " * (indent * depth)
    inner = ",\n".join(
        f"{pad}{json.dumps(k)}: "
        f"{_encode(v, indent=indent, sort_keys=sort_keys, depth=next_depth)}"
        for k, v in items
    )
    return f"{{\n{inner}\n{end_pad}}}"


def _encode_seq(
    value: list[Any] | tuple[Any, ...],
    *,
    indent: int | None,
    sort_keys: bool,
    depth: int,
) -> str:
    if not value:
        return "[]"
    next_depth = depth + 1
    if indent is None:
        inner = ", ".join(
            _encode(v, indent=None, sort_keys=sort_keys, depth=0)
            for v in value
        )
        return f"[{inner}]"
    pad = " " * (indent * next_depth)
    end_pad = " " * (indent * depth)
    inner = ",\n".join(
        f"{pad}"
        f"{_encode(v, indent=indent, sort_keys=sort_keys, depth=next_depth)}"
        for v in value
    )
    return f"[\n{inner}\n{end_pad}]"


def _encode(
    value: Any,
    *,
    indent: int | None,
    sort_keys: bool,
    depth: int,
) -> str:
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError(
                f"Out of range Decimal values are not JSON compliant: {value}",
            )
        return str(value)
    if isinstance(value, dict):
        return _encode_dict(
            cast("dict[Any, Any]", value),
            indent=indent,
            sort_keys=sort_keys,
            depth=depth,
        )
    if isinstance(value, (list, tuple)):
        return _encode_seq(
            cast("list[Any] | tuple[Any, ...]", value),
            indent=indent,
            sort_keys=sort_keys,
            depth=depth,
        )
    return json.dumps(value)


def dumps(
    obj: Any,
    *,
    indent: int | None = None,
    sort_keys: bool = False,
) -> str:
    """
    Serialize to JSON while emitting finite `Decimal` values as bare numbers.
    """
    return _encode(obj, indent=indent, sort_keys=sort_keys, depth=0)
