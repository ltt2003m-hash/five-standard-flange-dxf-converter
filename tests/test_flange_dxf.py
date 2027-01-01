"""DN25–DN300 五标准法兰卡尺匹配与 R12 DXF 完整性自动化测试。"""

import csv
import math
from pathlib import Path

import pytest

from flange_dxf_converter import (
    compare_dn_standards,
    generate_overlay_flange_dxf,
    generate_single_flange_dxf,
    load_flange_records,
    match_flange_caliper,
    standard_slug,
    validate_r12_dxf,
)
from flange_dxf_converter.cli import main as cli_main

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def test_ssot_60_records_json_csv_parity():
    records = load_flange_records()
    assert len(records) == 60

    with (DATA_DIR / "global_flange_dimensions_dn25_dn300_5std.csv").open("r", encoding="utf-8", newline="") as fh:
        csv_rows = list(csv.DictReader(fh))
    assert len(csv_rows) == 60

    idx = {(r["dn"], r["standard"]): r for r in records}
    assert idx[("DN100", "GOST 33259-2015")]["od_mm"] == 215.0
    assert idx[("DN100", "EN 1092-1")]["od_mm"] == 220.0
    assert idx[("DN100", "ANSI/ASME B16.5")]["pcd_mm"] == 190.5
    assert idx[("DN100", "JIS B2220")]["pcd_mm"] == 175.0
    assert idx[("DN80", "ANSI/ASME B16.5")]["bolt_count"] == 4


def test_caliper_matching_gost_vs_en_dn100():
    hits = match_flange_caliper(od_mm=215.0, pcd_mm=180.0, bolt_count=8, bolt_hole_mm=18.0, top_k=3)
    assert hits[0]["dn"] == "DN100"
    assert hits[0]["standard"] == "GOST 33259-2015"
    assert hits[0]["exact_caliper_match"] is True
    assert any("5 mm smaller" in a for a in hits[0]["alerts"])


def test_caliper_matching_ansi_dn80_four_bolts():
    hits = match_flange_caliper(od_mm=190.5, pcd_mm=152.4, bolt_count=4, bolt_hole_mm=19.1, top_k=2)
    assert hits[0]["dn"] == "DN80"
    assert hits[0]["standard"] == "ANSI/ASME B16.5"
    assert hits[0]["exact_caliper_match"] is True


def test_compare_dn_standards_dn150():
    comp = compare_dn_standards(150)
    assert comp["standards_count"] == 5
    assert comp["pcd_range_mm"] == [240.0, 241.3]


def test_all_60_single_flange_r12_dxf_geometry_and_grammar():
    records = load_flange_records()
    for rec in records:
        dxf = generate_single_flange_dxf(rec)
        parsed = validate_r12_dxf(dxf)
        assert parsed["acadver"] == "AC1009"
        assert "$INSUNITS" not in dxf
        assert "ENDBLK" not in dxf
        assert "100\nAcDb" not in dxf

        circles = parsed["circles"]
        od_c = [c for c in circles if c["layer"] == "OUTLINE"]
        bore_c = [c for c in circles if c["layer"] == "BORE"]
        pcd_c = [c for c in circles if c["layer"] == "PCD"]
        bolt_c = [c for c in circles if c["layer"] == "BOLTS"]

        assert len(od_c) == 1 and abs(od_c[0]["r"] * 2.0 - rec["od_mm"]) <= 0.001
        assert not bore_c and not pcd_c
        assert len(circles) == 1 + rec["bolt_count"]
        assert_reference_notes(dxf, parsed)
        assert len(bolt_c) == rec["bolt_count"]

        for bc in bolt_c:
            assert abs(bc["r"] * 2.0 - rec["bolt_hole_mm"]) <= 0.001
            dist_pcd = math.hypot(bc["cx"], bc["cy"]) * 2.0
            assert abs(dist_pcd - rec["pcd_mm"]) <= 0.001

        joined_txt = " ".join(parsed["texts"])
        assert "MAZELU Heat Exchange" in joined_txt
        assert "sales@wxjnhr.com" in joined_txt


@pytest.mark.parametrize("dn_mm", [25, 32, 40, 50, 65, 80, 100, 125, 150, 200, 250, 300])
def test_all_12_overlay_dxf_valid(dn_mm: int):
    records = load_flange_records()
    dxf = generate_overlay_flange_dxf(dn_mm, records)
    parsed = validate_r12_dxf(dxf)
    assert parsed["acadver"] == "AC1009"
    group = [r for r in records if r["dn_mm"] == dn_mm]
    assert len(parsed["circles"]) == sum(1 + r["bolt_count"] for r in group)
    assert_reference_notes(dxf, parsed)
    for r in group:
        layer = "STD_" + standard_slug(r["standard"]).upper().replace("-", "_")
        circles = [c for c in parsed["circles"] if c["layer"] == layer]
        assert len(circles) == r["bolt_count"] + 1
        assert circles[0]["cx"] == circles[0]["cy"] == 0
        assert circles[0]["r"] * 2 == r["od_mm"]
        for i, hole in enumerate(circles[1:]):
            angle = math.pi * (2*i+1) / r["bolt_count"]
            assert hole["r"] * 2 == r["bolt_hole_mm"]
            assert hole["cx"] == pytest.approx(r["pcd_mm"]/2 * math.cos(angle), abs=0.0001)
            assert hole["cy"] == pytest.approx(r["pcd_mm"]/2 * math.sin(angle), abs=0.0001)


def test_cli_generate_and_match(tmp_path: Path, capsys):
    out_file = tmp_path / "dn100-gost.dxf"
    rc = cli_main(["dxf", "--dn", "100", "--standard", "gost-33259", "--out", str(out_file)])
    assert rc == 0
    assert not out_file.exists()
    out_file = tmp_path / "dn100-gost-reference.dxf"
    assert out_file.is_file()
    parsed = validate_r12_dxf(out_file.read_text(encoding="ascii"))
    assert parsed["valid"] is True

    rc_m = cli_main(["match", "--od", "215", "--pcd", "180", "--bolts", "8"])
    assert rc_m == 0
    captured = capsys.readouterr()
    assert "GOST 33259-2015" in captured.out


def test_pipe_blocked_chord_to_pcd_and_geometry_guard():
    from flange_dxf_converter import chord_to_pcd_mm
    chord_180_8 = round(180.0 * math.sin(math.pi / 8.0), 3)
    assert abs(chord_to_pcd_mm(chord_180_8, 8) - 180.0) <= 0.05
    hits = match_flange_caliper(od_mm=215.0, adjacent_hole_mm=chord_180_8, bolt_count=8, bolt_hole_mm=18.0)
    assert hits[0]["dn"] == "DN100" and hits[0]["standard"] == "GOST 33259-2015"
    with pytest.raises(ValueError):
        match_flange_caliper(od_mm=195.0, pcd_mm=180.0, bolt_count=8, bolt_hole_mm=18.0)


def test_dn65_en1092_8_bolts_and_html_ssot_parity():
    import json
    import re

    records = load_flange_records()
    idx = {(r["dn"], r["standard"]): r for r in records}
    assert idx[("DN65", "EN 1092-1")]["bolt_count"] == 8
    assert "8" in idx[("DN65", "EN 1092-1")]["notes"]

    with (DATA_DIR / "global_flange_dimensions_dn25_dn300_5std.csv").open("r", encoding="utf-8", newline="") as fh:
        csv_idx = {(r["dn"], r["standard"]): r for r in csv.DictReader(fh)}
    assert int(csv_idx[("DN65", "EN 1092-1")]["bolt_count"]) == 8

    html_path = Path(__file__).resolve().parent.parent / "index.html"
    html = html_path.read_text(encoding="utf-8")
    assert "runMatcher" not in html
    assert "\\'f_bolts\\'" not in html
    assert '"LAYER","2","0"' in html
    assert "3-Step Buyer Guide" in html
    assert 'data-preset="en65"' in html
    assert "currentMatch = null" in html
    assert "发给工厂下料" not in html and "蓝图" not in html
    assert "if (!targetRec)" in html
    assert "navigator.clipboard.writeText(txt)" in html

    m = re.search(r"const FLANGE_DATA = (\[.*?\]);", html, re.S)
    assert m is not None
    html_records = json.loads(m.group(1))
    assert len(html_records) == 60
    html_idx = {(r["dn"], r["standard"]): r for r in html_records}
    assert html_idx[("DN65", "EN 1092-1")]["bolt_count"] == 8
    for key, rec in idx.items():
        assert html_idx[key]["bolt_count"] == rec["bolt_count"]
        assert html_idx[key]["od_mm"] == rec["od_mm"]
        assert html_idx[key]["pcd_mm"] == rec["pcd_mm"]


def test_matcher_rejects_bool_nan_inf_and_nonpositive():
    from flange_dxf_converter import chord_to_pcd_mm

    with pytest.raises(ValueError):
        match_flange_caliper(od_mm=True, pcd_mm=180.0)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        match_flange_caliper(od_mm=float("nan"))
    with pytest.raises(ValueError):
        match_flange_caliper(pcd_mm=float("inf"))
    with pytest.raises(ValueError):
        match_flange_caliper(bolt_count=2)
    with pytest.raises(ValueError):
        match_flange_caliper(top_k=True)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        chord_to_pcd_mm(float("nan"), 8)
    with pytest.raises(ValueError):
        chord_to_pcd_mm(68.9, True)  # type: ignore[arg-type]


def test_validate_r12_dxf_requires_layer_zero():
    records = load_flange_records()
    dxf = generate_single_flange_dxf(records[0])
    assert "0" in validate_r12_dxf(dxf)["layers"]
    broken = dxf.replace("0\nLAYER\n2\n0\n70\n0\n62\n7\n6\nCONTINUOUS\n", "")
    with pytest.raises(ValueError, match="layer '0'"):
        validate_r12_dxf(broken)


def assert_reference_notes(dxf, parsed):
    import re

    assert dxf.isascii()
    assert not {"BORE", "PCD"}.intersection(parsed["layers"])
    assert "NOT FOR FABRICATION" in parsed["texts"][0]
    chinese = re.sub(r"\\U\+([0-9A-F]{4})", lambda m: chr(int(m[1], 16)), parsed["texts"][1])
    assert chinese == "仅供核对孔位，禁止下料或加工"
    radius = max(c["r"] for c in parsed["circles"])
    for text in dxf.split("0\nTEXT\n8\nTEXT\n")[1:]:
        values = text.splitlines()
        assert float(values[3]) + float(values[7]) < -radius


def test_export_rejects_approximate_partial_and_implicit_chord_results():
    for hit in (
        match_flange_caliper(215.0001, 180, 8, 18)[0],
        match_flange_caliper(215, 180, 8)[0],
        match_flange_caliper(215, None, 8, 18, adjacent_hole_mm=68.883)[0],
        match_flange_caliper(215, 180, 8, 18)[1],
    ):
        assert not hit["exact_caliper_match"]
        with pytest.raises(ValueError):
            generate_single_flange_dxf(hit, verified_standard=hit["standard"])
    assert not match_flange_caliper(215, 180, 8, 18, dn_mm=999)
    assert not match_flange_caliper(215, 180, 8, 18, standard="not-a-standard")
    with pytest.raises(ValueError):
        match_flange_caliper(215, 180, 8, 18, adjacent_hole_mm=40)
    with pytest.raises(ValueError):
        generate_single_flange_dxf(load_flange_records()[0], bore_mm=25)


def test_top_k_and_standard_filter_do_not_hide_an_ambiguous_match():
    hit = match_flange_caliper(220, 180, 8, 18, standard="en1092-1", top_k=1)[0]
    assert hit["exact_candidate_count"] == 2
    for value in (None, "HG/T 20592-2009", ""):
        with pytest.raises(ValueError):
            generate_single_flange_dxf(hit, verified_standard=value)
    assert "EN 1092-1" in generate_single_flange_dxf(hit, verified_standard="EN 1092-1")
    with pytest.raises(ValueError):
        generate_overlay_flange_dxf(100, match_flange_caliper(220, 180, 8, 18, dn_mm=100))
    hit["od_mm"] = 215
    with pytest.raises(ValueError):
        generate_single_flange_dxf(hit, verified_standard="EN 1092-1")


def test_cli_catalog_uses_full_id_and_rejects_invalid_output(tmp_path):
    for standard in ("", "1", "gost", "wrong"):
        assert cli_main(["dxf", "--dn", "100", "--standard", standard,
                         "--out", str(tmp_path / "reference.dxf")]) == 2
    assert cli_main(["dxf", "--overlay", "--dn", "999", "--out", str(tmp_path / "ref.dxf")]) == 2
    assert not list(tmp_path.iterdir())
