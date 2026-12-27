"""backfill_history: forced current month and failed-chunk reporting (live job)."""

from __future__ import annotations

from datetime import UTC, datetime

import pandas as pd
import pytest

from scripts import backfill_history


def test_force_from_refetches_current_month_and_reports_failures(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(backfill_history, "_already_covered", lambda *a: True)
    monkeypatch.setattr("scripts.backfill_history.time.sleep", lambda _s: None)
    fetched: list[datetime] = []

    def fetch(start: datetime, end: datetime) -> pd.DataFrame:
        fetched.append(start)
        raise RuntimeError("599 Server Error")

    failed = backfill_history._backfill(
        "day_ahead",
        "day_ahead_price",
        60,
        fetch,
        datetime(2026, 11, 1, tzinfo=UTC),
        datetime(2026, 12, 25, tzinfo=UTC),
        force=False,
        force_from=datetime(2026, 12, 1, tzinfo=UTC),
    )
    assert fetched == [datetime(2026, 12, 1, tzinfo=UTC)]  # November came from the cache
    assert failed == ["day_ahead 2026-12-01..2026-12-25"]
