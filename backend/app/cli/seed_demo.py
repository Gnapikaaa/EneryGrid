"""Idempotent demo-data seeder using the live EnergyGrid REST API.

Usage:
  python -m app.cli.seed_demo --api-base https://energygrid-api.onrender.com/api/v1 --from-env
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
import math
import os
import sys
import time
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
    {
        "id": "demo-midwest-coldchain",
        "code": "DEMO-MC03",
        "name": "Demo Midwest Cold Storage Hub",
        "location": "Chicago, IL",
        "timezone": "America/Chicago",
        "currency_code": "USD",
        "contracted_demand_kw": "2200.00",
        "off_peak_tariff_rate": "0.0820",
        "mid_peak_tariff_rate": "0.1280",
        "peak_tariff_rate": "0.1980",
    },
    {
        "id": "demo-pacific-semicon",
        "code": "DEMO-PS04",
        "name": "Demo Pacific Cleanroom Fab",
        "location": "San Jose, CA",
        "timezone": "America/Los_Angeles",
        "currency_code": "USD",
        "contracted_demand_kw": "3400.00",
        "off_peak_tariff_rate": "0.1150",
        "mid_peak_tariff_rate": "0.1750",
        "peak_tariff_rate": "0.2850",
    },
    {
        "id": "demo-gulf-petrochem",
        "code": "DEMO-GP05",
        "name": "Demo Gulf Process Refinery",
        "location": "Houston, TX",
        "timezone": "America/Chicago",
        "currency_code": "USD",
        "contracted_demand_kw": "3100.00",
        "off_peak_tariff_rate": "0.0750",
        "mid_peak_tariff_rate": "0.1180",
        "peak_tariff_rate": "0.1890",
    },
    {
        "id": "demo-atlantic-logistics",
        "code": "DEMO-AL06",
        "name": "Demo Atlantic Automated DC",
        "location": "Atlanta, GA",
        "timezone": "America/New_York",
        "currency_code": "USD",
        "contracted_demand_kw": "1650.00",
        "off_peak_tariff_rate": "0.0900",
        "mid_peak_tariff_rate": "0.1390",
        "peak_tariff_rate": "0.2150",
    },
]

DEMO_ZONES: list[dict[str, Any]] = [
    # Facility 1: Demo North Assembly Plant (existing 2 zones preserved)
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
    # Facility 2: Demo Foundry & Press Hall (existing 2 zones preserved)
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
    # Facility 3: Demo Midwest Cold Storage Hub
    {
        "facility_id": "demo-midwest-coldchain",
        "slug": "blast-freezers",
        "name": "Blast Freezer Rack A",
        "primary_meter_code": "DEMO-MTR-301",
        "share_pct": "35.00",
        "status": "Warning",
    },
    {
        "facility_id": "demo-midwest-coldchain",
        "slug": "ammonia-compressors",
        "name": "Ammonia Screw Compressors",
        "primary_meter_code": "DEMO-MTR-302",
        "share_pct": "30.00",
        "status": "Fault",
    },
    {
        "facility_id": "demo-midwest-coldchain",
        "slug": "chilled-docks",
        "name": "Refrigerated Loading Docks",
        "primary_meter_code": "DEMO-MTR-303",
        "share_pct": "20.00",
        "status": "Nominal",
    },
    {
        "facility_id": "demo-midwest-coldchain",
        "slug": "glycol-defrost",
        "name": "Glycol & Defrost Loop",
        "primary_meter_code": "DEMO-MTR-304",
        "share_pct": "15.00",
        "status": "Nominal",
    },
    # Facility 4: Demo Pacific Cleanroom Fab
    {
        "facility_id": "demo-pacific-semicon",
        "slug": "cleanroom-ffu",
        "name": "ISO-4 Cleanroom HVAC & FFUs",
        "primary_meter_code": "DEMO-MTR-401",
        "share_pct": "35.00",
        "status": "Nominal",
    },
    {
        "facility_id": "demo-pacific-semicon",
        "slug": "lithography-bay",
        "name": "EUV & Lithography Bay",
        "primary_meter_code": "DEMO-MTR-402",
        "share_pct": "25.00",
        "status": "Warning",
    },
    {
        "facility_id": "demo-pacific-semicon",
        "slug": "upw-scrubber",
        "name": "Ultrapure Water & Acid Scrubber",
        "primary_meter_code": "DEMO-MTR-403",
        "share_pct": "25.00",
        "status": "Fault",
    },
    {
        "facility_id": "demo-pacific-semicon",
        "slug": "cda-vacuum",
        "name": "Clean Dry Air & Process Vacuum",
        "primary_meter_code": "DEMO-MTR-404",
        "share_pct": "15.00",
        "status": "Nominal",
    },
    # Facility 5: Demo Gulf Process Refinery
    {
        "facility_id": "demo-gulf-petrochem",
        "slug": "hydrocracker-feed",
        "name": "Hydrocracker Charge Pumps",
        "primary_meter_code": "DEMO-MTR-501",
        "share_pct": "30.00",
        "status": "Fault",
    },
    {
        "facility_id": "demo-gulf-petrochem",
        "slug": "cooling-towers",
        "name": "Process Cooling Water Cells",
        "primary_meter_code": "DEMO-MTR-502",
        "share_pct": "30.00",
        "status": "Warning",
    },
    {
        "facility_id": "demo-gulf-petrochem",
        "slug": "distillation-ctrl",
        "name": "Crude Tower Overhead Fin-Fans",
        "primary_meter_code": "DEMO-MTR-503",
        "share_pct": "25.00",
        "status": "Nominal",
    },
    {
        "facility_id": "demo-gulf-petrochem",
        "slug": "tank-farm-transfer",
        "name": "Marine Terminal & Tank Pumps",
        "primary_meter_code": "DEMO-MTR-504",
        "share_pct": "15.00",
        "status": "Nominal",
    },
    # Facility 6: Demo Atlantic Automated DC
    {
        "facility_id": "demo-atlantic-logistics",
        "slug": "high-bay-asrs",
        "name": "High-Bay AS/RS Shuttles",
        "primary_meter_code": "DEMO-MTR-601",
        "share_pct": "35.00",
        "status": "Nominal",
    },
    {
        "facility_id": "demo-atlantic-logistics",
        "slug": "sortation-conveyors",
        "name": "Cross-Belt Sortation Loop",
        "primary_meter_code": "DEMO-MTR-602",
        "share_pct": "25.00",
        "status": "Warning",
    },
    {
        "facility_id": "demo-atlantic-logistics",
        "slug": "fleet-ev-depots",
        "name": "Fleet Yard EV Fast Chargers",
        "primary_meter_code": "DEMO-MTR-603",
        "share_pct": "25.00",
        "status": "Fault",
    },
    {
        "facility_id": "demo-atlantic-logistics",
        "slug": "packaging-hvac",
        "name": "Packaging Floor & Rooftop HVAC",
        "primary_meter_code": "DEMO-MTR-604",
        "share_pct": "15.00",
        "status": "Nominal",
    },
]

DEMO_METERS: list[dict[str, Any]] = [
    # Facility 1 (6 meters)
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
        "zone_slug": "cnc-machining",
        "meter_code": "DEMO-MTR-101C",
        "equipment_name": "CNC Coolant & Filtration Skid",
        "rated_kw": "280.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "168.00",
        "power_factor": "0.940",
        "thd_pct": "2.90",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-20",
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
        "facility_id": "demo-north-assembly",
        "zone_slug": "compressed-air",
        "meter_code": "DEMO-MTR-102C",
        "equipment_name": "Backup Trim Compressor #3",
        "rated_kw": "240.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "154.00",
        "power_factor": "0.865",
        "thd_pct": "5.10",
        "status": "Warning",
        "last_calibrated_at": "2026-10-14",
    },
    # Facility 2 (6 meters)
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
        "zone_slug": "hydraulic-stamping",
        "meter_code": "DEMO-MTR-201C",
        "equipment_name": "Hydraulic Die Preheater",
        "rated_kw": "380.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "245.00",
        "power_factor": "0.825",
        "thd_pct": "6.40",
        "status": "Fault",
        "last_calibrated_at": "2026-09-29",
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
    {
        "facility_id": "demo-foundry-press",
        "zone_slug": "thermal-hvac",
        "meter_code": "DEMO-MTR-202C",
        "equipment_name": "Quench Water Cooling Tower",
        "rated_kw": "320.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "205.00",
        "power_factor": "0.938",
        "thd_pct": "2.70",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-22",
    },
    # Facility 3: Demo Midwest Cold Storage Hub (9 meters)
    {
        "facility_id": "demo-midwest-coldchain",
        "zone_slug": "blast-freezers",
        "meter_code": "DEMO-MTR-301",
        "equipment_name": "Blast Freezer Evap Bank A",
        "rated_kw": "720.00",
        "nominal_interval_seconds": 3600,
        "current_kw": "518.00",
        "power_factor": "0.935",
        "thd_pct": "3.00",
        "status": "Warning",
        "last_calibrated_at": "2026-11-02",
    },
    {
        "facility_id": "demo-midwest-coldchain",
        "zone_slug": "blast-freezers",
        "meter_code": "DEMO-MTR-301B",
        "equipment_name": "Blast Freezer Evap Bank B",
        "rated_kw": "640.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "410.00",
        "power_factor": "0.942",
        "thd_pct": "2.80",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-14",
    },
    {
        "facility_id": "demo-midwest-coldchain",
        "zone_slug": "ammonia-compressors",
        "meter_code": "DEMO-MTR-302",
        "equipment_name": "Ammonia High-Stage Compressor #1",
        "rated_kw": "650.00",
        "nominal_interval_seconds": 3600,
        "current_kw": "485.00",
        "power_factor": "0.830",
        "thd_pct": "6.20",
        "status": "Fault",
        "last_calibrated_at": "2026-10-05",
    },
    {
        "facility_id": "demo-midwest-coldchain",
        "zone_slug": "ammonia-compressors",
        "meter_code": "DEMO-MTR-302B",
        "equipment_name": "Ammonia Booster Compressor #2",
        "rated_kw": "480.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "308.00",
        "power_factor": "0.878",
        "thd_pct": "4.80",
        "status": "Warning",
        "last_calibrated_at": "2026-10-25",
    },
    {
        "facility_id": "demo-midwest-coldchain",
        "zone_slug": "chilled-docks",
        "meter_code": "DEMO-MTR-303",
        "equipment_name": "Dock Doors 1-16 Air Curtains",
        "rated_kw": "420.00",
        "nominal_interval_seconds": 3600,
        "current_kw": "275.00",
        "power_factor": "0.930",
        "thd_pct": "3.10",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-12",
    },
    {
        "facility_id": "demo-midwest-coldchain",
        "zone_slug": "chilled-docks",
        "meter_code": "DEMO-MTR-303B",
        "equipment_name": "Staging Cooler Condenser",
        "rated_kw": "310.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "190.00",
        "power_factor": "0.944",
        "thd_pct": "2.40",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-16",
    },
    {
        "facility_id": "demo-midwest-coldchain",
        "zone_slug": "glycol-defrost",
        "meter_code": "DEMO-MTR-304",
        "equipment_name": "Glycol Heat Exchanger Pump",
        "rated_kw": "260.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "165.00",
        "power_factor": "0.950",
        "thd_pct": "2.20",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-19",
    },
    {
        "facility_id": "demo-midwest-coldchain",
        "zone_slug": "glycol-defrost",
        "meter_code": "DEMO-MTR-304B",
        "equipment_name": "Hot Gas Defrost Heater",
        "rated_kw": "220.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "132.00",
        "power_factor": "0.960",
        "thd_pct": "1.90",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-19",
    },
    {
        "facility_id": "demo-midwest-coldchain",
        "zone_slug": "glycol-defrost",
        "meter_code": "DEMO-MTR-309",
        "equipment_name": "Sub-Zero Wing Aux Subpanel (New)",
        "rated_kw": "180.00",
        "nominal_interval_seconds": 3600,
        "current_kw": "0.00",
        "power_factor": "0.950",
        "thd_pct": "0.00",
        "status": "Nominal",
        "last_calibrated_at": "2026-12-01",
    },
    # Facility 4: Demo Pacific Cleanroom Fab (9 meters)
    {
        "facility_id": "demo-pacific-semicon",
        "zone_slug": "cleanroom-ffu",
        "meter_code": "DEMO-MTR-401",
        "equipment_name": "Make-Up Air Chiller Train #1",
        "rated_kw": "1100.00",
        "nominal_interval_seconds": 3600,
        "current_kw": "760.00",
        "power_factor": "0.952",
        "thd_pct": "2.10",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-21",
    },
    {
        "facility_id": "demo-pacific-semicon",
        "zone_slug": "cleanroom-ffu",
        "meter_code": "DEMO-MTR-401B",
        "equipment_name": "Cleanroom Recirculation AHUs",
        "rated_kw": "820.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "580.00",
        "power_factor": "0.946",
        "thd_pct": "2.40",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-21",
    },
    {
        "facility_id": "demo-pacific-semicon",
        "zone_slug": "lithography-bay",
        "meter_code": "DEMO-MTR-402",
        "equipment_name": "Step-and-Scan Scanner Bus",
        "rated_kw": "950.00",
        "nominal_interval_seconds": 3600,
        "current_kw": "680.00",
        "power_factor": "0.928",
        "thd_pct": "3.30",
        "status": "Warning",
        "last_calibrated_at": "2026-11-04",
    },
    {
        "facility_id": "demo-pacific-semicon",
        "zone_slug": "lithography-bay",
        "meter_code": "DEMO-MTR-402B",
        "equipment_name": "Wafer Track & Bake Array",
        "rated_kw": "540.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "365.00",
        "power_factor": "0.935",
        "thd_pct": "2.90",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-09",
    },
    {
        "facility_id": "demo-pacific-semicon",
        "zone_slug": "upw-scrubber",
        "meter_code": "DEMO-MTR-403",
        "equipment_name": "UPW RO High-Pressure Pump",
        "rated_kw": "760.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "520.00",
        "power_factor": "0.835",
        "thd_pct": "6.10",
        "status": "Fault",
        "last_calibrated_at": "2026-10-12",
    },
    {
        "facility_id": "demo-pacific-semicon",
        "zone_slug": "upw-scrubber",
        "meter_code": "DEMO-MTR-403B",
        "equipment_name": "Exhaust Scrubber Blower Bank",
        "rated_kw": "480.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "335.00",
        "power_factor": "0.918",
        "thd_pct": "3.50",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-08",
    },
    {
        "facility_id": "demo-pacific-semicon",
        "zone_slug": "cda-vacuum",
        "meter_code": "DEMO-MTR-404",
        "equipment_name": "Dry Vacuum Roughing Rack",
        "rated_kw": "520.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "345.00",
        "power_factor": "0.922",
        "thd_pct": "3.20",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-11",
    },
    {
        "facility_id": "demo-pacific-semicon",
        "zone_slug": "cda-vacuum",
        "meter_code": "DEMO-MTR-404B",
        "equipment_name": "CDA Desiccant Tower A",
        "rated_kw": "360.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "224.00",
        "power_factor": "0.880",
        "thd_pct": "4.60",
        "status": "Warning",
        "last_calibrated_at": "2026-10-29",
    },
    {
        "facility_id": "demo-pacific-semicon",
        "zone_slug": "cda-vacuum",
        "meter_code": "DEMO-MTR-404C",
        "equipment_name": "N2 Purge Boost Compressor",
        "rated_kw": "290.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "182.00",
        "power_factor": "0.940",
        "thd_pct": "2.60",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-18",
    },
    # Facility 5: Demo Gulf Process Refinery (9 meters)
    {
        "facility_id": "demo-gulf-petrochem",
        "zone_slug": "hydrocracker-feed",
        "meter_code": "DEMO-MTR-501",
        "equipment_name": "Charge Pump P-101A",
        "rated_kw": "1050.00",
        "nominal_interval_seconds": 3600,
        "current_kw": "785.00",
        "power_factor": "0.818",
        "thd_pct": "6.90",
        "status": "Fault",
        "last_calibrated_at": "2026-10-03",
    },
    {
        "facility_id": "demo-gulf-petrochem",
        "zone_slug": "hydrocracker-feed",
        "meter_code": "DEMO-MTR-501B",
        "equipment_name": "Booster Pump P-102B",
        "rated_kw": "620.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "430.00",
        "power_factor": "0.930",
        "thd_pct": "3.00",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-06",
    },
    {
        "facility_id": "demo-gulf-petrochem",
        "zone_slug": "cooling-towers",
        "meter_code": "DEMO-MTR-502",
        "equipment_name": "Induced Draft Cooling Cell 1-4",
        "rated_kw": "880.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "590.00",
        "power_factor": "0.920",
        "thd_pct": "3.40",
        "status": "Warning",
        "last_calibrated_at": "2026-11-01",
    },
    {
        "facility_id": "demo-gulf-petrochem",
        "zone_slug": "cooling-towers",
        "meter_code": "DEMO-MTR-502B",
        "equipment_name": "Circulating Water Header Pump",
        "rated_kw": "560.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "388.00",
        "power_factor": "0.945",
        "thd_pct": "2.50",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-15",
    },
    {
        "facility_id": "demo-gulf-petrochem",
        "zone_slug": "distillation-ctrl",
        "meter_code": "DEMO-MTR-503",
        "equipment_name": "Overhead Condenser Fin-Fan Array",
        "rated_kw": "740.00",
        "nominal_interval_seconds": 3600,
        "current_kw": "512.00",
        "power_factor": "0.948",
        "thd_pct": "2.40",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-17",
    },
    {
        "facility_id": "demo-gulf-petrochem",
        "zone_slug": "distillation-ctrl",
        "meter_code": "DEMO-MTR-503B",
        "equipment_name": "Reflux Drum Transfer Skid",
        "rated_kw": "410.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "270.00",
        "power_factor": "0.934",
        "thd_pct": "2.90",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-17",
    },
    {
        "facility_id": "demo-gulf-petrochem",
        "zone_slug": "tank-farm-transfer",
        "meter_code": "DEMO-MTR-504",
        "equipment_name": "Product Loading Pump P-401",
        "rated_kw": "500.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "312.00",
        "power_factor": "0.928",
        "thd_pct": "3.10",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-13",
    },
    {
        "facility_id": "demo-gulf-petrochem",
        "zone_slug": "tank-farm-transfer",
        "meter_code": "DEMO-MTR-504B",
        "equipment_name": "Tank Mixer & Trace Heating",
        "rated_kw": "260.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "168.00",
        "power_factor": "0.875",
        "thd_pct": "4.90",
        "status": "Warning",
        "last_calibrated_at": "2026-10-22",
    },
    {
        "facility_id": "demo-gulf-petrochem",
        "zone_slug": "tank-farm-transfer",
        "meter_code": "DEMO-MTR-509",
        "equipment_name": "Flare Gas Recovery Standby Skid",
        "rated_kw": "340.00",
        "nominal_interval_seconds": 3600,
        "current_kw": "0.00",
        "power_factor": "0.950",
        "thd_pct": "0.00",
        "status": "Nominal",
        "last_calibrated_at": "2026-12-01",
    },
    # Facility 6: Demo Atlantic Automated DC (7 meters)
    {
        "facility_id": "demo-atlantic-logistics",
        "zone_slug": "high-bay-asrs",
        "meter_code": "DEMO-MTR-601",
        "equipment_name": "AS/RS Crane & Aisle Drive Bank",
        "rated_kw": "580.00",
        "nominal_interval_seconds": 3600,
        "current_kw": "410.00",
        "power_factor": "0.940",
        "thd_pct": "2.70",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-14",
    },
    {
        "facility_id": "demo-atlantic-logistics",
        "zone_slug": "high-bay-asrs",
        "meter_code": "DEMO-MTR-601B",
        "equipment_name": "Pallet Lift & Vertical Conveyors",
        "rated_kw": "340.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "224.00",
        "power_factor": "0.932",
        "thd_pct": "3.00",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-14",
    },
    {
        "facility_id": "demo-atlantic-logistics",
        "zone_slug": "sortation-conveyors",
        "meter_code": "DEMO-MTR-602",
        "equipment_name": "Main Cross-Belt Sorter Drive",
        "rated_kw": "460.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "325.00",
        "power_factor": "0.872",
        "thd_pct": "5.00",
        "status": "Warning",
        "last_calibrated_at": "2026-10-18",
    },
    {
        "facility_id": "demo-atlantic-logistics",
        "zone_slug": "sortation-conveyors",
        "meter_code": "DEMO-MTR-602B",
        "equipment_name": "Induction & Scanning Lanes",
        "rated_kw": "240.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "152.00",
        "power_factor": "0.936",
        "thd_pct": "2.80",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-12",
    },
    {
        "facility_id": "demo-atlantic-logistics",
        "zone_slug": "fleet-ev-depots",
        "meter_code": "DEMO-MTR-603",
        "equipment_name": "DC Fast Charger Pedestals 1-8",
        "rated_kw": "680.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "445.00",
        "power_factor": "0.840",
        "thd_pct": "5.80",
        "status": "Fault",
        "last_calibrated_at": "2026-10-10",
    },
    {
        "facility_id": "demo-atlantic-logistics",
        "zone_slug": "fleet-ev-depots",
        "meter_code": "DEMO-MTR-603B",
        "equipment_name": "Yard Spotter Level-2 Chargers",
        "rated_kw": "280.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "186.00",
        "power_factor": "0.928",
        "thd_pct": "3.10",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-10",
    },
    {
        "facility_id": "demo-atlantic-logistics",
        "zone_slug": "packaging-hvac",
        "meter_code": "DEMO-MTR-604",
        "equipment_name": "Rooftop RTU Cooling Bank",
        "rated_kw": "360.00",
        "nominal_interval_seconds": 14400,
        "current_kw": "238.00",
        "power_factor": "0.948",
        "thd_pct": "2.30",
        "status": "Nominal",
        "last_calibrated_at": "2026-11-20",
    },
]

_EMPTY_TELEMETRY_METERS: frozenset[str] = frozenset({"DEMO-MTR-309", "DEMO-MTR-509"})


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


def _request_with_retry(
    client: httpx.Client,
    method: str,
    url: str,
    **kwargs: Any,
) -> httpx.Response:
    """Retry transient network/5xx errors without masking 4xx validation or auth errors."""
    last_exc: Exception | None = None
    for attempt in range(4):
        try:
            response = client.request(method, url, **kwargs)
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            last_exc = exc
            if attempt == 3:
                raise
            time.sleep(1.5 * (attempt + 1))
            continue
        if response.status_code in (502, 503, 504) and attempt < 3:
            time.sleep(1.5 * (attempt + 1))
            continue
        return response
    assert last_exc is not None
    raise last_exc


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
            _request_with_retry(client, "GET", path, headers=headers, params=query),
            f"GET {path}",
        )
        batch = data.get("items", [])
        items.extend(batch)
        pages = data.get("pages", 0)
        if page >= pages or not batch:
            break
        page += 1
    return items


def _pick_weekday_spike_map(
    *,
    anchor: datetime,
    tz: ZoneInfo,
    total_hours: int,
    step_hours: int,
    target_bumps: list[float],
    preferred_local_hours: list[int] | None = None,
    min_h: int = 1,
    max_h: int = 18 * 24,
    excluded_hours: set[int] | None = None,
) -> dict[int, float]:
    """Select distinct weekday slots in recent history on distinct local-hour buckets."""
    selected: dict[int, float] = {}
    blocked_h: set[int] = set(excluded_hours or set())
    used_local_hours: set[int] = set()
    used_h: list[int] = []

    for idx, bump in enumerate(target_bumps):
        pref_hr = (
            preferred_local_hours[idx]
            if preferred_local_hours and idx < len(preferred_local_hours)
            else None
        )
        for h in range(min_h, min(max_h, total_hours - 24 * 24)):
            if h % step_hours != 0 or h in blocked_h:
                continue
            ts = anchor - timedelta(hours=h)
            local_dt = ts.astimezone(tz)
            if local_dt.weekday() >= 5:
                continue
            if pref_hr is not None and local_dt.hour != pref_hr:
                continue
            if local_dt.hour in used_local_hours:
                continue
            if any(abs(h - prev_h) < 16 for prev_h in used_h):
                continue
            selected[h] = bump
            used_local_hours.add(local_dt.hour)
            used_h.append(h)
            break
    return selected


def build_demo_readings(
    *,
    meters_by_code: dict[str, dict[str, Any]],
    anchor_utc: datetime,
    primary_hours: int = 65 * 24,
) -> list[dict[str, Any]]:
    """Generate 65-day multi-facility telemetry with spikes, drift, downtime gaps, and insights."""
    anchor = anchor_utc.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    readings: list[dict[str, Any]] = []

    tz_by_facility = {fac["id"]: ZoneInfo(fac["timezone"]) for fac in DEMO_FACILITIES}

    def _emit(
        meter_code: str,
        hours_back: int,
        actual_kw: float,
        pf: float,
        temp_c: float,
        *,
        interval_seconds: int = 3600,
        quality_flag: str = "valid",
        source: str = "meter_feed",
    ) -> None:
        meter = meters_by_code[meter_code]
        ts = anchor - timedelta(hours=hours_back)
        kw = Decimal(f"{actual_kw:.2f}")
        energy = (kw * Decimal(interval_seconds) / Decimal("3600")).quantize(
            Decimal("0.0001"), rounding=ROUND_HALF_UP
        )
        readings.append(
            {
                "meter_id": meter["id"],
                "recorded_at": ts.isoformat(),
                "interval_seconds": interval_seconds,
                "actual_kw": str(kw),
                "energy_kwh": str(energy),
                "power_factor": f"{pf:.3f}",
                "ambient_temp_c": f"{temp_c:.2f}",
                "quality_flag": quality_flag,
                "source": source,
            }
        )

    # Precompute deterministic weekday spike maps for 6 hourly + 7 four-hour new anomaly meters
    # 6 hourly * 5 = 30; 7 4h * 3 = 21; + gradual drift (~4) + legacy (~5) = ~60 total anomalies
    hourly_spike_specs: dict[str, tuple[list[int], list[float]]] = {
        "DEMO-MTR-301": ([14, 16, 9, 19, 11], [0.115, 0.062, 0.049, 0.115, 0.062]),
        "DEMO-MTR-302": ([15, 17, 10, 20, 12], [0.115, 0.062, 0.049, 0.115, 0.049]),
        "DEMO-MTR-401": ([14, 16, 9, 19, 11], [0.115, 0.062, 0.049, 0.115, 0.062]),
        "DEMO-MTR-402": ([15, 17, 10, 20, 12], [0.115, 0.062, 0.049, 0.115, 0.049]),
        "DEMO-MTR-501": ([14, 16, 9, 19, 11], [0.115, 0.062, 0.049, 0.115, 0.062]),
        "DEMO-MTR-601": ([15, 17, 10, 20, 12], [0.115, 0.062, 0.049, 0.115, 0.049]),
    }
    four_hour_spike_specs: dict[str, list[float]] = {
        "DEMO-MTR-102C": [0.115, 0.062, 0.049],
        "DEMO-MTR-201C": [0.115, 0.062, 0.049],
        "DEMO-MTR-202C": [0.115, 0.062, 0.049],
        "DEMO-MTR-403": [0.115, 0.062, 0.049],
        "DEMO-MTR-404": [0.115, 0.062, 0.049],
        "DEMO-MTR-502": [0.115, 0.062, 0.049],
        "DEMO-MTR-603": [0.115, 0.062, 0.049],
    }

    meter_fac_map = {m["facility_id"]: tz_by_facility[m["facility_id"]] for m in DEMO_METERS}
    meter_tz_by_code = {m["meter_code"]: meter_fac_map[m["facility_id"]] for m in DEMO_METERS}

    # Gap-bounded downtime recovery events on 3 meters (skip gap hour, double recovery interval)
    downtime_skips: dict[str, set[int]] = {
        "DEMO-MTR-302": {75},
        "DEMO-MTR-403": {124},
        "DEMO-MTR-502": {152},
    }
    downtime_recoveries: dict[str, dict[int, int]] = {
        "DEMO-MTR-302": {74: 7200},
        "DEMO-MTR-403": {120: 28800},
        "DEMO-MTR-502": {148: 28800},
    }

    spike_maps: dict[str, dict[int, float]] = {}
    for code, (pref_hrs, bumps) in hourly_spike_specs.items():
        excluded = downtime_skips.get(code, set()) | set(downtime_recoveries.get(code, {}).keys())
        spike_maps[code] = _pick_weekday_spike_map(
            anchor=anchor,
            tz=meter_tz_by_code[code],
            total_hours=primary_hours,
            step_hours=1,
            target_bumps=bumps,
            preferred_local_hours=pref_hrs,
            excluded_hours=excluded,
        )
    for code, bumps in four_hour_spike_specs.items():
        excluded = downtime_skips.get(code, set()) | set(downtime_recoveries.get(code, {}).keys())
        spike_maps[code] = _pick_weekday_spike_map(
            anchor=anchor,
            tz=meter_tz_by_code[code],
            total_hours=primary_hours,
            step_hours=4,
            target_bumps=bumps,
            min_h=12,
            excluded_hours=excluded,
        )

    for h in range(primary_hours - 1, -1, -1):
        ts = anchor - timedelta(hours=h)
        jitter_h = math.sin(h * 0.7) * 2.5
        weather_temp = 17.0 + 13.0 * (0.5 + 0.5 * math.sin((h % 24 - 6) * math.pi / 12.0))
        flat_indoor_temp = 21.0 + 0.6 * math.cos(h * 0.23)

        # Local times per facility timezone
        det_local = ts.astimezone(tz_by_facility["demo-north-assembly"])
        pit_local = ts.astimezone(tz_by_facility["demo-foundry-press"])
        chi_local = ts.astimezone(tz_by_facility["demo-midwest-coldchain"])
        sj_local = ts.astimezone(tz_by_facility["demo-pacific-semicon"])
        det_hr, pit_hr = det_local.hour, pit_local.hour
        chi_hr, sj_hr = chi_local.hour, sj_local.hour
        det_wknd = det_local.weekday() >= 5
        pit_wknd = pit_local.weekday() >= 5
        chi_wknd = chi_local.weekday() >= 5
        sj_wknd = sj_local.weekday() >= 5

        def _is_active_shift(hr: int, wknd: bool) -> bool:
            return (6 <= hr < 22) if not wknd else (8 <= hr < 22)

        def _is_peak_window(hr: int, wknd: bool) -> bool:
            return (not wknd) and ((9 <= hr < 12) or (18 <= hr < 22))

        # --- Existing 8 meters on Facilities 1 & 2 (preserve legacy 18d/2d & clean 65d backfill) ---
        cnc_base = 460.0 if 7 <= det_hr < 19 else 160.0
        cnc_kw = cnc_base + jitter_h + (cnc_base * 0.048 if h == 4 else 0.0)
        _emit("DEMO-MTR-101", h, cnc_kw, 0.945, flat_indoor_temp)

        comp_base = 252.0 if 6 <= det_hr < 22 else 234.0
        comp_spike = comp_base * 0.12 if h == 2 else (comp_base * 0.062 if h == 18 else 0.0)
        _emit("DEMO-MTR-102", h, comp_base + jitter_h + comp_spike, 0.825, flat_indoor_temp)

        press_base = 620.0 if _is_peak_window(pit_hr, pit_wknd) else (160.0 if _is_active_shift(pit_hr, pit_wknd) else 100.0)
        press_spike = press_base * 0.062 if h == 6 else (press_base * 0.048 if h == 26 else 0.0)
        _emit("DEMO-MTR-201", h, press_base + jitter_h + press_spike, 0.840, flat_indoor_temp)

        pit_temp = 17.0 + 13.0 * (0.5 + 0.5 * math.sin((pit_hr - 6) * math.pi / 12.0))
        hvac_base = 280.0 + 9.0 * (pit_temp - 17.0)
        hvac_spike = hvac_base * 0.12 if h == 8 else 0.0
        _emit("DEMO-MTR-202", h, hvac_base + (jitter_h * 0.6) + hvac_spike, 0.950, pit_temp)

        jitter_b = math.cos(h * 0.5) * 2.0
        _emit("DEMO-MTR-101B", h, (380.0 if 7 <= det_hr < 19 else 135.0) + jitter_b, 0.932, flat_indoor_temp)
        _emit("DEMO-MTR-102B", h, (190.0 if _is_active_shift(det_hr, det_wknd) else 65.0) + jitter_b, 0.915, flat_indoor_temp)
        _emit("DEMO-MTR-201B", h, (310.0 if 8 <= pit_hr < 20 else 105.0) + jitter_b, 0.925, flat_indoor_temp)
        _emit("DEMO-MTR-202B", h, (250.0 if _is_active_shift(pit_hr, pit_wknd) else 85.0) + jitter_b, 0.940, flat_indoor_temp)

        # --- New Hourly Primary Meters (8 meters across Facilities 3-6) ---
        chi_temp = 15.0 + 12.0 * (0.5 + 0.5 * math.sin((chi_hr - 6) * math.pi / 12.0))
        sj_temp = 16.0 + 11.0 * (0.5 + 0.5 * math.sin((sj_hr - 6) * math.pi / 12.0))

        # DEMO-MTR-301 (Hourly: off-peak baseload + thermal correlation + 6 spikes)
        b301 = (375.0 if chi_wknd else 415.0) + 8.5 * (chi_temp - 15.0)
        s301 = b301 * spike_maps["DEMO-MTR-301"].get(h, 0.0)
        _emit("DEMO-MTR-301", h, b301 + (jitter_h * 0.6) + s301, 0.935, chi_temp)

        # DEMO-MTR-302 (Hourly: low PF 0.830 + off-peak baseload + gap_bounded downtime + 6 spikes)
        if h not in downtime_skips["DEMO-MTR-302"]:
            iv = downtime_recoveries["DEMO-MTR-302"].get(h, 3600)
            qf = "gap_bounded" if iv != 3600 else "valid"
            b302 = 385.0 if 6 <= chi_hr < 22 else 360.0
            if chi_wknd:
                b302 *= 0.88
            s302 = b302 * spike_maps["DEMO-MTR-302"].get(h, 0.0)
            _emit(
                "DEMO-MTR-302",
                h,
                b302 + jitter_h + s302,
                0.830,
                flat_indoor_temp,
                interval_seconds=iv,
                quality_flag=qf,
            )

        # DEMO-MTR-303 (Hourly: peak load shift on chilled docks)
        b303 = (310.0 if _is_peak_window(chi_hr, chi_wknd) else (105.0 if _is_active_shift(chi_hr, chi_wknd) else 40.0)) + jitter_b
        _emit("DEMO-MTR-303", h, b303, 0.930, flat_indoor_temp)

        # DEMO-MTR-401 (Hourly: thermal correlated cleanroom chiller + 6 spikes)
        b401 = 440.0 + 18.0 * (sj_temp - 16.0) if _is_active_shift(sj_hr, sj_wknd) else 190.0 + 4.0 * (sj_temp - 16.0)
        s401 = b401 * spike_maps["DEMO-MTR-401"].get(h, 0.0)
        _emit("DEMO-MTR-401", h, b401 + (jitter_h * 0.6) + s401, 0.952, sj_temp)

        # DEMO-MTR-402 (Hourly: EUV lithography peak-heavy + 6 spikes)
        b402 = 720.0 if _is_peak_window(sj_hr, sj_wknd) else (240.0 if _is_active_shift(sj_hr, sj_wknd) else 90.0)
        s402 = b402 * spike_maps["DEMO-MTR-402"].get(h, 0.0)
        _emit("DEMO-MTR-402", h, b402 + jitter_h + s402, 0.928, flat_indoor_temp)

        # DEMO-MTR-501 (Hourly: refinery charge pump, low PF 0.818 + off-peak baseload + 6 spikes)
        b501 = 760.0 if _is_active_shift(chi_hr, chi_wknd) else 720.0
        s501 = b501 * spike_maps["DEMO-MTR-501"].get(h, 0.0)
        _emit("DEMO-MTR-501", h, b501 + jitter_h + s501, 0.818, flat_indoor_temp)

        # DEMO-MTR-503 (Hourly: overhead condenser thermal correlated)
        b503 = 360.0 + 13.0 * (chi_temp - 15.0) if _is_active_shift(chi_hr, chi_wknd) else 155.0 + 4.0 * (chi_temp - 15.0)
        _emit("DEMO-MTR-503", h, b503 + (jitter_h * 0.5), 0.948, chi_temp)

        # DEMO-MTR-601 (Hourly: AS/RS peak load shift + 6 spikes)
        b601 = 440.0 if _is_peak_window(pit_hr, pit_wknd) else (130.0 if _is_active_shift(pit_hr, pit_wknd) else 48.0)
        s601 = b601 * spike_maps["DEMO-MTR-601"].get(h, 0.0)
        _emit("DEMO-MTR-601", h, b601 + jitter_h + s601, 0.940, flat_indoor_temp)

        # --- New 4-Hour Meters (h % 4 == 0 -> 28 meters across all 6 facilities) ---
        if h % 4 == 0:
            j4 = math.sin(h * 0.35) * 1.5
            # Facility 1 new 4h meters
            b101c = 175.0 if _is_active_shift(det_hr, det_wknd) else 65.0
            _emit("DEMO-MTR-101C", h, b101c + j4, 0.940, flat_indoor_temp, interval_seconds=14400)

            b102c = 165.0 if _is_active_shift(det_hr, det_wknd) else 60.0
            s102c = b102c * spike_maps["DEMO-MTR-102C"].get(h, 0.0)
            _emit("DEMO-MTR-102C", h, b102c + j4 + s102c, 0.865, flat_indoor_temp, interval_seconds=14400)

            # Facility 2 new 4h meters
            b201c = 250.0 if _is_active_shift(pit_hr, pit_wknd) else 235.0
            s201c = b201c * spike_maps["DEMO-MTR-201C"].get(h, 0.0)
            _emit("DEMO-MTR-201C", h, b201c + j4 + s201c, 0.825, flat_indoor_temp, interval_seconds=14400)

            b202c = 140.0 + 7.5 * (pit_temp - 17.0) if _is_active_shift(pit_hr, pit_wknd) else 60.0 + 2.0 * (pit_temp - 17.0)
            s202c = b202c * spike_maps["DEMO-MTR-202C"].get(h, 0.0)
            _emit("DEMO-MTR-202C", h, b202c + j4 + s202c, 0.938, pit_temp, interval_seconds=14400)

            # Facility 3 new 4h meters
            _emit(
                "DEMO-MTR-301B",
                h,
                (410.0 if _is_active_shift(chi_hr, chi_wknd) else 155.0) + j4,
                0.942,
                flat_indoor_temp,
                interval_seconds=14400,
            )
            _emit(
                "DEMO-MTR-302B",
                h,
                (305.0 if _is_active_shift(chi_hr, chi_wknd) else 115.0) + j4,
                0.878,
                flat_indoor_temp,
                interval_seconds=14400,
            )
            _emit(
                "DEMO-MTR-303B",
                h,
                (192.0 if _is_active_shift(chi_hr, chi_wknd) else 72.0) + j4,
                0.944,
                flat_indoor_temp,
                interval_seconds=14400,
            )
            _emit(
                "DEMO-MTR-304",
                h,
                (165.0 if _is_active_shift(chi_hr, chi_wknd) else 60.0) + j4,
                0.950,
                flat_indoor_temp,
                interval_seconds=14400,
            )
            _emit(
                "DEMO-MTR-304B",
                h,
                (138.0 if _is_active_shift(chi_hr, chi_wknd) else 48.0) + j4,
                0.960,
                flat_indoor_temp,
                interval_seconds=14400,
            )

            # Facility 4 new 4h meters
            _emit("DEMO-MTR-401B", h, (565.0 if _is_active_shift(sj_hr, sj_wknd) else 520.0) + j4, 0.946, flat_indoor_temp, interval_seconds=14400)
            _emit(
                "DEMO-MTR-402B",
                h,
                (370.0 if _is_active_shift(sj_hr, sj_wknd) else 135.0) + j4,
                0.935,
                flat_indoor_temp,
                interval_seconds=14400,
            )
            if h not in downtime_skips["DEMO-MTR-403"]:
                iv403 = downtime_recoveries["DEMO-MTR-403"].get(h, 14400)
                qf403 = "gap_bounded" if iv403 != 14400 else "valid"
                b403 = 505.0 if _is_active_shift(sj_hr, sj_wknd) else 190.0
                s403 = b403 * spike_maps["DEMO-MTR-403"].get(h, 0.0)
                _emit(
                    "DEMO-MTR-403",
                    h,
                    b403 + j4 + s403,
                    0.835,
                    flat_indoor_temp,
                    interval_seconds=iv403,
                    quality_flag=qf403,
                )
            _emit("DEMO-MTR-403B", h, (330.0 if _is_active_shift(sj_hr, sj_wknd) else 125.0) + j4, 0.918, flat_indoor_temp, interval_seconds=14400)
            b404 = 340.0 if _is_active_shift(sj_hr, sj_wknd) else 130.0
            s404 = b404 * spike_maps["DEMO-MTR-404"].get(h, 0.0)
            _emit("DEMO-MTR-404", h, b404 + j4 + s404, 0.922, flat_indoor_temp, interval_seconds=14400)
            _emit("DEMO-MTR-404B", h, (220.0 if _is_active_shift(sj_hr, sj_wknd) else 85.0) + j4, 0.912, flat_indoor_temp, interval_seconds=14400)
            _emit("DEMO-MTR-404C", h, (184.0 if _is_active_shift(sj_hr, sj_wknd) else 70.0) + j4, 0.940, flat_indoor_temp, interval_seconds=14400)

            # Facility 5 new 4h meters
            _emit("DEMO-MTR-501B", h, (425.0 if _is_active_shift(chi_hr, chi_wknd) else 160.0) + j4, 0.930, flat_indoor_temp, interval_seconds=14400)
            if h not in downtime_skips["DEMO-MTR-502"]:
                iv502 = downtime_recoveries["DEMO-MTR-502"].get(h, 14400)
                qf502 = "gap_bounded" if iv502 != 14400 else "valid"
                b502 = 430.0 + 13.0 * (chi_temp - 15.0) if _is_active_shift(chi_hr, chi_wknd) else 170.0 + 3.0 * (chi_temp - 15.0)
                s502 = b502 * spike_maps["DEMO-MTR-502"].get(h, 0.0)
                _emit(
                    "DEMO-MTR-502",
                    h,
                    b502 + j4 + s502,
                    0.920,
                    chi_temp,
                    interval_seconds=iv502,
                    quality_flag=qf502,
                )
            _emit("DEMO-MTR-502B", h, (385.0 if _is_active_shift(chi_hr, chi_wknd) else 145.0) + j4, 0.945, flat_indoor_temp, interval_seconds=14400)
            _emit("DEMO-MTR-503B", h, (268.0 if _is_active_shift(chi_hr, chi_wknd) else 100.0) + j4, 0.934, flat_indoor_temp, interval_seconds=14400)
            _emit(
                "DEMO-MTR-504",
                h,
                (315.0 if _is_active_shift(chi_hr, chi_wknd) else 115.0) + j4,
                0.928,
                flat_indoor_temp,
                interval_seconds=14400,
            )
            _emit("DEMO-MTR-504B", h, (165.0 if _is_active_shift(chi_hr, chi_wknd) else 65.0) + j4, 0.875, flat_indoor_temp, interval_seconds=14400)

            # Facility 6 new 4h meters
            _emit("DEMO-MTR-601B", h, (226.0 if _is_active_shift(pit_hr, pit_wknd) else 84.0) + j4, 0.932, flat_indoor_temp, interval_seconds=14400)
            drift_602 = min(18.0, max(0.0, (32 - h) * 0.65)) if h < 32 else 0.0
            b602 = (305.0 if _is_active_shift(pit_hr, pit_wknd) else 112.0) + drift_602
            _emit("DEMO-MTR-602", h, b602 + j4, 0.872, flat_indoor_temp, interval_seconds=14400)
            _emit("DEMO-MTR-602B", h, (152.0 if _is_active_shift(pit_hr, pit_wknd) else 56.0) + j4, 0.936, flat_indoor_temp, interval_seconds=14400)
            b603 = 445.0 if _is_active_shift(pit_hr, pit_wknd) else 160.0
            s603 = b603 * spike_maps["DEMO-MTR-603"].get(h, 0.0)
            _emit("DEMO-MTR-603", h, b603 + j4 + s603, 0.840, flat_indoor_temp, interval_seconds=14400)
            _emit("DEMO-MTR-603B", h, (186.0 if _is_active_shift(pit_hr, pit_wknd) else 68.0) + j4, 0.928, flat_indoor_temp, interval_seconds=14400)
            _emit("DEMO-MTR-604", h, (145.0 + 8.5 * (pit_temp - 17.0) if _is_active_shift(pit_hr, pit_wknd) else 60.0 + 2.0 * (pit_temp - 17.0)) + j4, 0.948, pit_temp, interval_seconds=14400)

    return readings


def _resolve_idempotent_anchor(
    client: httpx.Client,
    headers: dict[str, str],
    explicit_anchor: datetime | None,
) -> datetime:
    """Align re-runs on already-seeded DBs to existing hourly boundaries to prevent overlaps."""
    if explicit_anchor is not None:
        return explicit_anchor.astimezone(UTC).replace(minute=0, second=0, microsecond=0)

    resp = _request_with_retry(
        client,
        "GET",
        "/analytics/summary",
        headers=headers,
        params={"facility_id": "demo-north-assembly", "time_window": "7d"},
    )
    if resp.status_code == 200:
        latest_raw = resp.json().get("latest_recorded_at")
        if isinstance(latest_raw, str) and latest_raw:
            parsed = datetime.fromisoformat(latest_raw.replace("Z", "+00:00")).astimezone(UTC)
            return parsed.replace(minute=0, second=0, microsecond=0)

    return (datetime.now(UTC) - timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)


def run_seed(
    *,
    client: httpx.Client,
    email: str,
    password: str,
    anchor_utc: datetime | None = None,
    primary_hours: int = 65 * 24,
) -> SeedSummary:
    login_data = _raise_for_status(
        _request_with_retry(
            client, "POST", "/auth/login", json={"email": email.strip(), "password": password}
        ),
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
                _request_with_retry(client, "POST", "/facilities", headers=headers, json=spec),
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
                _request_with_retry(client, "POST", "/zones", headers=headers, json=spec),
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
                _request_with_retry(client, "POST", "/meters", headers=headers, json=payload),
                f"POST /meters ({spec['meter_code']})",
            )
            meters_by_code[created["meter_code"]] = created
            meters_created += 1

    resolved_anchor = _resolve_idempotent_anchor(client, headers, anchor_utc)
    readings = build_demo_readings(
        meters_by_code=meters_by_code,
        anchor_utc=resolved_anchor,
        primary_hours=primary_hours,
    )

    inserted_total = 0
    duplicates_total = 0
    chunk_size = 1000
    for idx in range(0, len(readings), chunk_size):
        chunk = readings[idx : idx + chunk_size]
        summary = _raise_for_status(
            _request_with_retry(
                client,
                "POST",
                "/telemetry/readings/bulk",
                headers=headers,
                json={"atomic": False, "readings": chunk},
            ),
            "POST /telemetry/readings/bulk",
        )
        inserted_total += int(summary.get("inserted_count", 0))
        duplicates_total += int(summary.get("duplicate_count", 0))

    processed_total = 0
    for fac in DEMO_FACILITIES:
        cursor: dict[str, Any] | None = None
        for _ in range(30):
            body: dict[str, Any] = {
                "facility_id": fac["id"],
                "max_readings": 2000,
                "include_insights": True,
            }
            if cursor is not None:
                body["cursor"] = cursor
            proc = _raise_for_status(
                _request_with_retry(
                    client, "POST", "/analytics/process", headers=headers, json=body
                ),
                f"POST /analytics/process ({fac['id']})",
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

    # Preserve newest Open alerts per facility while populating 24 incident transitions (8/8/8)
    newest_open_ids_by_fac: dict[str, str] = {}
    for anom in reversed(all_anomalies):
        if anom["status"] == "Open" and anom["facility_id"] not in newest_open_ids_by_fac:
            newest_open_ids_by_fac[anom["facility_id"]] = anom["id"]
    protected_open_ids = set(newest_open_ids_by_fac.values())

    ack_count = sum(1 for a in all_anomalies if a["status"] == "Acknowledged")
    assigned_count = sum(1 for a in all_anomalies if a["status"] == "Assigned")
    resolved_count = sum(1 for a in all_anomalies if a["status"] == "Resolved")

    open_candidates = [
        a for a in all_anomalies if a["status"] == "Open" and a["id"] not in protected_open_ids
    ]
    anomalies_transitioned = 0
    idx_cand = 0

    while resolved_count < 8 and idx_cand < len(open_candidates):
        target = open_candidates[idx_cand]
        idx_cand += 1
        _raise_for_status(
            _request_with_retry(
                client,
                "POST",
                f"/anomalies/{target['id']}/acknowledge",
                headers=headers,
                json={"note": "Acknowledged during plant reliability shift handover."},
            ),
            f"POST /anomalies/{target['id']}/acknowledge",
        )
        if resolved_count % 2 == 0:
            _raise_for_status(
                _request_with_retry(
                    client,
                    "POST",
                    f"/anomalies/{target['id']}/investigate",
                    headers=headers,
                    json={"note": "Dispatched electrical diagnostics crew for load trace check."},
                ),
                f"POST /anomalies/{target['id']}/investigate",
            )
        _raise_for_status(
            _request_with_retry(
                client,
                "POST",
                f"/anomalies/{target['id']}/resolve",
                headers=headers,
                json={"note": "Rebalanced harmonic filter bank and verified nominal load recovery."},
            ),
            f"POST /anomalies/{target['id']}/resolve",
        )
        resolved_count += 1
        anomalies_transitioned += 1

    while assigned_count < 8 and idx_cand < len(open_candidates):
        target = open_candidates[idx_cand]
        idx_cand += 1
        _raise_for_status(
            _request_with_retry(
                client,
                "POST",
                f"/anomalies/{target['id']}/acknowledge",
                headers=headers,
                json={"note": "Acknowledged load excursion and queued field inspection."},
            ),
            f"POST /anomalies/{target['id']}/acknowledge",
        )
        _raise_for_status(
            _request_with_retry(
                client,
                "POST",
                f"/anomalies/{target['id']}/investigate",
                headers=headers,
                json={"note": "Assigned to reliability engineering for root-cause thermal inspection."},
            ),
            f"POST /anomalies/{target['id']}/investigate",
        )
        assigned_count += 1
        anomalies_transitioned += 1

    while ack_count < 8 and idx_cand < len(open_candidates):
        target = open_candidates[idx_cand]
        idx_cand += 1
        _raise_for_status(
            _request_with_retry(
                client,
                "POST",
                f"/anomalies/{target['id']}/acknowledge",
                headers=headers,
                json={"note": "Acknowledged during automated tariff and baseline review."},
            ),
            f"POST /anomalies/{target['id']}/acknowledge",
        )
        ack_count += 1
        anomalies_transitioned += 1

    all_insights: list[dict[str, Any]] = []
    for fac in DEMO_FACILITIES:
        all_insights.extend(
            _paginate_all(client, headers, "/insights", {"facility_id": fac["id"]})
        )
    all_insights.sort(key=lambda i: (i["facility_id"], i["rule_code"], i["id"]))

    insights_transitioned = 0
    in_progress_count = sum(1 for i in all_insights if i["status"] == "In Progress")
    implemented_count = sum(1 for i in all_insights if i["status"] == "Implemented")
    recommended = [i for i in all_insights if i["status"] == "Recommended"]

    for target_status, needed, note in [
        ("In Progress", max(0, 4 - in_progress_count), "Scheduled maintenance window for optimization."),
        ("Implemented", max(0, 4 - implemented_count), "Verified implementation during commissioning."),
    ]:
        for _ in range(needed):
            if len(recommended) <= 1:
                break
            target = recommended.pop(0)
            resp = _request_with_retry(
                client,
                "PATCH",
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
    parser.add_argument(
        "--from-env",
        action="store_true",
        help="Read ENERGYGRID_ADMIN_EMAIL and ENERGYGRID_ADMIN_PASSWORD from env",
    )
    args = parser.parse_args(argv)

    if not args.from_env:
        print("Error: --from-env is required so credentials are never passed on CLI.", file=sys.stderr)
        return 1

    email = os.getenv("ENERGYGRID_ADMIN_EMAIL", "").strip()
    password = os.getenv("ENERGYGRID_ADMIN_PASSWORD", "")
    if not email or not password:
        print("Error: ENERGYGRID_ADMIN_EMAIL and ENERGYGRID_ADMIN_PASSWORD must be set.", file=sys.stderr)
        return 1

    with httpx.Client(base_url=args.api_base.rstrip("/"), timeout=180.0) as client:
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
