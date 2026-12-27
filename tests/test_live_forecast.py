"""Live-forecast fallback when ENTSO-E day-ahead fetches fail (5xx)."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from src.data import cache
from src.jobs import live_forecast


def _da(start: str, periods: int) -> pd.Series[float]:
    idx = pd.date_range(start, periods=periods, freq="15min", tz="UTC")
    return pd.Series(range(periods), index=idx, dtype=float, name="day_ahead_price")


def test_cached_targets_keep_exact_day_ahead() -> None:
    da = _da("2026-12-22", 2 * 96)
    targets = pd.date_range("2026-12-23 10:00", periods=4, freq="15min", tz="UTC")
    filled, sources = live_forecast._persist_missing_day_ahead(da, targets)
    assert sources == {}
    assert filled.tolist() == da.reindex(targets).tolist()


def test_missing_targets_use_latest_cached_day_and_are_flagged() -> None:
    da = _da("2026-12-21", 2 * 96)  # cache ends 2026-12-22 23:45; the 23rd failed
    targets = pd.date_range("2026-12-23 10:00", periods=2, freq="15min", tz="UTC")
    filled, sources = live_forecast._persist_missing_day_ahead(da, targets)
    for ts in targets:
        src = ts - pd.Timedelta(days=1)
        assert filled[ts] == da[src]
        assert sources[ts] == src.isoformat()


def test_no_fallback_beyond_max_days() -> None:
    da = _da("2026-12-01", 96)
    targets = pd.date_range("2026-12-23 10:00", periods=1, freq="15min", tz="UTC")
    filled, sources = live_forecast._persist_missing_day_ahead(da, targets)
    assert sources == {}
    assert filled.isna().all()


def test_failed_fetches_read_from_status_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    status = tmp_path / "fetch_status.json"
    monkeypatch.setattr(cache, "FETCH_STATUS_FILE", status)
    assert live_forecast._failed_fetches() == []
    status.write_text(json.dumps({"failed_chunks": ["day_ahead 2026-12-01..2026-12-25"]}))
    assert live_forecast._failed_fetches() == ["day_ahead 2026-12-01..2026-12-25"]
