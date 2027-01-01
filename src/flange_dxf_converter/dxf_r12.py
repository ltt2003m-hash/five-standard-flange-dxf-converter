"""纯 Python AutoCAD R12 (AC1009) ASCII DXF 2D 工程图生成器与语法校验器。

Targets custom finned tube heat exchanger, AHU replacement coil, and atmospheric
(< 0.1 MPa) 09CrCuSb flue-gas preheater nozzle retrofits across GOST 33259-2015
(DN100 OD = 215.0 mm), EN 1092-1 (DN100 OD = 220.0 mm), HG/T 20592-2009,
ANSI/ASME B16.5, and JIS B2220 (material background: GB/T 41999, GB 150.2-2011).

严格遵循 R12 AC1009 兼容规范：
- 仅包含 $ACADVER=AC1009、$MEASUREMENT=1 (公制)、$LUNITS=2 (十进制)、$EXTMIN/$EXTMAX；
- 绝不输出 R2000+ $INSUNITS 或 100 AcDb... 子类标记；
- 空 BLOCKS 段严格输出 0/SECTION/2/BLOCKS/0/ENDSEC（绝不输出孤立 ENDBLK）；
- 仅输出外径和螺栓孔，图中文字以 ASCII 和 DXF Unicode 转义保存。
"""

from __future__ import annotations

import math
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .matcher import STANDARD_SLUGS, load_flange_records


def standard_slug(standard_name: str) -> str:
    """将标准名称映射为稳定的 URL/文件名后缀。"""
    if standard_name in STANDARD_SLUGS:
        return STANDARD_SLUGS[standard_name]
    return re.sub(r"[^a-z0-9]+", "-", standard_name.lower()).strip("-")


def _fmt(val: float) -> str:
    return f"{val:.4f}".rstrip("0").rstrip(".") if "." in f"{val:.4f}" else f"{val:.4f}"


def _dxf_header(radius: float, height: float) -> List[str]:
    return [
        "0", "SECTION",
        "2", "HEADER",
        "9", "$ACADVER",
        "1", "AC1009",
        "9", "$MEASUREMENT",
        "70", "1",
        "9", "$LUNITS",
        "70", "2",
        "9", "$EXTMIN",
        "10", f"{-radius - height:.3f}",
        "20", f"{-radius - 13 * height:.3f}",
        "30", "0.0",
        "9", "$EXTMAX",
        "10", f"{-radius + 74 * height:.3f}",
        "20", f"{radius + height:.3f}",
        "30", "0.0",
        "0", "ENDSEC",
    ]


def _dxf_tables(layers: List[Tuple[str, int, str]]) -> List[str]:
    lines: List[str] = [
        "0", "SECTION",
        "2", "TABLES",
        "0", "TABLE",
        "2", "LTYPE",
        "70", "1",
        "0", "LTYPE",
        "2", "CONTINUOUS",
        "70", "0",
        "3", "Solid line",
        "72", "65",
        "73", "0",
        "40", "0.0",
        "0", "ENDTAB",
        "0", "TABLE",
        "2", "LAYER",
        "70", str(len(layers)),
    ]
    for name, color, ltype in layers:
        lines.extend([
            "0", "LAYER",
            "2", name,
            "70", "0",
            "62", str(color),
            "6", ltype,
        ])
    lines.extend([
        "0", "ENDTAB",
        "0", "ENDSEC",
    ])
    return lines


def _dxf_blocks() -> List[str]:
    return ["0", "SECTION", "2", "BLOCKS", "0", "ENDSEC"]


def _circle(layer: str, cx: float, cy: float, radius: float, color: Optional[int] = None) -> List[str]:
    out = [
        "0", "CIRCLE",
        "8", layer,
    ]
    if color is not None:
        out.extend(["62", str(color)])
    out.extend([
        "10", f"{cx:.4f}",
        "20", f"{cy:.4f}",
        "30", "0.0",
        "40", f"{radius:.4f}",
    ])
    return out


def _reference_notes(od: float, th: float, title: str, details: str) -> List[str]:
    lines = []
    for i, text in enumerate((
        "REFERENCE ONLY - NOT FOR FABRICATION",
        "仅供核对孔位，禁止下料或加工",
        "NO BORE SHOWN - VERIFY ROTATION, FACING AND RATING",
        title, details, "MAZELU Heat Exchange | sales@wxjnhr.com",
    )):
        # R12 ASCII: keep the English warning readable even on legacy CAD viewers.
        encoded = "".join(c if c.isascii() else f"\\U+{ord(c):04X}" for c in text)
        lines.extend([
            "0", "TEXT", "8", "TEXT",
            "10", f"{-od / 2:.4f}", "20", f"{-od / 2 - (2 + 2*i)*th:.4f}",
            "30", "0.0", "40", f"{th:.4f}", "1", encoded,
        ])
    return lines


def _pattern(od: float, pcd: float, count: int, hole: float,
             outer_layer: str, hole_layer: str) -> List[str]:
    # DN is not an inside diameter. PCD locates centres, never a circular edge.
    lines = _circle(outer_layer, 0, 0, od / 2)
    for i in range(count):
        theta = math.pi * (2*i + 1) / count
        lines.extend(_circle(hole_layer, pcd/2 * math.cos(theta), pcd/2 * math.sin(theta), hole/2))
    return lines


def _catalog_match(record: Dict[str, Any], catalog: List[Dict[str, Any]]) -> Dict[str, Any]:
    keys = ("dn", "dn_mm", "standard", "pressure_class", "od_mm", "pcd_mm",
            "bolt_count", "bolt_hole_mm")
    found = [r for r in catalog if all(r[k] == record.get(k) for k in keys)]
    if len(found) != 1:
        raise ValueError("Expected an unchanged reference row from the five-standard catalog.")
    return found[0]


def generate_single_flange_dxf(record: Dict[str, Any], bore_mm: Optional[float] = None,
                               *, verified_standard: Optional[str] = None) -> str:
    """Reference pattern from a catalog row or a complete, exact caliper result."""
    if bore_mm is not None:
        raise ValueError("Reference patterns do not include a bore.")
    catalog = load_flange_records()
    row = _catalog_match(record, catalog)
    if any(k in record for k in ("deltas", "penalty_score", "measurements", "exact_caliper_match")):
        dims = ("od_mm", "pcd_mm", "bolt_count", "bolt_hole_mm")
        readings = record.get("measurements")
        if (record.get("exact_caliper_match") is not True or not isinstance(readings, dict)
                or any(readings.get(k) != row[k] for k in dims)):
            raise ValueError("An exact match on all four measurements is required.")
        alternatives = [r for r in catalog if all(r[k] == row[k] for k in dims)]
        if (len(alternatives) > 1 or verified_standard is not None) and verified_standard != row["standard"]:
            raise ValueError("Independently check the standard and pass its full name as verified_standard.")

    od = row["od_mm"]
    th = od / 60
    lines = _dxf_header(od/2, th)
    lines.extend(_dxf_tables([(n, c, "CONTINUOUS") for n, c in (
        ("0", 7), ("OUTLINE", 7), ("BOLTS", 3), ("TEXT", 7))]))
    lines.extend(_dxf_blocks())
    lines.extend(["0", "SECTION", "2", "ENTITIES"])
    lines.extend(_pattern(od, row["pcd_mm"], row["bolt_count"], row["bolt_hole_mm"], "OUTLINE", "BOLTS"))
    lines.extend(_reference_notes(
        od, th, f"{row['dn']} {row['standard']} {row['pressure_class']} | mm",
        f"OD={_fmt(od)} PCD={_fmt(row['pcd_mm'])} {row['bolt_count']}xDia.{_fmt(row['bolt_hole_mm'])} mm",
    ))
    lines.extend(["0", "ENDSEC", "0", "EOF"])
    return "\n".join(lines) + "\n"


def generate_overlay_flange_dxf(dn_mm: int, records: Iterable[Dict[str, Any]]) -> str:
    """Compare the five catalog rows only. Never turn ranked caliper results into an overlay."""
    catalog = load_flange_records()
    group = [r for r in records if r.get("dn_mm") == dn_mm]
    if (len(group) != 5 or len({r["standard"] for r in group}) != 5 or
            any("exact_caliper_match" in r or "measurements" in r or "deltas" in r for r in group)):
        raise ValueError("Overlay requires all five catalog rows of one supported DN.")
    group = [_catalog_match(r, catalog) for r in group]
    od = max(r["od_mm"] for r in group)
    th = od / 60
    layers = [("0", 7, "CONTINUOUS"), ("TEXT", 7, "CONTINUOUS")]
    colors = {"hgt20592": 7, "en1092-1": 5, "ansi-b16-5": 1, "jis-b2220": 3, "gost-33259": 6}
    for r in group:
        slug = standard_slug(r["standard"])
        layers.append(("STD_" + slug.upper().replace("-", "_"), colors[slug], "CONTINUOUS"))
    lines = _dxf_header(od/2, th) + _dxf_tables(layers) + _dxf_blocks()
    lines.extend(["0", "SECTION", "2", "ENTITIES"])
    for r, (layer, _, _) in zip(group, layers[2:]):
        lines.extend(_pattern(r["od_mm"], r["pcd_mm"], r["bolt_count"], r["bolt_hole_mm"], layer, layer))
    lines.extend(_reference_notes(
        od, th, f"DN{int(dn_mm)} | FIVE PATTERNS OVERLAID | mm",
        "HG/T 20592 | EN 1092-1 | ASME B16.5 | JIS B2220 | GOST 33259",
    ))
    lines.extend(["0", "ENDSEC", "0", "EOF"])
    return "\n".join(lines) + "\n"


def validate_r12_dxf(dxf_text: str) -> Dict[str, Any]:
    """严格解析并校验 AutoCAD R12 (AC1009) DXF 语法与几何实体清单。"""
    raw_lines = dxf_text.splitlines()
    if len(raw_lines) % 2 != 0:
        raise ValueError(f"Odd line count ({len(raw_lines)}) in DXF; expected alternating group/value pairs.")

    pairs = [(raw_lines[i].strip(), raw_lines[i + 1].strip()) for i in range(0, len(raw_lines), 2)]
    if not pairs or pairs[-1] != ("0", "EOF"):
        raise ValueError("DXF must terminate with 0 / EOF.")

    # 校验禁止项：不得存在 $INSUNITS、R2000+ 100 AcDb* 子类标记、孤立 ENDBLK
    for code, val in pairs:
        if val == "$INSUNITS":
            raise ValueError("Forbidden R2000+ header variable $INSUNITS found in R12 DXF.")
        if code == "100" and val.startswith("AcDb"):
            raise ValueError(f"Forbidden R2000+ subclass marker (100 / {val}) found in R12 DXF.")
        if code == "0" and val == "ENDBLK":
            raise ValueError("Forbidden orphan ENDBLK found in empty BLOCKS section.")

    # 校验非 ASCII 字符
    try:
        dxf_text.encode("ascii")
    except UnicodeEncodeError as exc:
        raise ValueError(f"Non-ASCII character inside DXF: {exc}") from exc

    # 解析 HEADER 与 ENTITIES 中的 CIRCLE
    header_vars: Dict[str, str] = {}
    circles: List[Dict[str, Any]] = []
    texts: List[str] = []
    sections: List[str] = []
    layers: List[str] = []
    has_endtab = False
    blocks_pairs: List[Tuple[str, str]] = []

    section_name: Optional[str] = None
    i = 0
    while i < len(pairs):
        code, val = pairs[i]
        if code == "0" and val == "SECTION" and i + 1 < len(pairs) and pairs[i + 1][0] == "2":
            section_name = pairs[i + 1][1]
            sections.append(section_name)
            i += 2
            continue
        if code == "0" and val == "ENDSEC":
            section_name = None
            i += 1
            continue

        if section_name == "HEADER" and code == "9" and i + 1 < len(pairs):
            header_vars[val] = pairs[i + 1][1]
        elif section_name == "TABLES" and code == "0" and val == "ENDTAB":
            has_endtab = True
        elif section_name == "TABLES" and code == "0" and val == "LAYER":
            j = i + 1
            while j < len(pairs) and pairs[j][0] != "0":
                if pairs[j][0] == "2":
                    layers.append(pairs[j][1])
                j += 1
            i = j
            continue
        elif section_name == "BLOCKS":
            blocks_pairs.append((code, val))
        elif section_name == "ENTITIES" and code == "0" and val == "CIRCLE":
            ent: Dict[str, Any] = {}
            j = i + 1
            while j < len(pairs) and pairs[j][0] != "0":
                ec, ev = pairs[j]
                if ec == "8":
                    ent["layer"] = ev
                elif ec == "10":
                    ent["cx"] = float(ev)
                elif ec == "20":
                    ent["cy"] = float(ev)
                elif ec == "40":
                    ent["r"] = float(ev)
                j += 1
            circles.append(ent)
            i = j
            continue
        elif section_name == "ENTITIES" and code == "0" and val == "TEXT":
            j = i + 1
            while j < len(pairs) and pairs[j][0] != "0":
                if pairs[j][0] == "1":
                    texts.append(pairs[j][1])
                j += 1
            i = j
            continue
        i += 1

    if header_vars.get("$ACADVER") != "AC1009":
        raise ValueError(f"Expected $ACADVER=AC1009, got {header_vars.get('$ACADVER')!r}")
    if header_vars.get("$MEASUREMENT") != "1":
        raise ValueError(f"Expected $MEASUREMENT=1, got {header_vars.get('$MEASUREMENT')!r}")
    if header_vars.get("$LUNITS") != "2":
        raise ValueError(f"Expected $LUNITS=2, got {header_vars.get('$LUNITS')!r}")
    if "$EXTMIN" not in header_vars or "$EXTMAX" not in header_vars:
        raise ValueError("Missing $EXTMIN or $EXTMAX in HEADER.")
    if not has_endtab:
        raise ValueError("Missing ENDTAB inside TABLES section.")
    if "0" not in layers:
        raise ValueError("Missing base layer '0' in TABLES LAYER table.")
    if blocks_pairs:
        raise ValueError(f"BLOCKS section must be empty, found: {blocks_pairs}")
    for req in ("HEADER", "TABLES", "BLOCKS", "ENTITIES"):
        if req not in sections:
            raise ValueError(f"Missing required DXF section: {req}")

    return {
        "valid": True,
        "acadver": header_vars["$ACADVER"],
        "layers": layers,
        "circles": circles,
        "texts": texts,
    }
