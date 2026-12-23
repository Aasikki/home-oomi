"""Recorder-statistics import for OmaOomi (energy and cost)."""
from __future__ import annotations

from datetime import date, datetime, timedelta
import logging
from typing import Any

from homeassistant.components.recorder.models import (
    StatisticData,
    StatisticMeanType,
    StatisticMetaData,
)
from homeassistant.components.recorder.statistics import (
    STATISTIC_UNIT_TO_UNIT_CONVERTER,
    async_add_external_statistics,
)
from homeassistant.const import UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .api import CannotConnect, OmaOomiApiClient
from .const import CURRENCY, DOMAIN

_LOGGER = logging.getLogger(__name__)

MAX_RANGE_DAYS = 365


def load_state(saved: dict[str, Any]) -> dict[str, Any]:
    """Load persisted running totals; missing cost data triggers a rebuild.

    State saved before cost tracking lacks ``cost_sum``; totals (and both
    statistics) are then rebuilt from the metering history so the cost
    sum covers all imported years. Re-imported energy rows upsert over
    the existing statistics, so no energy total is double-counted.
    """
    if saved and "cost_sum" not in saved:
        saved = {}
    return {
        "sum": float(saved.get("sum", 0.0)),
        "cost_sum": float(saved.get("cost_sum", 0.0)),
        "last_ts": dt_util.parse_datetime(saved["last_ts"]) if saved.get("last_ts") else None,
        "daily": saved.get("daily"),
    }


def statistic_metadata(mp: str) -> tuple[StatisticMetaData, StatisticMetaData]:
    """Return the energy and cost statistic metadata for a metering point."""
    energy: StatisticMetaData = {
        "has_sum": True,
        "mean_type": StatisticMeanType.NONE,
        "name": f"OmaOomi electricity consumption ({mp})",
        "source": DOMAIN,
        "statistic_id": f"{DOMAIN}:energy_{mp}",
        "unit_class": STATISTIC_UNIT_TO_UNIT_CONVERTER[UnitOfEnergy.KILO_WATT_HOUR].UNIT_CLASS,
        "unit_of_measurement": UnitOfEnergy.KILO_WATT_HOUR,
    }
    cost: StatisticMetaData = {
        "has_sum": True,
        "mean_type": StatisticMeanType.NONE,
        "name": f"OmaOomi electricity cost ({mp})",
        "source": DOMAIN,
        "statistic_id": f"{DOMAIN}:cost_{mp}",
        "unit_class": None,
        "unit_of_measurement": CURRENCY,
    }
    return energy, cost


async def async_import_hourly(
    hass: HomeAssistant,
    client: OmaOomiApiClient,
    store: Store,
    energy_meta: StatisticMetaData,
    cost_meta: StatisticMetaData,
    state: dict[str, Any],
    now: datetime,
) -> None:
    """Import completed hours newer than the last imported one into statistics."""
    cutoff = now.replace(minute=0, second=0, microsecond=0)
    today = now.date()
    last_ts: datetime | None = state["last_ts"]

    raw: list[list[dict[str, Any]]] = []
    if last_ts is None:
        # First run: walk back year by year until the API has no data for a year.
        year = today.year
        while True:
            part = await client.async_get_hourly(
                date(year, 1, 1), min(date(year, 12, 31), today)
            )
            if part is None:
                break
            raw.append(part)
            year -= 1
    else:
        chunk_start = (last_ts - timedelta(days=1)).date()
        while chunk_start <= today:
            chunk_end = min(chunk_start + timedelta(days=MAX_RANGE_DAYS - 1), today)
            part = await client.async_get_hourly(chunk_start, chunk_end)
            if part is None:
                raise CannotConnect("Usage API returned an error")
            raw.append(part)
            chunk_start = chunk_end + timedelta(days=1)

    entries: list[tuple[datetime, dict[str, Any]]] = []
    misaligned_timestamps: list[datetime] = []
    for part in raw:
        for entry in part:
            ts = dt_util.parse_datetime(entry.get("ts", ""))
            if ts is not None:
                if ts.minute or ts.second or ts.microsecond:
                    misaligned_timestamps.append(ts)
                    ts = ts.replace(minute=0, second=0, microsecond=0)
                entries.append((ts, entry))
    if misaligned_timestamps:
        _LOGGER.warning(
            "Hourly usage API returned %d non-hourly timestamps; rounded down to "
            "the hour (first: %s)",
            len(misaligned_timestamps),
            misaligned_timestamps[0].isoformat(),
        )
    entries.sort(key=lambda item: item[0])

    running_sum: float = state["sum"]
    running_cost: float = state["cost_sum"]
    daily: dict[str, Any] | None = state["daily"]
    energy_stats: list[StatisticData] = []
    cost_stats: list[StatisticData] = []
    for ts, entry in entries:
        if ts >= cutoff or (last_ts is not None and ts <= last_ts):
            continue
        last_ts = ts
        if entry.get("v") is None:
            continue
        value = float(entry["v"])
        cost = float(entry.get("c") or 0.0)
        running_sum += value
        running_cost += cost
        day = dt_util.as_local(ts).date().isoformat()
        if daily is not None and daily["date"] == day:
            daily["kwh"] += value
            daily["cost"] = daily.get("cost", 0.0) + cost
        else:
            daily = {"date": day, "kwh": value, "cost": cost}
        energy_stats.append(StatisticData(start=ts, state=running_sum, sum=running_sum))
        cost_stats.append(StatisticData(start=ts, state=running_cost, sum=running_cost))

    if not energy_stats:
        return

    async_add_external_statistics(hass, energy_meta, energy_stats)
    async_add_external_statistics(hass, cost_meta, cost_stats)
    state["sum"] = running_sum
    state["cost_sum"] = running_cost
    state["last_ts"] = last_ts
    state["daily"] = daily
    await store.async_save(
        {
            "sum": running_sum,
            "cost_sum": running_cost,
            "last_ts": last_ts.isoformat(),
            "daily": daily,
        }
    )
