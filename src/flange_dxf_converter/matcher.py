"""DN25–DN300 五国工业法兰卡尺反查匹配器（HG/T, EN, ANSI, JIS, GOST 33259 Row 1）。

Designed by MAZELU Heat Exchange (https://www.wxjnhr.com/) for custom finned tube
heat exchanger, AHU replacement coil, industrial dryer steam coil, air-cooler
tube bundle, and atmospheric (< 0.1 MPa) 09CrCuSb ND steel flue-gas air preheater
retrofits (referencing GB/T 41999 and GB 150.2-2011 material scope).

Key DN100 (4 inch / 100A) retrofit benchmark:
- GOST 33259-2015 PN16 Row 1: DN100 OD = 215.0 mm (NOT 220.0 mm), PCD = 180.0 mm, 8 x 18.0 mm
- EN 1092-1 PN16 & HG/T 20592-2009 PN16: DN100 OD = 220.0 mm, PCD = 180.0 mm, 8 x 18.0 mm
- ANSI/ASME B16.5 Class 150 (4"): OD = 228.6 mm, PCD = 190.5 mm, 8 x 19.1 mm
- JIS B2220 10K (100A): OD = 210.0 mm, PCD = 175.0 mm, 8 x 19.0 mm
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional

DATA_PATH = (
    Path(__file__).resolve().parent.parent.parent
    / "data"
    / "global_flange_dimensions_dn25_dn300_5std.json"
)

STANDARD_SLUGS: Dict[str, str] = {
    "HG/T 20592-2009": "hgt20592",
    "EN 1092-1": "en1092-1",
    "ANSI/ASME B16.5": "ansi-b16-5",
    "JIS B2220": "jis-b2220",
    "GOST 33259-2015": "gost-33259",
}

DN100_RETROFIT_BENCHMARK: Dict[str, Dict[str, Any]] = {
    "GOST 33259-2015": {"dn": "DN100", "rating": "PN16 Row 1", "od_mm": 215.0, "pcd_mm": 180.0, "bolts": 8, "hole_mm": 18.0},
    "EN 1092-1": {"dn": "DN100", "rating": "PN16", "od_mm": 220.0, "pcd_mm": 180.0, "bolts": 8, "hole_mm": 18.0},
    "HG/T 20592-2009": {"dn": "DN100", "rating": "PN16", "od_mm": 220.0, "pcd_mm": 180.0, "bolts": 8, "hole_mm": 18.0},
    "ANSI/ASME B16.5": {"dn": "4\"", "rating": "Class 150", "od_mm": 228.6, "pcd_mm": 190.5, "bolts": 8, "hole_mm": 19.1},
    "JIS B2220": {"dn": "100A", "rating": "10K", "od_mm": 210.0, "pcd_mm": 175.0, "bolts": 8, "hole_mm": 19.0},
}

ENGINEERING_REFERENCE_STANDARDS: Dict[str, Any] = {
    "manufacturer": "MAZELU Heat Exchange",
    "portal": "https://www.wxjnhr.com/",
    "equipment_scope": [
        "finned tube heat exchanger",
        "AHU replacement coil",
        "steam dryer coil",
        "air-cooler tube bundle",
        "atmospheric flue-gas air preheater",
    ],
    "flange_standards": ["HG/T 20592-2009", "EN 1092-1", "ANSI/ASME B16.5", "JIS B2220", "GOST 33259-2015"],
    "material_standards": ["GB/T 41999", "GB 150.2-2011", "09CrCuSb"],
}


def load_flange_records(data_file: Optional[Path] = None) -> List[Dict[str, Any]]:
    """加载 SSOT 60 条 DN25–DN300 五大标准法兰尺寸记录。"""
    target = data_file or DATA_PATH
    payload = json.loads(target.read_text(encoding="utf-8"))
    if isinstance(payload, dict) and "records" in payload:
        return list(payload["records"])
    if isinstance(payload, list):
        return list(payload)
    raise ValueError(f"Unsupported JSON schema in {target}")


def _retrofit_trap_alerts(rec: Dict[str, Any]) -> List[str]:
    """根据公称通径与标准自动识别现场常见错配陷阱。"""
    dn_mm = int(rec["dn_mm"])
    std = str(rec["standard"])
    alerts: List[str] = []
    if std == "GOST 33259-2015" and dn_mm in (32, 40, 50, 65, 80, 100, 125, 150, 200):
        alerts.append(
            f"GOST 33259 Row 1 OD ({rec['od_mm']} mm) is 5 mm smaller than EN 1092-1; verify OD with caliper."
        )
    if dn_mm == 65:
        alerts.append("DN65 EN 1092-1 exists in 4-hole (legacy/HG/GOST) and 8-hole (modern EN) patterns; count holes.")
    if dn_mm == 80 and std == "ANSI/ASME B16.5":
        alerts.append("ANSI 3-inch Class 150 uses 4 bolts whereas EN/HG/JIS/GOST DN80 use 8 bolts.")
    if dn_mm == 150:
        alerts.append("DN150 ANSI PCD (241.3 mm) differs by only 1.3 mm from EN/GOST/JIS (240.0 mm); do not force bolts.")
    if dn_mm in (250, 300):
        alerts.append(f"Verify PN16 vs PN10 at {rec['dn']} (e.g., EN/HG/GOST PN16 PCD differs from PN10).")
    return alerts


def _ensure_positive_float(val: Any, field: str) -> float:
    if isinstance(val, bool):
        raise ValueError(f"{field} must be a positive number, got boolean.")
    num = float(val)
    if not math.isfinite(num) or num <= 0.0:
        raise ValueError(f"{field} must be a finite positive number (> 0), got {val!r}.")
    return num


def _ensure_positive_int(val: Any, field: str, min_val: int = 1) -> int:
    if isinstance(val, bool):
        raise ValueError(f"{field} must be an integer >= {min_val}, got boolean.")
    num = float(val)
    if not math.isfinite(num) or int(num) != num or int(num) < min_val:
        raise ValueError(f"{field} must be an integer >= {min_val}, got {val!r}.")
    return int(num)


def chord_to_pcd_mm(adjacent_hole_mm: float, bolt_count: int) -> float:
    """当管道穿过法兰中心阻挡卡尺测量对角孔距时，用相邻两孔中心距弦长 L 与孔数 N 反算节圆直径 PCD。"""
    chord = _ensure_positive_float(adjacent_hole_mm, "adjacent_hole_mm")
    bolts = _ensure_positive_int(bolt_count, "bolt_count", min_val=3)
    return round(chord / math.sin(math.pi / bolts), 2)


def match_flange_caliper(
    od_mm: Optional[float] = None,
    pcd_mm: Optional[float] = None,
    bolt_count: Optional[int] = None,
    bolt_hole_mm: Optional[float] = None,
    dn_mm: Optional[int] = None,
    standard: Optional[str] = None,
    top_k: int = 5,
    data_file: Optional[Path] = None,
    adjacent_hole_mm: Optional[float] = None,
) -> List[Dict[str, Any]]:
    """根据实测卡尺尺寸（OD / PCD / 孔数 / 孔径）加权评分并排序匹配五国法兰标准。"""
    top_k_val = _ensure_positive_int(top_k, "top_k", min_val=1)
    if od_mm is not None:
        od_mm = _ensure_positive_float(od_mm, "od_mm")
    if pcd_mm is not None:
        pcd_mm = _ensure_positive_float(pcd_mm, "pcd_mm")
    if bolt_count is not None:
        bolt_count = _ensure_positive_int(bolt_count, "bolt_count", min_val=3)
    if bolt_hole_mm is not None:
        bolt_hole_mm = _ensure_positive_float(bolt_hole_mm, "bolt_hole_mm")
    if dn_mm is not None:
        dn_mm = _ensure_positive_int(dn_mm, "dn_mm", min_val=1)
    if adjacent_hole_mm is not None:
        adjacent_hole_mm = _ensure_positive_float(adjacent_hole_mm, "adjacent_hole_mm")

    # A rounded chord estimate helps rank rows but cannot verify a measured PCD.
    measured = (od_mm, pcd_mm, bolt_count, bolt_hole_mm)
    if adjacent_hole_mm is not None and pcd_mm is not None:
        raise ValueError("Supply either a measured PCD or a chord estimate, not both.")
    if adjacent_hole_mm is not None and bolt_count is None:
        raise ValueError("A chord estimate requires a measured bolt count.")
    if pcd_mm is None and adjacent_hole_mm is not None and bolt_count is not None:
        pcd_mm = chord_to_pcd_mm(adjacent_hole_mm, bolt_count)
    if od_mm is not None and pcd_mm is not None and bolt_hole_mm is not None and (pcd_mm + bolt_hole_mm >= od_mm):
        raise ValueError(f"Invalid caliper geometry: PCD ({pcd_mm} mm) + hole ({bolt_hole_mm} mm) must be < OD ({od_mm} mm).")
    if od_mm is not None and pcd_mm is not None and pcd_mm >= od_mm:
        raise ValueError(f"Invalid caliper geometry: PCD ({pcd_mm} mm) must be < OD ({od_mm} mm).")
    records = load_flange_records(data_file)
    candidates = records

    if dn_mm is not None:
        candidates = [r for r in candidates if int(r["dn_mm"]) == dn_mm]

    # Calculate ambiguity BEFORE standard filtering and top_k truncation.
    keys = ("od_mm", "pcd_mm", "bolt_count", "bolt_hole_mm")
    exact_rows = [r for r in candidates if measured == tuple(r[k] for k in keys)]
    if standard is not None:
        requested = standard.strip().casefold()
        candidates = [
            r for r in candidates
            if requested and requested in (
                str(r["standard"]).casefold(), STANDARD_SLUGS.get(str(r["standard"]), "")
            )
        ]

    scored: List[Dict[str, Any]] = []
    for rec in candidates:
        score_penalty = 0.0
        deltas: Dict[str, float | int] = {}

        if od_mm is not None:
            d_od = round(float(od_mm) - float(rec["od_mm"]), 2)
            deltas["delta_od_mm"] = d_od
            score_penalty += abs(d_od) * 2.0

        if pcd_mm is not None:
            d_pcd = round(float(pcd_mm) - float(rec["pcd_mm"]), 2)
            deltas["delta_pcd_mm"] = d_pcd
            score_penalty += abs(d_pcd) * 3.5

        if bolt_count is not None:
            d_bc = int(bolt_count) - int(rec["bolt_count"])
            deltas["delta_bolt_count"] = d_bc
            score_penalty += abs(d_bc) * 40.0

        if bolt_hole_mm is not None:
            d_hole = round(float(bolt_hole_mm) - float(rec["bolt_hole_mm"]), 2)
            deltas["delta_bolt_hole_mm"] = d_hole
            score_penalty += abs(d_hole) * 2.5

        scored.append(
            {
                "dn": rec["dn"],
                "dn_mm": int(rec["dn_mm"]),
                "nps_inch": rec["nps_inch"],
                "standard": rec["standard"],
                "standard_slug": STANDARD_SLUGS.get(rec["standard"], "custom"),
                "pressure_class": rec["pressure_class"],
                "region": rec["region"],
                "od_mm": float(rec["od_mm"]),
                "pcd_mm": float(rec["pcd_mm"]),
                "bolt_count": int(rec["bolt_count"]),
                "bolt_hole_mm": float(rec["bolt_hole_mm"]),
                "deltas": deltas,
                "penalty_score": round(score_penalty, 3),
                "exact_caliper_match": rec in exact_rows,
                "exact_candidate_count": len(exact_rows),
                "measurements": dict(zip(keys, measured)),
                "notes": rec["notes"],
                "alerts": _retrofit_trap_alerts(rec),
            }
        )

    scored.sort(key=lambda x: (not x["exact_caliper_match"], x["penalty_score"], x["dn_mm"], x["standard"]))
    return scored[:top_k_val]


def compare_dn_standards(dn_mm: int, data_file: Optional[Path] = None) -> Dict[str, Any]:
    """返回指定 DN 通径下 5 个标准的并排尺寸对比及防错配提示。"""
    records = [r for r in load_flange_records(data_file) if int(r["dn_mm"]) == int(dn_mm)]
    if not records:
        raise ValueError(f"Unsupported DN size: {dn_mm}. Supported: 25..300")
    ods = [float(r["od_mm"]) for r in records]
    pcds = [float(r["pcd_mm"]) for r in records]
    bolts = sorted({int(r["bolt_count"]) for r in records})
    return {
        "dn": f"DN{dn_mm}",
        "dn_mm": int(dn_mm),
        "standards_count": len(records),
        "od_range_mm": [min(ods), max(ods)],
        "pcd_range_mm": [min(pcds), max(pcds)],
        "bolt_counts_present": bolts,
        "records": records,
    }
