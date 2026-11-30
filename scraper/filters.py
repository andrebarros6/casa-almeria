"""Hard filters from the search spec. Returns a rejection reason, or None if the listing passes."""

from __future__ import annotations

import re
import unicodedata

from scraper.config import SearchSpec
from scraper.geo import Point, distance_km, point_of
from scraper.models import Listing


def _fold(text: str) -> str:
    """Lowercase, strip accents, collapse whitespace."""
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text)


def phrase_hit(listing: Listing, phrases: list[str]) -> str | None:
    haystack = _fold(f"{listing.title} {listing.description}")
    for phrase in phrases:
        if _fold(phrase) in haystack:
            return phrase
    return None


def distance_reason(listing: Listing, spec: SearchSpec, work: Point | None) -> str | None:
    limit = spec.commute.max_km
    if limit is None:
        return None
    if work is None:  # can't measure today: keep yesterday's verdict
        previous = listing.rejected_reason
        return previous if previous and previous.startswith(TOO_FAR) else None
    here = point_of(listing.lat, listing.lng)
    if here is None:  # no pin: give it the benefit of the doubt
        return None
    km = distance_km(work, here)
    return f"{TOO_FAR}: {km:.1f} km > {limit:g}" if km > limit else None


def must_have_ok(listing: Listing, spec: SearchSpec) -> bool:
    f = listing.features
    has_lift, has_ac = "elevator" in f, "ac" in f
    if listing.property_type == "house":
        return has_ac
    rule = spec.must_have.rule
    if rule == "elevator_and_ac":
        return has_lift and has_ac
    if rule == "elevator_or_ac":
        return has_lift or has_ac
    # ac_plus_elevator_if_above_1st: unknown floor is given the benefit of the doubt.
    needs_lift = listing.floor is not None and listing.floor >= 2
    return has_ac and (has_lift or not needs_lift)


TOO_FAR = "too far"


def rejection_reason(listing: Listing, spec: SearchSpec, work: Point | None = None) -> str | None:
    """`work` is the commute point; without it the distance rule can't be judged.

    In that case a listing already rejected for distance stays rejected, so one failed
    geocode can't bring dozens of far-away flats back as "new".
    """
    if listing.price_eur > spec.max_price_eur:
        return f"price {listing.price_eur} > {spec.max_price_eur}"
    if listing.bedrooms is not None and listing.bedrooms < spec.min_bedrooms:
        return f"bedrooms {listing.bedrooms} < {spec.min_bedrooms}"
    if listing.property_type is not None and listing.property_type not in spec.property_types:
        return f"type {listing.property_type}"
    far = distance_reason(listing, spec, work)
    if far:
        return far
    if listing.is_temporary:
        return "short-term: portal flag"
    hit = phrase_hit(listing, spec.short_term_blocklist)
    if hit:
        return f"short-term: '{hit}'"
    hit = phrase_hit(listing, spec.room_share_blocklist)
    if hit:
        return f"room share: '{hit}'"
    if listing.features_known and not must_have_ok(listing, spec):
        return f"must-have ({spec.must_have.rule})"
    return None
