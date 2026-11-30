"""Distance limit from work, and walking time in the Telegram message."""

from __future__ import annotations

from scraper.config import SearchSpec
from scraper.filters import rejection_reason
from scraper.geo import distance_km, walk_minutes
from scraper.notify import caption, commute_text, place
from scraper.pipeline import refilter
from scraper.store import JsonStore

from .conftest import make_listing

WORK = (36.84, -2.46)  # same as make_listing's default pin
EL_EJIDO = (36.776, -2.815)  # ~33 km west
ROQUETAS = (36.764, -2.615)  # ~16 km


def test_distance_and_walk_minutes() -> None:
    assert distance_km(WORK, WORK) == 0
    assert 32 < distance_km(WORK, EL_EJIDO) < 34
    # 1 km straight line -> 1.3 km of streets at 5 km/h -> ~16 min
    one_km_north = (WORK[0] + 1 / 111.2, WORK[1])
    assert walk_minutes(WORK, one_km_north) == 16


def test_spec_limit_is_32_km(spec: SearchSpec) -> None:
    assert spec.commute.max_km == 32


def test_listings_past_the_limit_are_rejected(spec: SearchSpec) -> None:
    far = make_listing(lat=EL_EJIDO[0], lng=EL_EJIDO[1])
    near = make_listing(lat=ROQUETAS[0], lng=ROQUETAS[1])
    no_pin = make_listing(lat=None, lng=None)
    assert rejection_reason(far, spec, WORK) == "too far: 32.4 km > 32"
    assert rejection_reason(near, spec, WORK) is None
    assert rejection_reason(no_pin, spec, WORK) is None  # benefit of the doubt


def test_without_a_work_point_yesterdays_verdict_stands(spec: SearchSpec) -> None:
    far = make_listing(lat=EL_EJIDO[0], lng=EL_EJIDO[1], rejected_reason="too far: 33 km > 32")
    assert rejection_reason(far, spec, None) == "too far: 33 km > 32"
    other = make_listing(lat=EL_EJIDO[0], lng=EL_EJIDO[1], rejected_reason="price 1100 > 1000")
    assert rejection_reason(other, spec, None) is None  # re-judged by the other rules
    fresh = make_listing(lat=EL_EJIDO[0], lng=EL_EJIDO[1])
    assert rejection_reason(fresh, spec, None) is None


def test_no_limit_configured(spec: SearchSpec) -> None:
    spec.commute.max_km = None
    assert rejection_reason(make_listing(lat=EL_EJIDO[0], lng=EL_EJIDO[1]), spec, WORK) is None


def test_refilter_hides_stored_listings_that_now_fail(spec: SearchSpec) -> None:
    store = JsonStore()
    far = make_listing(source_id="far", lat=EL_EJIDO[0], lng=EL_EJIDO[1])
    near = make_listing(source_id="near", lat=ROQUETAS[0], lng=ROQUETAS[1])
    store.upsert([far, near])
    hidden = refilter(store, spec, WORK)
    assert [x.id for x in hidden] == [far.id]
    assert [x.id for x in store.active_listings()] == [near.id]
    assert refilter(store, spec, WORK) == []  # nothing left to hide


def test_commute_text_walks_or_drives() -> None:
    assert commute_text(make_listing(), None) == ""
    assert commute_text(make_listing(lat=None, lng=None), WORK) == ""
    assert commute_text(make_listing(), WORK) == "🚶 0 min a pé do trabalho"
    assert commute_text(make_listing(lat=ROQUETAS[0], lng=ROQUETAS[1]), WORK) == (
        "🚗 16 km do trabalho"
    )


def test_caption_shows_the_commute_under_the_place() -> None:
    listing = make_listing(lat=WORK[0] + 1 / 111.2, lng=WORK[1], municipality="Almería")
    lines = caption(listing, WORK).split("\n")
    walk = lines.index("🚶 16 min a pé do trabalho")
    assert lines[walk - 1] == place(listing) == "Almería"
    assert "a pé" not in caption(make_listing())  # no work point, no line
