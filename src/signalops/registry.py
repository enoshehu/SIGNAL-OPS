"""The one place where concrete source adapters are chosen.

Callers describe *what* they need as an :class:`AdapterRequest`: from a configured sync target,
or from the provenance stored next to a raw artifact when it is replayed. A factory registered
per source turns that request into an adapter. Adding a source means registering one factory
and one normalizer (``signalops.universal.register_normalizer``); the synchronizer, replay,
evidence rebuild and CLI do not change.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

from signalops.adapters import DeutscheBahnTimetablesAdapter, DWDOpenDataAdapter, DWDPOIAdapter
from signalops.config import Settings
from signalops.domain import RawArtifact
from signalops.ports import SourceAdapter

if TYPE_CHECKING:
    from signalops.sync import SyncTarget


@dataclass(frozen=True, slots=True)
class AdapterRequest:
    source: str
    scope_key: str
    stream: str = "default"
    options: Mapping[str, str] = field(default_factory=dict)
    requested_at: datetime | None = None


AdapterFactory = Callable[[Settings, AdapterRequest], SourceAdapter]
_FACTORIES: dict[str, AdapterFactory] = {}


def register_adapter(source: str, factory: AdapterFactory) -> None:
    if not source:
        raise ValueError("Source name is required")
    _FACTORIES[source] = factory


def build_adapter(settings: Settings, request: AdapterRequest) -> SourceAdapter:
    try:
        factory = _FACTORIES[request.source]
    except KeyError as exc:
        raise ValueError(f"No adapter registered for source: {request.source}") from exc
    return factory(settings, request)


def request_for_target(settings: Settings, target: SyncTarget, now: datetime) -> AdapterRequest:
    """Describe the adapter needed to collect one configured dataset for one city."""
    source = target.dataset.source
    options = {key: str(value) for key, value in source.items() if isinstance(value, str)}
    if target.dataset.adapter == "dwd" and options.get("delivery") == "poi":
        entity = next(
            item for item in target.dataset.entities if item.get("city") == target.city_key
        )
        options["poi_id"] = str(entity.get("poi_id", settings.city(target.city_key).dwd_poi_id))
    return AdapterRequest(
        source=target.dataset.adapter,
        scope_key=target.scope_key,
        stream=target.dataset.stream,
        options=options,
        requested_at=now,
    )


def request_for_artifact(artifact: RawArtifact) -> AdapterRequest:
    """Describe the adapter that can re-parse a preserved artifact from its own provenance."""
    provenance = artifact.provenance
    scope = (
        provenance.get("station_id")
        or provenance.get("station_eva")
        or provenance.get("scope_key", "")
    )
    return AdapterRequest(
        source=artifact.source,
        scope_key=str(scope),
        stream=str(provenance.get("feed") or provenance.get("stream_key") or "default"),
        options={key: str(value) for key, value in provenance.items()},
    )


def _dwd(settings: Settings, request: AdapterRequest) -> SourceAdapter:
    if request.options.get("delivery") == "poi":
        poi_id = request.options.get("poi_id", settings.dwd.poi_id)
        return DWDPOIAdapter(replace(settings.dwd, station_id=request.scope_key, poi_id=poi_id))
    return DWDOpenDataAdapter(
        replace(
            settings.dwd,
            station_id=request.scope_key,
            archive_path=request.options.get("archive_path", settings.dwd.archive_path),
        ),
        product=request.options.get("product", "air_temperature"),
    )


def _db(settings: Settings, request: AdapterRequest) -> SourceAdapter:
    if request.stream not in {"default", "plan", "changes"}:
        raise ValueError(f"Unknown Deutsche Bahn stream: {request.stream!r}")
    feed = "plan" if request.stream == "default" else request.stream
    requested_at = request.requested_at
    return DeutscheBahnTimetablesAdapter(
        replace(settings.db, eva_number=request.scope_key),
        requested_at=requested_at.astimezone(ZoneInfo("Europe/Berlin")) if requested_at else None,
        feed=feed,
    )


register_adapter("dwd", _dwd)
register_adapter("db", _db)
