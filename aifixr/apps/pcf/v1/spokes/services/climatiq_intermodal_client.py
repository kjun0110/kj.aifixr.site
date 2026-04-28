"""Climatiq Freight intermodal v3 클라이언트 (운송 구간 CO2e)."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

import httpx

from aifixr.apps.data_mgmt.v1.models.enums.sup_transport_mode import SupTransportMode

CLIMATIQ_INTERMODAL_V3_URL = "https://api.climatiq.io/freight/v3/intermodal"
USER_AGENT = "aifixr-kj-pcf/1.0"


class PcfClimatiqHttpError(Exception):
    def __init__(self, message: str, *, status_code: int, body_text: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.body_text = body_text


@dataclass(frozen=True)
class IntermodalEstimateResult:
    co2e_kg: float
    distance_km: float | None
    cargo_tonnes: float | None
    co2e_calculation_method: str | None
    raw_json: str


def _location_label(leg: Any) -> str | None:
    parts: list[str] = []
    origin_address_detail = getattr(leg, "origin_address_detail", None)
    origin_country_code = getattr(leg, "origin_country_code", None)
    origin_country = getattr(leg, "origin_country", None)
    if origin_address_detail:
        parts.append(str(origin_address_detail).strip())
    if origin_country_code:
        parts.append(str(origin_country_code).strip())
    elif origin_country:
        parts.append(str(origin_country).strip())
    return ", ".join(parts) if parts else None


def _location_label_dest(leg: Any) -> str | None:
    parts: list[str] = []
    destination_address_detail = getattr(leg, "destination_address_detail", None)
    dest_country_code = getattr(leg, "dest_country_code", None)
    destination_country = getattr(leg, "destination_country", None)
    if destination_address_detail:
        parts.append(str(destination_address_detail).strip())
    if dest_country_code:
        parts.append(str(dest_country_code).strip())
    elif destination_country:
        parts.append(str(destination_country).strip())
    return ", ".join(parts) if parts else None


def map_sup_mode_to_climatiq(mode: str | None) -> str:
    if mode == SupTransportMode.LAND.value:
        return "road"
    if mode == SupTransportMode.SEA.value:
        return "sea"
    if mode == SupTransportMode.AIR.value:
        return "air"
    if mode == SupTransportMode.RAIL.value:
        return "rail"
    return "road"


def parse_cargo_tonnes(leg: Any) -> float:
    raw = str(getattr(leg, "transport_qty", "") or "").strip()
    if not raw:
        raise ValueError("운송 물량(transport_qty)이 비어 있습니다.")
    try:
        qty = float(raw.replace(",", ""))
    except ValueError as e:
        raise ValueError(f"운송 물량을 숫자로 해석할 수 없습니다: {raw!r}") from e
    if qty <= 0:
        raise ValueError("운송 물량은 0보다 커야 합니다.")
    unit_raw = str(getattr(leg, "transport_qty_unit", "") or "")
    u = unit_raw.strip().lower().replace(" ", "")
    # UI·문서 혼용 (m³ 등)
    u_norm = u.replace("m³", "m3").replace("m²", "m2")
    if not u_norm:
        return qty
    unsupported_mass_adjacent = (
        "ton.km",
        "tonkm",
        "m3",
        "m2",
        "mj",
        "kwh",
        "ea",
        "개",
        "teu",
        "cbm",
    )
    if u_norm in unsupported_mass_adjacent or any(x in u_norm for x in ("ton.km", "tonkm")):
        raise ValueError(
            "Climatiq 운송 화물량은 무게(kg, g, ton)만 지원합니다. "
            f"ton.km·TEU·CBM·부피·에너지·개수 단위는 사용할 수 없습니다. (단위: {unit_raw!r})"
        )
    if u_norm in ("g", "gram", "grams"):
        return qty / 1_000_000.0
    if u_norm in ("kg", "kilogram", "kilograms") or "kg" in u_norm:
        return qty / 1000.0
    if u_norm in ("t", "ton", "tons", "tonne", "tonnes", "mt", ""):
        return qty
    raise ValueError(
        "Climatiq 운송 화물량은 무게 단위(kg, g, ton)만 지원합니다. "
        f"(단위: {unit_raw!r})"
    )


def build_route_payload(leg: Any) -> list[dict[str, Any]]:
    o = _location_label(leg)
    d = _location_label_dest(leg)
    if not o or not d:
        raise ValueError(
            "운송 구간에 출발지/도착지 정보(주소 또는 국가 코드)가 부족합니다."
        )
    mode = map_sup_mode_to_climatiq(getattr(leg, "transport_mode", None))
    return [
        {"location": o},
        {"transport_mode": mode},
        {"location": d},
    ]


async def estimate_intermodal_kgco2e(
    *,
    api_key: str,
    leg: Any,
    timeout_s: float = 90.0,
) -> IntermodalEstimateResult:
    cargo_t = parse_cargo_tonnes(leg)
    route = build_route_payload(leg)
    body: dict[str, Any] = {
        "route": route,
        "cargo": {"weight": cargo_t, "weight_unit": "t"},
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
    }
    async with httpx.AsyncClient(timeout=timeout_s) as client:
        resp = await client.post(
            CLIMATIQ_INTERMODAL_V3_URL,
            headers=headers,
            json=body,
        )
    text = resp.text
    if resp.status_code >= 400:
        raise PcfClimatiqHttpError(
            f"Climatiq HTTP {resp.status_code}: {text[:2000]}",
            status_code=resp.status_code,
            body_text=text,
        )
    try:
        data = resp.json()
    except json.JSONDecodeError as e:
        raise PcfClimatiqHttpError("Climatiq 응답 JSON 파싱 실패", status_code=resp.status_code, body_text=text) from e
    co2e = data.get("co2e")
    if co2e is None:
        raise PcfClimatiqHttpError("Climatiq 응답에 co2e가 없습니다.", status_code=resp.status_code, body_text=text)
    unit = (data.get("co2e_unit") or "kg").lower()
    co2e_f = float(co2e)
    if unit != "kg":
        co2e_f = co2e_f
    dist = data.get("distance_km")
    ct = data.get("cargo_tonnes")
    method = data.get("co2e_calculation_method")
    return IntermodalEstimateResult(
        co2e_kg=round(co2e_f, 8),
        distance_km=float(dist) if dist is not None else None,
        cargo_tonnes=float(ct) if ct is not None else cargo_t,
        co2e_calculation_method=str(method) if method else None,
        raw_json=json.dumps(data, ensure_ascii=False)[:65000],
    )


def is_iso_alpha2(code: str | None) -> bool:
    if not code:
        return False
    return bool(re.fullmatch(r"[A-Z]{2}", code.strip()))
