from __future__ import annotations

from datetime import UTC, datetime

from scraper.config import SearchSpec
from scraper.summary import build_summary, reason_key


def test_reason_keys() -> None:
    assert reason_key("short-term: 'verano'") == "short_term"
    assert reason_key("short-term: portal flag") == "short_term"
    assert reason_key("price 1100 > 1000") == "price"
    assert reason_key("must-have (elevator_or_ac)") == "must_have"
    assert reason_key("room share: 'solo chicas'") == "room_share"
    assert reason_key("bedrooms 1 < 2") == "bedrooms"
    assert reason_key("type house") == "type"
    assert reason_key("something new") == "other"


def test_build_summary(spec: SearchSpec) -> None:
    now = datetime(2026, 11, 26, 7, tzinfo=UTC)
    reasons = [
        None,
        None,
        "price 1100 > 1000",
        "short-term: 'verano'",
        "short-term: portal flag",
        "too far: 35 km > 32",
        "??",
    ]
    s = build_summary(spec, reasons, now)
    assert s["criteria"]["max_price_eur"] == 1000
    assert s["criteria"]["min_bedrooms"] == 2
    assert s["criteria"]["areas"] == [
        "Almería ciudad",
        "Roquetas / Aguadulce",
        "Cabo de Gata / Níjar",
    ]
    assert s["criteria"]["must_have"] == "elevator_or_ac"
    assert s["criteria"]["max_km"] == 32
    assert s["counts"] == {
        "seen": 7,
        "matching": 2,
        "discarded": {"short_term": 2, "price": 1, "far": 1, "other": 1},
    }
    assert list(s["counts"]["discarded"]) == [
        "short_term",
        "price",
        "far",
        "other",
    ]  # display order
    assert s["updated_at"] == now.isoformat()


def test_build_summary_includes_commute_point(spec: SearchSpec) -> None:
    now = datetime(2026, 11, 26, 7, tzinfo=UTC)
    assert build_summary(spec, [], now)["criteria"]["commute"] is None
    s = build_summary(spec, [], now, (36.84, -2.46))
    assert s["criteria"]["commute"] == {"lat": 36.84, "lng": -2.46}
