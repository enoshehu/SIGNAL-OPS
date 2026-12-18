"""Defensive parsing for untrusted source payloads (threat model: SECURITY.md).

SIGNAL//OPS parses XML from the Deutsche Bahn API and ZIP archives from DWD. Both arrive over
the network and are stored for replay, so a malicious or corrupted payload would be parsed again
on every rebuild.

* XML: CPython's expat does not fetch external entities, and expat >= 2.4.1 limits entity
  amplification ("billion laughs"). Neither feed needs a DTD, so any ``<!DOCTYPE`` or
  ``<!ENTITY`` is rejected outright instead of relying on parser defaults.
* ZIP: the declared uncompressed size and the compression ratio are checked before any member
  is read, which stops decompression bombs without inflating them first.
"""

from __future__ import annotations

import re
from xml.etree import ElementTree
from zipfile import ZipFile

_DTD = re.compile(rb"<!\s*(?:DOCTYPE|ENTITY)", re.IGNORECASE)

MAX_ZIP_UNCOMPRESSED_BYTES = 200 * 1024 * 1024
MAX_ZIP_RATIO = 250
MAX_ZIP_MEMBERS = 64


class UnsafePayloadError(ValueError):
    """The payload is structurally dangerous and was not parsed."""


def parse_xml(data: bytes | str) -> ElementTree.Element:
    raw = data.encode("utf-8") if isinstance(data, str) else data
    if _DTD.search(raw):
        raise UnsafePayloadError("XML document declares a DTD or entity; refusing to parse")
    return ElementTree.fromstring(raw)


def check_zip(
    archive: ZipFile,
    *,
    max_uncompressed: int = MAX_ZIP_UNCOMPRESSED_BYTES,
    max_ratio: float = MAX_ZIP_RATIO,
    max_members: int = MAX_ZIP_MEMBERS,
) -> None:
    members = archive.infolist()
    if len(members) > max_members:
        raise UnsafePayloadError(f"ZIP has {len(members)} members (limit {max_members})")
    total = 0
    for member in members:
        if member.filename.startswith("/") or ".." in member.filename.split("/"):
            raise UnsafePayloadError(f"ZIP member has an unsafe path: {member.filename!r}")
        total += member.file_size
        if member.compress_size and member.file_size / member.compress_size > max_ratio:
            raise UnsafePayloadError(
                f"ZIP member {member.filename!r} expands {member.file_size // member.compress_size}x"
            )
    if total > max_uncompressed:
        raise UnsafePayloadError(f"ZIP expands to {total} bytes (limit {max_uncompressed})")
