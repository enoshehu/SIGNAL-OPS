"""Architecture fitness tests: keep the dependency rules true as the code changes.

Concrete source adapters may be imported only by the adapters package and the registry.
Everything else (synchronizer, pipeline, CLI, replay scripts) depends on the ports.
"""

import ast
import unittest
from pathlib import Path

CONCRETE = {"DWDOpenDataAdapter", "DWDPOIAdapter", "DeutscheBahnTimetablesAdapter"}
ROOT = Path(__file__).resolve().parents[1]
ALLOWED = {ROOT / "src/signalops/registry.py", ROOT / "scripts/failure_drill.py"}


def _imported_names(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.ImportFrom)
            and node.module
            and node.module.startswith("signalops.adapters")
        ):
            names.update(alias.name for alias in node.names)
    return names


class ArchitectureTests(unittest.TestCase):
    def test_only_registry_constructs_concrete_adapters(self) -> None:
        offenders = []
        sources = [*(ROOT / "src/signalops").rglob("*.py"), *(ROOT / "scripts").glob("*.py")]
        self.assertGreater(len(sources), 20, "architecture rule found no sources to check")
        for path in sources:
            if path in ALLOWED or ROOT / "src/signalops/adapters" in path.parents:
                continue
            leaked = _imported_names(path) & CONCRETE
            if leaked:
                offenders.append(f"{path}: {sorted(leaked)}")
        self.assertEqual(offenders, [], "import adapters through signalops.registry")

    def test_domain_has_no_infrastructure_dependencies(self) -> None:
        forbidden = ("sqlite3", "urllib", "signalops.adapters", "signalops.storage")
        for path in (ROOT / "src/signalops/domain").rglob("*.py"):
            source = path.read_text(encoding="utf-8")
            for module in forbidden:
                self.assertNotIn(f"import {module}", source, path)
                self.assertNotIn(f"from {module}", source, path)


class RegistryTests(unittest.TestCase):
    def test_artifact_provenance_selects_the_right_adapter(self) -> None:
        from datetime import UTC, datetime

        from signalops.config import load_settings
        from signalops.domain import RawArtifact
        from signalops.registry import build_adapter, request_for_artifact

        settings = load_settings(ROOT / "config/base.toml")
        cases = {
            ("dwd", "poi"): "DWDPOIAdapter",
            ("dwd", "cdc"): "DWDOpenDataAdapter",
            ("db", "changes"): "DeutscheBahnTimetablesAdapter",
        }
        for (source, mode), expected in cases.items():
            provenance = (
                {"station_id": "01303", "delivery": mode, "product": "wind"}
                if source == "dwd"
                else {"station_eva": "8000098", "feed": mode}
            )
            artifact = RawArtifact(
                source, "x", "x.bin", datetime(2026, 9, 14, tzinfo=UTC), b"", "", provenance
            )
            adapter = build_adapter(settings, request_for_artifact(artifact))
            self.assertEqual(type(adapter).__name__, expected)

    def test_unknown_source_is_rejected(self) -> None:
        from signalops.config import load_settings
        from signalops.registry import AdapterRequest, build_adapter

        with self.assertRaisesRegex(ValueError, "No adapter registered"):
            build_adapter(load_settings(ROOT / "config/base.toml"), AdapterRequest("nope", "1"))

    def test_registering_a_new_source_needs_no_core_change(self) -> None:
        from signalops.config import load_settings
        from signalops.registry import AdapterRequest, build_adapter, register_adapter

        sentinel = object()
        register_adapter("fixture", lambda settings, request: sentinel)
        from signalops import registry

        self.addCleanup(registry._FACTORIES.pop, "fixture", None)
        adapter = build_adapter(
            load_settings(ROOT / "config/base.toml"), AdapterRequest("fixture", "1")
        )
        self.assertIs(adapter, sentinel)

    def test_unknown_db_stream_is_rejected(self) -> None:
        from signalops.config import load_settings
        from signalops.registry import AdapterRequest, build_adapter

        with self.assertRaisesRegex(ValueError, "Unknown Deutsche Bahn stream"):
            build_adapter(
                load_settings(ROOT / "config/base.toml"), AdapterRequest("db", "8000098", "chnages")
            )
