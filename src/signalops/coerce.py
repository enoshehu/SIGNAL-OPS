"""Checked conversions for values read from SQLite rows, JSON and TOML.

Rows from ``sqlite3`` and parsed config arrive as ``object``. Calling ``int()`` on them hides two
failure modes from the type checker: a value of the wrong type (raised late, far from the cause)
and a silent truncation of floats. These helpers narrow the type once and reject anything that is
not a plain number or numeric string.
"""

from __future__ import annotations


def as_int(value: object) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not value.is_integer():
            raise ValueError(f"expected an integral number, got {value!r}")
        return int(value)
    if isinstance(value, str):
        return int(value)
    raise TypeError(f"expected an integer-like value, got {type(value).__name__}")


def as_float(value: object) -> float:
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, int | float):
        return float(value)
    if isinstance(value, str):
        return float(value)
    raise TypeError(f"expected a number, got {type(value).__name__}")
