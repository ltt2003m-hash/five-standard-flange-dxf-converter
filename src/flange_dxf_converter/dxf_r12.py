"""纯 Python AutoCAD R12 (AC1009) ASCII DXF 2D 工程图生成器与语法校验器。

Targets custom finned tube heat exchanger, AHU replacement coil, and atmospheric
(< 0.1 MPa) 09CrCuSb flue-gas preheater nozzle retrofits across GOST 33259-2015
(DN100 OD = 215.0 mm), EN 1092-1 (DN100 OD = 220.0 mm), HG/T 20592-2009,
ANSI/ASME B16.5, and JIS B2220 (material background: GB/T 41999, GB 150.2-2011).

严格遵循 R12 AC1009 兼容规范：
- 仅包含 $ACADVER=AC1009、$MEASUREMENT=1 (公制)、$LUNITS=2 (十进制)、$EXTMIN/$EXTMAX；
- 绝不输出 R2000+ $INSUNITS 或 100 AcDb... 子类标记；
- 空 BLOCKS 段严格输出 0/SECTION/2/BLOCKS/0/ENDSEC（绝不输出孤立 ENDBLK）；
- TEXT 实体仅使用纯 ASCII 字符，兼容 AutoCAD / FreeCAD / SolidWorks / LibreCAD。
"""

from __future__ import annotations

import math
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .matcher import STANDARD_SLUGS


def standard_slug(standard_name: str) -> str:
    """将标准名称映射为稳定的 URL/文件名后缀。"""
    if standard_name in STANDARD_SLUGS:
        return STANDARD_SLUGS[standard_name]
    return re.sub(r"[^a-z0-9]+", "-", standard_name.lower()).strip("-")


def _fmt(val: float) -> str:
    return f"{val:.4f}".rstrip("0").rstrip(".") if "." in f"{val:.4f}" else f"{val:.4f}"


def _dxf_header(ext_min: float, ext_max: float) -> List[str]:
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
        "10", f"{ext_min:.3f}",
        "20", f"{ext_min:.3f}",
        "30", "0.0",
        "9", "$EXTMAX",
        "10", f"{ext_max:.3f}",
        "20", f"{ext_max:.3f}",
        "30", "0.0",
        "0", "ENDSEC",
    ]


def _dxf_tables(layers: List[Tuple[str, int, str]]) -> List[str]:
    lines: List[str] = [
        "0", "SECTION",
        "2", "TABLES",
        "0", "TABLE",
        "2", "LTYPE",
        "70", "2",
        "0", "LTYPE",
        "2", "CONTINUOUS",
        "70", "0",
        "3", "Solid line",
        "72", "65",
        "73", "0",
        "40", "0.0",
        "0", "LTYPE",
        "2", "DASHDOT",
        "70", "0",
        "3", "Center line ____ . ____ . ____",
        "72", "65",
        "73", "4",
        "40", "18.0",
        "49", "10.0",
        "49", "-3.0",
        "49", "2.0",
        "49", "-3.0",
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


def _line(layer: str, x1: float, y1: float, x2: float, y2: float) -> List[str]:
    return [
        "0", "LINE",
        "8", layer,
        "10", f"{x1:.4f}",
        "20", f"{y1:.4f}",
        "30", "0.0",
        "11", f"{x2:.4f}",
        "21", f"{y2:.4f}",
        "31", "0.0",
    ]


def _text(layer: str, x: float, y: float, height: float, content: str) -> List[str]:
    # R12 DXF 强制纯 ASCII 文本，避免跨 CAD 软件乱码
    ascii_safe = content.encode("ascii", errors="replace").decode("ascii")
    return [
        "0", "TEXT",
        "8", layer,
        "10", f"{x:.4f}",
        "20", f"{y:.4f}",
        "30", "0.0",
        "40", f"{height:.2f}",
        "1", ascii_safe,
    ]


def generate_single_flange_dxf(record: Dict[str, Any], bore_mm: Optional[float] = None) -> str:
    """生成单个标准的 1:1 mm AutoCAD R12 (AC1009) DXF 文本。"""
    dn_mm = float(record["dn_mm"])
    bore = float(bore_mm) if bore_mm is not None else dn_mm
    od = float(record["od_mm"])
    pcd = float(record["pcd_mm"])
    bolt_count = int(record["bolt_count"])
    bolt_hole = float(record["bolt_hole_mm"])
    std = str(record["standard"])
    p_cls = str(record["pressure_class"])

    half_span = od * 0.65
    lines: List[str] = []
    lines.extend(_dxf_header(-half_span, half_span))
    lines.extend(_dxf_tables([
        ("0", 7, "CONTINUOUS"),
        ("OUTLINE", 7, "CONTINUOUS"),
        ("BORE", 4, "CONTINUOUS"),
        ("PCD", 1, "DASHDOT"),
        ("BOLTS", 3, "CONTINUOUS"),
        ("CENTER", 2, "DASHDOT"),
        ("TEXT", 7, "CONTINUOUS"),
    ]))
    lines.extend(_dxf_blocks())
    lines.extend(["0", "SECTION", "2", "ENTITIES"])

    # 主轮廓圆：OD、内孔 Bore、PCD 节圆
    lines.extend(_circle("OUTLINE", 0.0, 0.0, od / 2.0))
    lines.extend(_circle("BORE", 0.0, 0.0, bore / 2.0))
    lines.extend(_circle("PCD", 0.0, 0.0, pcd / 2.0))

    # 十字中心线
    cl_ext = od / 2.0 + 18.0
    lines.extend(_line("CENTER", -cl_ext, 0.0, cl_ext, 0.0))
    lines.extend(_line("CENTER", 0.0, -cl_ext, 0.0, cl_ext))

    # 跨中螺栓孔 (Straddling centerlines: theta = 2*pi*i/N + pi/N)
    hole_r = bolt_hole / 2.0
    pcd_r = pcd / 2.0
    for i in range(bolt_count):
        theta = (2.0 * math.pi * i / bolt_count) + (math.pi / bolt_count)
        bx = pcd_r * math.cos(theta)
        by = pcd_r * math.sin(theta)
        lines.extend(_circle("BOLTS", bx, by, hole_r))

    # 纯 ASCII 工程标题栏文本
    tx = -od / 2.0
    ty_base = -od / 2.0 - 24.0
    th = max(4.5, round(od * 0.025, 1))
    lines.extend(_text("TEXT", tx, ty_base, th, f"MAZELU Heat Exchange | {record['dn']} {std} {p_cls} (Units: mm, 1:1 R12)"))
    lines.extend(_text("TEXT", tx, ty_base - th * 1.8, th * 0.85, f"OD={_fmt(od)} mm | PCD={_fmt(pcd)} mm | {bolt_count}xDia.{_fmt(bolt_hole)} mm | Bore={_fmt(bore)} mm"))
    lines.extend(_text("TEXT", tx, ty_base - th * 3.5, th * 0.8, "Workshop: Wuxi Hudai, China (CN2026350XWG1S6) | sales@wxjnhr.com | +86 187 9561 3962"))

    lines.extend(["0", "ENDSEC", "0", "EOF"])
    return "\n".join(lines) + "\n"


def generate_overlay_flange_dxf(dn_mm: int, records: Iterable[Dict[str, Any]]) -> str:
    """生成同一 DN 下五国标准同心叠合对比 R12 DXF 图纸。"""
    group = [r for r in records if int(r["dn_mm"]) == int(dn_mm)]
    if not group:
        raise ValueError(f"No flange records found for DN{dn_mm}")

    max_od = max(float(r["od_mm"]) for r in group)
    half_span = max_od * 0.72
    std_colors = {
        "HG/T 20592-2009": 7,
        "EN 1092-1": 5,
        "ANSI/ASME B16.5": 1,
        "JIS B2220": 3,
        "GOST 33259-2015": 6,
    }

    layers: List[Tuple[str, int, str]] = [
        ("0", 7, "CONTINUOUS"),
        ("BORE", 4, "CONTINUOUS"),
        ("CENTER", 2, "DASHDOT"),
        ("TEXT", 7, "CONTINUOUS"),
    ]
    for r in group:
        slug = standard_slug(str(r["standard"])).upper().replace("-", "_")
        col = std_colors.get(str(r["standard"]), 7)
        layers.append((f"STD_{slug}", col, "CONTINUOUS"))

    lines: List[str] = []
    lines.extend(_dxf_header(-half_span, half_span))
    lines.extend(_dxf_tables(layers))
    lines.extend(_dxf_blocks())
    lines.extend(["0", "SECTION", "2", "ENTITIES"])

    lines.extend(_circle("BORE", 0.0, 0.0, float(dn_mm) / 2.0))
    cl_ext = max_od / 2.0 + 22.0
    lines.extend(_line("CENTER", -cl_ext, 0.0, cl_ext, 0.0))
    lines.extend(_line("CENTER", 0.0, -cl_ext, 0.0, cl_ext))

    for r in group:
        slug = standard_slug(str(r["standard"])).upper().replace("-", "_")
        layer = f"STD_{slug}"
        od = float(r["od_mm"])
        pcd = float(r["pcd_mm"])
        bc = int(r["bolt_count"])
        bh = float(r["bolt_hole_mm"])
        lines.extend(_circle(layer, 0.0, 0.0, od / 2.0))
        lines.extend(_circle(layer, 0.0, 0.0, pcd / 2.0))
        for i in range(bc):
            theta = (2.0 * math.pi * i / bc) + (math.pi / bc)
            lines.extend(_circle(layer, (pcd / 2.0) * math.cos(theta), (pcd / 2.0) * math.sin(theta), bh / 2.0))

    tx = -max_od / 2.0
    ty = -max_od / 2.0 - 24.0
    th = max(4.5, round(max_od * 0.025, 1))
    lines.extend(_text("TEXT", tx, ty, th, f"MAZELU Heat Exchange | DN{dn_mm} Five-Standard Overlay Comparison (1:1 mm R12)"))
    lines.extend(_text("TEXT", tx, ty - th * 1.8, th * 0.8, "HG/T 20592-2009 | EN 1092-1 | ANSI/ASME B16.5 | JIS B2220 | GOST 33259-2015 Row 1"))
    lines.extend(_text("TEXT", tx, ty - th * 3.5, th * 0.8, "Verify caliper OD/PCD before fabrication | sales@wxjnhr.com | +86 187 9561 3962"))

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
