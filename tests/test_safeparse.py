import unittest
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from signalops.safeparse import UnsafePayloadError, check_zip, parse_xml


def _zip(members: dict[str, bytes]) -> ZipFile:
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
        for name, content in members.items():
            archive.writestr(name, content)
    return ZipFile(BytesIO(buffer.getvalue()))


class SafeXmlTests(unittest.TestCase):
    def test_parses_plain_timetable_xml(self) -> None:
        root = parse_xml(b'<timetable station="Essen Hbf"><s id="1"/></timetable>')
        self.assertEqual(root.attrib["station"], "Essen Hbf")

    def test_rejects_external_entity(self) -> None:
        payload = (
            b'<?xml version="1.0"?><!DOCTYPE t [<!ENTITY x SYSTEM "file:///etc/passwd">]><t>&x;</t>'
        )
        with self.assertRaises(UnsafePayloadError):
            parse_xml(payload)

    def test_rejects_entity_expansion_case_insensitively(self) -> None:
        with self.assertRaises(UnsafePayloadError):
            parse_xml('<!doctype lol [<!entity a "aaaa">]><lol>&a;</lol>')


class SafeZipTests(unittest.TestCase):
    def test_accepts_normal_dwd_archive(self) -> None:
        check_zip(_zip({"produkt_tu_stunde.txt": b"STATIONS_ID;MESS_DATUM\n01303;2026091410\n"}))

    def test_rejects_high_compression_ratio(self) -> None:
        with self.assertRaisesRegex(UnsafePayloadError, "expands"):
            check_zip(_zip({"bomb.txt": b"0" * 5_000_000}))

    def test_rejects_total_size_over_limit(self) -> None:
        archive = _zip({"a.txt": bytes(range(256)) * 400})
        with self.assertRaisesRegex(UnsafePayloadError, "limit"):
            check_zip(archive, max_uncompressed=1000)

    def test_rejects_path_traversal(self) -> None:
        with self.assertRaisesRegex(UnsafePayloadError, "unsafe path"):
            check_zip(_zip({"../evil.txt": b"x"}))

    def test_rejects_too_many_members(self) -> None:
        with self.assertRaisesRegex(UnsafePayloadError, "members"):
            check_zip(_zip({f"{i}.txt": b"x" for i in range(5)}), max_members=4)
