"""Idempotent demo-data seeder using the live EnergyGrid REST API.

Usage:
  python -m app.cli.seed_demo --api-base https://energygrid-api.onrender.com/api/v1 --from-env
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
import math
import os
import sys
from typing import Any, Sequence
from zoneinfo import ZoneInfo

import httpx

DEMO_FACILITIES: list[dict[str, Any]] = [
    {
        "id": "demo-north-assembly",
        "code": "DEMO-NA01",
        "name": "Demo North Assembly Plant",
        "location": "Detroit, MI",
        "timezone": "America/Detroit",
        "currency_code": "USD",
        "contracted_demand_kw": "1850.00",
        "off_peak_tariff_rate": "0.0950",
        "mid_peak_tariff_rate": "0.1450",
        "peak_tariff_rate": "0.2250",
    },
    {
        "id": "demo-foundry-press",
        "code": "DEMO-FP02",
        "name": "Demo Foundry & Press Hall",
        "location": "Pittsburgh, PA",
        "timezone": "America/New_York",
        "currency_code": "USD",
        "contracted_demand_kw": "2600.00",
        "off_peak_tariff_rate": "0.0880",
        "mid_peak_tariff_rate": "0.1380",
        "peak_tariff_rate": "0.2100",
    },
]

DEMO_ZONES: list[dict[str, Any]] = [
    {
        "facility_id": "demo-north-assembly",
        "slug": "cnc-machining",
        "name": "CNC Machining Line 1-4",
        "primary_meter_code": "DEMO-MTR-101",
        "share_pct": "60.00",
        "status": "Nominal",
    },
    {
        "facility_id": "demo-north-assembly",
        "slug": "compressed-air",
        "name": "Compressed Air Header",
        "primary_meter_code": "DEMO-MTR-102",
        "share_pct": "40.00",
        "status": "Fault",
    },
    {
        "facility_id": "demo-foundry-press",
        "slug": "hydraulic-stamping",
        "name": "Hydraulic Stamping Presses",
        "primary_meter_code": "DEMO-MTR-201",
        "share_pct": "65.00",
        "status": "Warning",
    },
    {
        "facility_id": "demo-foundry-press",
        "slug": "thermal-hvac",
        "name": "Thermal Curing & HVAC Bay",
        "primary_meter_code": "DEMO-MTR-202",
        "share_pct": "35.00",
        "status": "Nominal",
    },
]

DEMO_METERS: list[dict[str, Any]] = [
    {
        "facility_id": "demo-north-assembly",
        "zone_slug": "cnc-machining",
        "meter_code": "DEMO-MTR-101",
        "equipment_name": "5-Axis CNC Bank A",
        "rated_kw": "800.00",
        "nominal_interval_seconds": 3600,
        "current_kw": "542.00",
        "power_factor": "0.945",
        "thd_pct": "2.80",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-12",
    },
    {
        "facility_id": "demo-north-assembly",
        "zone_slug": "cnc-machining",
        "meter_code": "DEMO-MTR-101B",
        "equipment_name": "5-Axis CNC Bank B",
        "rated_kw": "600.00",
        "nominal_interval_seconds": 3600,
        "current_kw": "396.00",
        "power_factor": "0.932",
        "thd_pct": "3.10",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-15",
    },
    {
        "facility_id": "demo-north-assembly",
        "zone_slug": "compressed-air",
        "meter_code": "DEMO-MTR-102",
        "equipment_name": "Rotary Screw Compressor #2",
        "rated_kw": "450.00",
        "nominal_interval_seconds": 3600,
        "current_kw": "312.00",
        "power_factor": "0.825",
        "thd_pct": "6.70",
        "status": "Fault",
        "last_calibrated_at": "2026-10-08",
    },
    {
        "facility_id": "demo-north-assembly",
        "zone_slug": "compressed-air",
        "meter_code": "DEMO-MTR-102B",
        "equipment_name": "Air Dryer & Receiver Header",
        "rated_kw": "220.00",
        "nominal_interval_seconds": 3600,
        "current_kw": "144.00",
        "power_factor": "0.915",
        "thd_pct": "3.40",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-05",
    },
    {
        "facility_id": "demo-foundry-press",
        "zone_slug": "hydraulic-stamping",
        "meter_code": "DEMO-MTR-201",
        "equipment_name": "1200T Hydraulic Press B",
        "rated_kw": "900.00",
        "nominal_interval_seconds": 3600,
        "current_kw": "668.00",
        "power_factor": "0.840",
        "thd_pct": "5.90",
        "status": "Warning",
        "last_calibrated_at": "2026-10-20",
    },
    {
        "facility_id": "demo-foundry-press",
        "zone_slug": "hydraulic-stamping",
        "meter_code": "DEMO-MTR-201B",
        "equipment_name": "Transfer & Trim Press Line",
        "rated_kw": "500.00",
        "nominal_interval_seconds": 3600,
        "current_kw": "310.00",
        "power_factor": "0.925",
        "thd_pct": "3.20",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-10",
    },
    {
        "facility_id": "demo-foundry-press",
        "zone_slug": "thermal-hvac",
        "meter_code": "DEMO-MTR-202",
        "equipment_name": "Curing Oven & Chiller Loop",
        "rated_kw": "700.00",
        "nominal_interval_seconds": 3600,
        "current_kw": "456.00",
        "power_factor": "0.950",
        "thd_pct": "2.30",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-18",
    },
    {
        "facility_id": "demo-foundry-press",
        "zone_slug": "thermal-hvac",
        "meter_code": "DEMO-MTR-202B",
        "equipment_name": "Makeup Air & Exhaust Unit",
        "rated_kw": "350.00",
        "nominal_interval_seconds": 3600,
        "current_kw": "214.00",
        "power_factor": "0.940",
        "thd_pct": "2.60",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-18",
    },
]


@dataclass(frozen=True)
class SeedSummary:
    facilities_created: int
    zones_created: int
    meters_created: int
    readings_inserted: int
    readings_duplicates: int
    analytics_processed: int
    anomalies_total: int
    anomalies_transitioned: int
    insights_total: int
    insights_transitioned: int


def _raise_for_status(response: httpx.Response, context: str) -> Any:
    if response.status_code >= 400:
        raise RuntimeError(f"{context} failed ({response.status_code}): {response.text}")
    if response.status_code == 204 or not response.content:
        return None
    return response.json()


def _paginate_all(
    client: httpx.Client,
    headers: dict[str, str],
    path: str,
    params: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    page = 1
    while True:
        query = {**(params or {}), "page": page, "page_size": 100}
        data = _raise_for_status(
            client.get(path, headers=headers, params=query), f"GET {path}"
        )
        batch = data.get("items", [])
        items.extend(batch)
        pages = data.get("pages", 0)
        if page >= pages or not batch:
            break
        page += 1
    return items


def build_demo_readings(
    *,
    meters_by_code: dict[str, dict[str, Any]],
    anchor_utc: datetime,
    primary_hours: int = 18 * 24,
    secondary_hours: int = 48,
) -> list[dict[str, Any]]:
    """Generate deterministic hourly telemetry with normal, warning, critical, and insight patterns."""
    anchor = anchor_utc.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    readings: list[dict[str, Any]] = []

    tz_by_facility = {
        "demo-north-assembly": ZoneInfo("America/Detroit"),
        "demo-foundry-press": ZoneInfo("America/New_York"),
    }

    def _emit(
        meter_code: str,
        hours_back: int,
        actual_kw: float,
        pf: float,
        temp_c: float,
    ) -> None:
        meter = meters_by_code[meter_code]
        ts = anchor - timedelta(hours=hours_back)
        kw = Decimal(f"{actual_kw:.2f}")
        readings.append(
            {
                "meter_id": meter["id"],
                "recorded_at": ts.isoformat(),
                "interval_seconds": 3600,
                "actual_kw": str(kw),
                "energy_kwh": str(kw.quantize(Decimal("0.0001"))),
                "power_factor": f"{pf:.3f}",
                "ambient_temp_c": f"{temp_c:.2f}",
                "quality_flag": "valid",
                "source": "meter_feed",
            }
        )

    for h in range(primary_hours - 1, -1, -1):
        ts = anchor - timedelta(hours=h)
        det_local = ts.astimezone(tz_by_facility["demo-north-assembly"])
        pit_local = ts.astimezone(tz_by_facility["demo-foundry-press"])
        det_hr = det_local.hour
        pit_hr = pit_local.hour
        jitter = math.sin(h * 0.7) * 2.5

        # DEMO-MTR-101: Nominal CNC load, 1 Elevated spike at h == 4 (~2.4 sigma)
        cnc_base = 460.0 if 7 <= det_hr < 19 else 220.0
        cnc_kw = cnc_base + jitter + (cnc_base * 0.048 if h == 4 else 0.0)
        _emit("DEMO-MTR-101", h, cnc_kw, 0.945, 20.5 + 3.0 * math.sin(det_hr / 3.8))

        # DEMO-MTR-102: High off-peak baseload + Low PF + Critical spike (h == 2, ~6 sigma) & High spike (h == 18, ~3.1 sigma)
        comp_base = 252.0 if 6 <= det_hr < 22 else 234.0
        comp_spike = comp_base * 0.12 if h == 2 else (comp_base * 0.062 if h == 18 else 0.0)
        _emit("DEMO-MTR-102", h, comp_base + jitter + comp_spike, 0.825, 22.0 + 2.0 * math.sin(det_hr / 4.0))

        # DEMO-MTR-201: Heavy peak-hour share + Low PF + High spike (h == 6, ~3.1 sigma) & Elevated spike (h == 26, ~2.4 sigma)
        is_peak_hr = (9 <= pit_hr < 12) or (18 <= pit_hr < 22)
        press_base = 620.0 if is_peak_hr else 160.0
        press_spike = press_base * 0.062 if h == 6 else (press_base * 0.048 if h == 26 else 0.0)
        _emit("DEMO-MTR-201", h, press_base + jitter + press_spike, 0.840, 23.0 + 3.5 * math.sin(pit_hr / 3.5))

        # DEMO-MTR-202: Strong thermal correlation + Critical spike (h == 8, ~6 sigma)
        temp_val = 17.0 + 13.0 * (0.5 + 0.5 * math.sin((pit_hr - 6) * math.pi / 12.0))
        hvac_base = 280.0 + 9.0 * (temp_val - 17.0)
        hvac_spike = hvac_base * 0.12 if h == 8 else 0.0
        _emit("DEMO-MTR-202", h, hvac_base + (jitter * 0.6) + hvac_spike, 0.950, temp_val)

    for h in range(secondary_hours - 1, -1, -1):
        ts = anchor - timedelta(hours=h)
        det_hr = ts.astimezone(tz_by_facility["demo-north-assembly"]).hour
        pit_hr = ts.astimezone(tz_by_facility["demo-foundry-press"]).hour
        jitter = math.cos(h * 0.5) * 2.0
        _emit("DEMO-MTR-101B", h, (380.0 if 7 <= det_hr < 19 else 170.0) + jitter, 0.932, 20.0)
        _emit("DEMO-MTR-102B", h, 144.0 + jitter, 0.915, 21.5)
        _emit("DEMO-MTR-201B", h, (310.0 if 8 <= pit_hr < 20 else 130.0) + jitter, 0.925, 22.0)
        _emit("DEMO-MTR-202B", h, 212.0 + jitter, 0.940, 21.0)

    return readings


def run_seed(
    *,
    client: httpx.Client,
    email: str,
    password: str,
    anchor_utc: datetime | None = None,
    primary_hours: int = 18 * 24,
    secondary_hours: int = 48,
) -> SeedSummary:
    login_data = _raise_for_status(
        client.post("/auth/login", json={"email": email.strip(), "password": password}),
        "POST /auth/login",
    )
    if login_data["user"]["role"] != "admin":
        raise RuntimeError("Demo seeding requires an Admin account.")
    headers = {"Authorization": f"Bearer {login_data['access_token']}"}

    existing_facs = {
        f["id"]: f for f in _paginate_all(client, headers, "/facilities")
    }
    facs_created = 0
    for spec in DEMO_FACILITIES:
        if spec["id"] not in existing_facs:
            created = _raise_for_status(
                client.post("/facilities", headers=headers, json=spec),
                f"POST /facilities ({spec['id']})",
            )
            existing_facs[created["id"]] = created
            facs_created += 1

    zones_created = 0
    zones_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    for fac_id in {s["facility_id"] for s in DEMO_ZONES}:
        for z in _paginate_all(client, headers, "/zones", {"facility_id": fac_id}):
            zones_by_key[(z["facility_id"], z["slug"])] = z
    for spec in DEMO_ZONES:
        key = (spec["facility_id"], spec["slug"])
        if key not in zones_by_key:
            created = _raise_for_status(
                client.post("/zones", headers=headers, json=spec),
                f"POST /zones ({spec['slug']})",
            )
            zones_by_key[key] = created
            zones_created += 1

    meters_created = 0
    meters_by_code: dict[str, dict[str, Any]] = {}
    for fac_id in {s["facility_id"] for s in DEMO_METERS}:
        for m in _paginate_all(client, headers, "/meters", {"facility_id": fac_id}):
            meters_by_code[m["meter_code"]] = m
    for spec in DEMO_METERS:
        if spec["meter_code"] not in meters_by_code:
            zone = zones_by_key[(spec["facility_id"], spec["zone_slug"])]
            payload = {k: v for k, v in spec.items() if k != "zone_slug"}
            payload["zone_id"] = zone["id"]
            created = _raise_for_status(
                client.post("/meters", headers=headers, json=payload),
                f"POST /meters ({spec['meter_code']})",
            )
            meters_by_code[created["meter_code"]] = created
            meters_created += 1

    resolved_anchor = anchor_utc or (datetime.now(UTC) - timedelta(hours=1))
    readings = build_demo_readings(
        meters_by_code=meters_by_code,
        anchor_utc=resolved_anchor,
        primary_hours=primary_hours,
        secondary_hours=secondary_hours,
    )

    inserted_total = 0
    duplicates_total = 0
    chunk_size = 500
    for idx in range(0, len(readings), chunk_size):
        chunk = readings[idx : idx + chunk_size]
        summary = _raise_for_status(
            client.post(
                "/telemetry/readings/bulk",
                headers=headers,
                json={"atomic": False, "readings": chunk},
            ),
            "POST /telemetry/readings/bulk",
        )
        inserted_total += int(summary.get("inserted_count", 0))
        duplicates_total += int(summary.get("duplicate_count", 0))

    processed_total = 0
    cursor: dict[str, Any] | None = None
    for _ in range(25):
        body: dict[str, Any] = {"max_readings": 1000, "include_insights": True}
        if cursor is not None:
            body["cursor"] = cursor
        proc = _raise_for_status(
            client.post("/analytics/process", headers=headers, json=body),
            "POST /analytics/process",
        )
        processed_total += int(proc.get("processed_readings", 0))
        if not proc.get("has_more") or not proc.get("next_cursor"):
            break
        cursor = proc["next_cursor"]

    all_anomalies: list[dict[str, Any]] = []
    for fac in DEMO_FACILITIES:
        all_anomalies.extend(
            _paginate_all(client, headers, "/anomalies", {"facility_id": fac["id"]})
        )
    all_anomalies.sort(key=lambda a: (a["detected_at"], a["event_code"]))

    anomalies_transitioned = 0
    statuses_present = {a["status"] for a in all_anomalies}
    open_candidates = [a for a in all_anomalies if a["status"] == "Open"]
    # Leave the newest Open Critical/High alert Open for live demo triage; transition earlier Open ones
    if len(open_candidates) >= 2:
        transitions = [
            ("Acknowledged", "/acknowledge", {"note": "Acknowledged during demo baseline triage."}),
            ("Assigned", "/investigate", {"note": "Assigned to plant reliability team for inspection."}),
            ("Resolved", "/resolve", {"note": "Verified valve calibration and restored nominal draw."}),
        ]
        candidate_idx = 0
        for target_status, endpoint, payload in transitions:
            if target_status in statuses_present:
                continue
            if candidate_idx >= len(open_candidates) - 1:
                break
            target = open_candidates[candidate_idx]
            candidate_idx += 1
            _raise_for_status(
                client.post(f"/anomalies/{target['id']}{endpoint}", headers=headers, json=payload),
                f"POST /anomalies/{target['id']}{endpoint}",
            )
            anomalies_transitioned += 1

    all_insights: list[dict[str, Any]] = []
    for fac in DEMO_FACILITIES:
        all_insights.extend(
            _paginate_all(client, headers, "/insights", {"facility_id": fac["id"]})
        )
    all_insights.sort(key=lambda i: (i["facility_id"], i["rule_code"], i["id"]))

    insights_transitioned = 0
    insight_statuses = {i["status"] for i in all_insights}
    recommended = [i for i in all_insights if i["status"] == "Recommended"]
    for target_status, note in [
        ("In Progress", "Scheduled maintenance window for optimization."),
        ("Implemented", "Verified implementation during commissioning."),
    ]:
        if target_status in insight_statuses or len(recommended) <= 1:
            continue
        target = recommended.pop(0)
        resp = client.patch(
            f"/insights/{target['id']}",
            headers=headers,
            json={"status": target_status, "note": note},
        )
        if resp.status_code == 409:
            continue
        _raise_for_status(resp, f"PATCH /insights/{target['id']}")
        insights_transitioned += 1

    return SeedSummary(
        facilities_created=facs_created,
        zones_created=zones_created,
        meters_created=meters_created,
        readings_inserted=inserted_total,
        readings_duplicates=duplicates_total,
        analytics_processed=processed_total,
        anomalies_total=len(all_anomalies),
        anomalies_transitioned=anomalies_transitioned,
        insights_total=len(all_insights),
        insights_transitioned=insights_transitioned,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Idempotently seed EnergyGrid demo data via REST API.")
    parser.add_argument("--api-base", required=True, help="API v1 base URL")
    parser.add_argument("--from-env", action="store_true", help="Read ENERGYGRID_ADMIN_EMAIL and ENERGYGRID_ADMIN_PASSWORD from env")
    args = parser.parse_args(argv)

    if not args.from_env:
        print("Error: --from-env is required so credentials are never passed on CLI.", file=sys.stderr)
        return 1

    email = os.getenv("ENERGYGRID_ADMIN_EMAIL", "").strip()
    password = os.getenv("ENERGYGRID_ADMIN_PASSWORD", "")
    if not email or not password:
        print("Error: ENERGYGRID_ADMIN_EMAIL and ENERGYGRID_ADMIN_PASSWORD must be set.", file=sys.stderr)
        return 1

    with httpx.Client(base_url=args.api_base.rstrip("/"), timeout=60.0) as client:
        summary = run_seed(client=client, email=email, password=password)

    print(
        "Demo seed summary: "
        f"facilities_created={summary.facilities_created}, "
        f"zones_created={summary.zones_created}, "
        f"meters_created={summary.meters_created}, "
        f"readings_inserted={summary.readings_inserted}, "
        f"readings_duplicates={summary.readings_duplicates}, "
        f"analytics_processed={summary.analytics_processed}, "
        f"anomalies_total={summary.anomalies_total}, "
        f"anomalies_transitioned={summary.anomalies_transitioned}, "
        f"insights_total={summary.insights_total}, "
        f"insights_transitioned={summary.insights_transitioned}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
