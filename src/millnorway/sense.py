"""Mill Sense, the indoor air quality sensor."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Sense:
    """A Mill Sense and its latest readings. A reading Mill did not send is None."""

    device_id: str | None
    name: str | None
    model: str | None
    house: str | None
    room: str | None
    connected: bool | None
    measured_at: dt.datetime | None
    temperature: float | None  # °C
    humidity: float | None  # %
    eco2: float | None  # ppm, estimated from TVOC
    tvoc: float | None  # ppb (unit not confirmed by Mill)
    battery: float | None  # %
    raw: dict[str, Any] = field(repr=False, compare=False)

    @classmethod
    def from_api(
        cls, device: dict[str, Any], house: str | None = None, room: str | None = None
    ) -> Sense:
        metrics = device.get("lastMetrics") or {}
        time_ms = metrics.get("time")
        return cls(
            device_id=device.get("deviceId"),
            name=device.get("customName"),
            model=((device.get("deviceType") or {}).get("childType") or {}).get("name"),
            house=house,
            room=room,
            connected=device.get("isConnected"),
            measured_at=(
                dt.datetime.fromtimestamp(time_ms / 1000, dt.timezone.utc) if time_ms else None
            ),
            temperature=metrics.get("temperature"),
            humidity=metrics.get("humidity"),
            eco2=metrics.get("eco2"),
            tvoc=metrics.get("tvoc"),
            battery=metrics.get("batteryPercentage"),
            raw=device,
        )

    def to_dict(self) -> dict[str, Any]:
        """Return JSON-serializable values, without `raw`."""
        values = {k: v for k, v in vars(self).items() if k != "raw"}
        values["measured_at"] = self.measured_at.isoformat() if self.measured_at else None
        return values
