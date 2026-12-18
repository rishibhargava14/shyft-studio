"""PlacesProvider: Google Places (New) for real lookups; golden fixtures in MOCK_MODE."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

import httpx
from pydantic import BaseModel, Field

from app.credentials import ResolvedCredential
from app.fixtures import find_by_name, find_by_url, guess_category


class PlacePhoto(BaseModel):
    tag: str = "storefront"
    caption: str | None = None
    url: str | None = None
    attribution: str | None = None


class PlaceResult(BaseModel):
    place_id: str
    name: str
    category: str = "other"
    types: list[str] = Field(default_factory=list)
    address: str | None = None
    city: str | None = None
    coords: dict[str, float] | None = None
    phone: str | None = None
    website: str | None = None
    google_maps_url: str | None = None
    rating: float | None = None
    review_count: int | None = None
    hours: dict[str, list[list[str]]] | None = None
    reviews: list[dict[str, Any]] = Field(default_factory=list)
    photos: list[PlacePhoto] = Field(default_factory=list)
    fixture_id: str | None = None


class PlacesProvider(ABC):
    @abstractmethod
    async def lookup(self, name: str | None, city: str | None, url: str | None) -> PlaceResult | None: ...

    @abstractmethod
    async def reviews(self, place_id: str, previous_count: int) -> list[dict[str, Any]]: ...


class MockPlacesProvider(PlacesProvider):
    async def lookup(self, name, city, url):
        g = find_by_url(url) if url else find_by_name(name, city)
        if g:
            return PlaceResult(**g["places"], fixture_id=g["id"])
        if not name:
            return None
        # Unknown business: return only what the owner typed; never invent details.
        return PlaceResult(place_id=f"mock_{abs(hash(name)) % 10**8}", name=name.strip(), city=city,
                           category=guess_category(name))

    async def reviews(self, place_id, previous_count):
        for g in find_all():
            if g["places"]["place_id"] == place_id:
                return list(g["places"].get("reviews", [])) + list(g["places"].get("new_reviews", []))
        return []


def find_all():
    from app.fixtures import golden

    return list(golden().values())


TYPE_TO_CATEGORY = {
    "bakery": "bakery_cafe", "cafe": "bakery_cafe", "coffee_shop": "bakery_cafe", "restaurant": "bakery_cafe",
    "beauty_salon": "salon_spa", "hair_care": "salon_spa", "spa": "salon_spa", "barber_shop": "salon_spa",
    "plumber": "home_services", "electrician": "home_services", "painter": "home_services", "locksmith": "home_services",
    "dentist": "clinic", "doctor": "clinic", "hospital": "clinic", "physiotherapist": "clinic",
    "school": "tutor_coaching", "secondary_school": "tutor_coaching", "tutoring": "tutor_coaching",
}
DAY_KEYS = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"]


class GooglePlacesProvider(PlacesProvider):  # pragma: no cover - network
    BASE = "https://places.googleapis.com/v1"
    FIELDS = (
        "places.id,places.displayName,places.types,places.formattedAddress,places.location,"
        "places.nationalPhoneNumber,places.websiteUri,places.googleMapsUri,places.rating,places.userRatingCount,"
        "places.regularOpeningHours,places.reviews,places.photos,places.addressComponents"
    )

    def __init__(self, cred: ResolvedCredential):
        self.key = cred.api_key or ""

    async def lookup(self, name, city, url):
        query = " ".join(x for x in [name, city] if x) or url
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.post(
                f"{self.BASE}/places:searchText",
                headers={"X-Goog-Api-Key": self.key, "X-Goog-FieldMask": self.FIELDS},
                json={"textQuery": query, "languageCode": "en", "regionCode": "IN"},
            )
            r.raise_for_status()
            places = r.json().get("places", [])
        if not places:
            return None
        p = places[0]
        hours = None
        if p.get("regularOpeningHours", {}).get("periods"):
            hours = {d: [] for d in DAY_KEYS}
            for per in p["regularOpeningHours"]["periods"]:
                o, c = per.get("open", {}), per.get("close", {})
                day = DAY_KEYS[o.get("day", 0)]
                hours[day].append([f"{o.get('hour', 0):02d}:{o.get('minute', 0):02d}",
                                   f"{c.get('hour', 23):02d}:{c.get('minute', 59):02d}"])
        city_name = next((c["longText"] for c in p.get("addressComponents", []) if "locality" in c.get("types", [])), city)
        category = next((TYPE_TO_CATEGORY[t] for t in p.get("types", []) if t in TYPE_TO_CATEGORY), "other")
        return PlaceResult(
            place_id=p["id"], name=p["displayName"]["text"], category=category, types=p.get("types", []),
            address=p.get("formattedAddress"), city=city_name,
            coords={"lat": p["location"]["latitude"], "lng": p["location"]["longitude"]} if p.get("location") else None,
            phone=p.get("nationalPhoneNumber"), website=p.get("websiteUri"), google_maps_url=p.get("googleMapsUri"),
            rating=p.get("rating"), review_count=p.get("userRatingCount"), hours=hours,
            reviews=[
                {"author": rv.get("authorAttribution", {}).get("displayName", "Google user"), "rating": rv.get("rating"),
                 "text": rv.get("text", {}).get("text", ""), "date": (rv.get("publishTime") or "")[:10]}
                for rv in p.get("reviews", []) if rv.get("text", {}).get("text")
            ],
            photos=[
                PlacePhoto(
                    tag="storefront" if i == 0 else "interior",
                    url=f"{self.BASE}/{ph['name']}/media?maxWidthPx=1600&key={self.key}",
                    attribution="; ".join(a.get("displayName", "") for a in ph.get("authorAttributions", [])) or "Google",
                )
                for i, ph in enumerate(p.get("photos", [])[:6])
            ],
        )

    async def reviews(self, place_id, previous_count):
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get(
                f"{self.BASE}/places/{place_id}",
                headers={"X-Goog-Api-Key": self.key, "X-Goog-FieldMask": "reviews"},
            )
            r.raise_for_status()
        return [
            {"author": rv.get("authorAttribution", {}).get("displayName", "Google user"), "rating": rv.get("rating"),
             "text": rv.get("text", {}).get("text", ""), "date": (rv.get("publishTime") or "")[:10]}
            for rv in r.json().get("reviews", [])
        ]


def places_provider(cred: ResolvedCredential) -> PlacesProvider:
    return MockPlacesProvider() if cred.is_mock else GooglePlacesProvider(cred)
