# Five-Standard Flange DXF Converter (`DN25–DN300` · AutoCAD R12 `AC1009`)

> Maintained by **MAZELU Heat Exchange** (Wuxi Hudai Workshop, China · Open Supply Hub `CN2026350XWG1S6`)  
> Live Browser Tool: [https://ltt2003m-hash.github.io/five-standard-flange-dxf-converter/](https://ltt2003m-hash.github.io/five-standard-flange-dxf-converter/) · Open Thermal Hub: [https://ltt2003m-hash.github.io/](https://ltt2003m-hash.github.io/) · MCP Server: [thermal-engineering-mcp](https://ltt2003m-hash.github.io/thermal-engineering-mcp/) · Official Site: [https://www.wxjnhr.com/en/](https://www.wxjnhr.com/en/)  
> Direct Engineering Desk: `sales@wxjnhr.com` · Phone / WeChat: `+86 187 9561 3962` · WhatsApp: `+86 152 5150 9700`

Zero-dependency Python library, CLI (`flange-dxf`), and browser CAD generator covering **60 reference flange patterns** across **`DN25–DN300` (`1"–12"`)** and **5 international industrial flange standards**:

1. **HG/T 20592-2009 (PN16)** — China European Metric Series
2. **EN 1092-1 (PN16)** — Europe / UK / Ukraine
3. **ANSI/ASME B16.5 (Class 150)** — North America & Global Petrochemical
4. **JIS B2220 (10K)** — Japan / East & Southeast Asia
5. **GOST 33259-2015 (PN16 Row 1)** — CIS / Russia / Kazakhstan / EAEU

---

## Why check bolt patterns?

Nominal `DN` alone causes frequent site-fit failures during custom heat exchanger and coil replacements:
- **DN100 (`4"` / `100A`)**: All 5 standards have 8 holes, yet **GOST 33259-2015 Row 1 OD = 215.0 mm** (5 mm smaller than EN/HG 220.0 mm), **JIS 10K PCD = 175.0 mm**, and **ANSI 150# PCD = 190.5 mm**.
- **DN80 (`3"`)**: ANSI Class 150 has **4 bolts** (`PCD 152.4 mm`), whereas EN/HG/JIS/GOST use **8 bolts**.
- **DN65 (`2-1/2"`)**: Modern EN 1092-1 specifies **8 bolts** while legacy EN / HG / GOST use **4 bolts** on the same `145.0 mm` PCD.
- **DN150 (`6"`)**: ANSI Class 150 PCD (`241.3 mm`) differs by only **`1.3 mm`** from EN/HG/GOST/JIS (`240.0 mm`), causing stud binding if misidentified visually.
- **DN250 & DN300**: Always verify **PN16 vs PN10** PCD (`355 vs 350 mm` at DN250; `410 vs 400 mm` at DN300) and **JIS 300A 16-bolt** pattern.

---

## Reference drawings only · 仅供核对孔位，禁止下料或加工

Use a pattern to discuss measurements with a supplier. **NOT FOR FABRICATION.** A nominal DN is not a measured bore. A bolt circle locates hole centres. Neither is drawn as a circular edge. Each layer set shows the outside diameter and bolt holes at a nominal half-pitch offset. Verify actual rotation, bore, facing, class and tolerances independently. A match does not prove interchangeability.

- Browser matching requires the exact measured OD, PCD, hole count and hole diameter. A partial entry or chord estimate can rank patterns but cannot unlock a download. Clear the chord and enter a measured PCD to continue.
- If several rows agree, the main download stays disabled. Select one exact row and check it against the drawing or markings before downloading that row. Changing a measurement or switching rows resets verification.
- The Python matcher reports the number of exact candidates before any standard filter or result limit. An ambiguous result needs a separately verified full name passed as `verified_standard`. A supplied `bore_mm` raises an error.
- For direct catalog comparisons use a supported DN and a complete standard name or slug, or explicitly request the five-layer overlay. The CLI adds `-reference` to the output filename if needed. A catalog selection does not validate measurements.
- File geometry is in mm. R12 ASCII includes visible TEXT limits below the pattern. The Chinese line uses DXF `\U+XXXX` escapes. If a legacy viewer cannot render these characters, refer to the English warning. Verify millimetres when importing.

---

## Quick Start (Python CLI & API)

```bash
pip install -e .

# 1. Caliper reverse lookup (e.g., OD=215 mm, PCD=180 mm, 8 bolts)
flange-dxf match --od 215 --pcd 180 --bolts 8 --hole 18

# 2. Export 1:1 mm AutoCAD R12 DXF for DN100 GOST 33259-2015 Row 1
flange-dxf dxf --dn 100 --standard gost-33259 --out dn100-gost-33259-reference.dxf

# 3. Export 5-standard concentric overlay DXF for DN150
flange-dxf dxf --dn 150 --overlay --out dn150-5std-overlay-reference.dxf
```

```python
from flange_dxf_converter import match_flange_caliper, generate_single_flange_dxf

hits = match_flange_caliper(od_mm=215.0, pcd_mm=180.0, bolt_count=8, bolt_hole_mm=18.0)
if hits and hits[0]["exact_caliper_match"] and hits[0]["exact_candidate_count"] == 1:
    dxf_text = generate_single_flange_dxf(hits[0])
```

---

## Manufacturing & Engineering Entities

- **Domestic and international projects**: `Kunshan Mazelu Machinery Technology Co., Ltd.` (USCC `91320583MA1MKWGX7C`, `苏ICP备17044078号-1`)
- **Hudai Fabrication Workshop**: No. 18 Dingxiang East Road, Hudai Town, Binhu District, Wuxi, Jiangsu, China ([Factory Audit Video](https://www.wxjnhr.com/en/factory.html) · [Trust Ledger](https://www.wxjnhr.com/en/trust.html))
- **Equipment Links**: [SAC Air Coolers](https://www.wxjnhr.com/en/equipment/sac.html) · [SRH Steam Coils](https://www.wxjnhr.com/en/equipment/srh.html) · [ACC Tube Bundles](https://www.wxjnhr.com/en/equipment/acc.html) · [FGC Flue-Gas Recovery](https://www.wxjnhr.com/en/equipment/fgc.html)

---

## 中文工程说明 · 玛泽路换热（`finned tube heat exchanger` 法兰互换）

请实测法兰外径、对角孔中心距、孔数与孔径。弦长换算值仅供筛选。四项实测值全部相符才可导出候选示意图。若多行相同，请对照原图或标记核实标准、等级与密封面，再选择并确认对应行。内孔直径不能用 DN 推测，孔位方向按跨中示意，图中没有内孔或节圆加工线。导出文件仅供复核，不可用于钻孔、生产或安装放行。

- 中文主站（昆山玛泽路机械科技有限公司）：[https://www.wxjnhr.com/](https://www.wxjnhr.com/) · 工程邮箱：`sales@wxjnhr.com` · 电话：`+86 187 9561 3962`
