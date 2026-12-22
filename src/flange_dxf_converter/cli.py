"""命令行入口：`flange-dxf` 支持卡尺匹配与 R12 DXF 导出。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from .dxf_r12 import generate_overlay_flange_dxf, generate_single_flange_dxf, standard_slug
from .matcher import load_flange_records, match_flange_caliper


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="flange-dxf",
        description="MAZELU Heat Exchange DN25-DN300 5-Standard Flange Caliper Matcher & R12 DXF Generator",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_match = sub.add_parser("match", help="Match caliper OD/PCD/holes against 60 SSOT flange specs")
    p_match.add_argument("--dn", type=int, help="Nominal bore DN (25..300)")
    p_match.add_argument("--od", type=float, help="Measured flange OD (mm)")
    p_match.add_argument("--pcd", type=float, help="Measured bolt circle PCD (mm)")
    p_match.add_argument("--bolts", type=int, help="Bolt hole count")
    p_match.add_argument("--hole", type=float, help="Measured bolt hole diameter (mm)")
    p_match.add_argument("--top", type=int, default=5, help="Number of candidates")

    p_gen = sub.add_parser("dxf", help="Generate 1:1 mm AutoCAD R12 (AC1009) DXF")
    p_gen.add_argument("--dn", type=int, required=True, help="Nominal bore DN (25..300)")
    p_gen.add_argument("--standard", help="Standard name or slug (e.g. gost-33259, en1092-1)")
    p_gen.add_argument("--overlay", action="store_true", help="Generate 5-standard overlay DXF")
    p_gen.add_argument("--out", required=True, help="Output .dxf file path")

    args = parser.parse_args(argv)

    if args.cmd == "match":
        hits = match_flange_caliper(
            od_mm=args.od,
            pcd_mm=args.pcd,
            bolt_count=args.bolts,
            bolt_hole_mm=args.hole,
            dn_mm=args.dn,
            top_k=args.top,
        )
        print(json.dumps(hits, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "dxf":
        records = load_flange_records()
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        if args.overlay:
            dxf = generate_overlay_flange_dxf(args.dn, records)
        else:
            if not args.standard:
                print("Error: --standard is required unless --overlay is set.", file=sys.stderr)
                return 2
            s_low = args.standard.strip().lower()
            matched = [
                r
                for r in records
                if int(r["dn_mm"]) == int(args.dn)
                and (s_low in str(r["standard"]).lower() or s_low == standard_slug(str(r["standard"])))
            ]
            if not matched:
                print(f"Error: no matching spec for DN{args.dn} / {args.standard}", file=sys.stderr)
                return 2
            dxf = generate_single_flange_dxf(matched[0])
        out_path.write_text(dxf, encoding="ascii")
        print(f"Wrote R12 AC1009 DXF: {out_path}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
