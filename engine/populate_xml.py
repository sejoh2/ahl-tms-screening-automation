"""Write values into AHL's template by patching the sheet XML inside the .xlsx.

Why not openpyxl: loading and saving the template with openpyxl drops its image, threaded comment and the
x14 data validation on TMS Assessment!B12 (verified 2026-11-26). Patching XML leaves every other part untouched.
"""
from __future__ import annotations

import datetime as dt
import io
import re
import zipfile
from copy import deepcopy

from lxml import etree

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
X = f"{{{NS}}}"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
SHEET_CT = "application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"
WS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"

# Parts whose survival proves the template is intact (checked after every write)
INTEGRITY_PARTS = ["xl/media/image1.png", "xl/drawings/drawing1.xml", "xl/threadedComments/threadedComment1.xml",
                   "xl/comments1.xml", "xl/persons/person.xml"]


def col_to_num(col: str) -> int:
    n = 0
    for ch in col:
        n = n * 26 + ord(ch) - 64
    return n


def split_ref(ref: str) -> tuple[str, int]:
    m = re.fullmatch(r"([A-Z]+)(\d+)", ref)
    return m.group(1), int(m.group(2))


def excel_date(d: dt.date) -> int:
    return (d - dt.date(1899, 12, 30)).days


class Workbook:
    def __init__(self, data: bytes):
        self.zin = zipfile.ZipFile(io.BytesIO(data))
        self.parts: dict[str, bytes] = {n: self.zin.read(n) for n in self.zin.namelist()}
        self.trees: dict[str, etree._Element] = {}
        self.changes: list[dict] = []

    # ---- XML access -----------------------------------------------------------------------------------------
    def tree(self, part: str) -> etree._Element:
        if part not in self.trees:
            self.trees[part] = etree.fromstring(self.parts[part])
        return self.trees[part]

    def sheet_part(self, name: str) -> str:
        wb = self.tree("xl/workbook.xml")
        rels = self.tree("xl/_rels/workbook.xml.rels")
        for s in wb.iter(X + "sheet"):
            if s.get("name") == name:
                rid = s.get(f"{{{R_NS}}}id")
                target = next(r.get("Target") for r in rels if r.get("Id") == rid)
                return "xl/" + target.lstrip("/").removeprefix("xl/")
        raise KeyError(name)

    # ---- cells -------------------------------------------------------------------------------------------------
    def _row(self, sheet_data, r: int):
        for row in sheet_data.iter(X + "row"):
            rn = int(row.get("r"))
            if rn == r:
                return row
            if rn > r:
                new = etree.Element(X + "row", r=str(r))
                row.addprevious(new)
                return new
        new = etree.SubElement(sheet_data, X + "row", r=str(r))
        return new

    def _cell(self, sheet: str, ref: str):
        root = self.tree(self.sheet_part(sheet))
        sd = root.find(X + "sheetData")
        col, r = split_ref(ref)
        row = self._row(sd, r)
        for c in row.iter(X + "c"):
            ccol, _ = split_ref(c.get("r"))
            if ccol == col:
                return c
            if col_to_num(ccol) > col_to_num(col):
                new = etree.Element(X + "c", r=ref)
                c.addprevious(new)
                return new
        return etree.SubElement(row, X + "c", r=ref)

    def get_formula(self, sheet: str, ref: str) -> str | None:
        c = self._cell(sheet, ref)
        f = c.find(X + "f")
        return None if f is None else f.text

    def set(self, sheet: str, ref: str, value, note: str = "", style: int | None = None):
        """Write a number, string, date or (if str starting with '=') formula. Keeps the cell's existing style."""
        c = self._cell(sheet, ref)
        old = self._read_display(c)
        for child in list(c):
            c.remove(child)
        c.attrib.pop("t", None)
        if style is not None:
            c.set("s", str(style))
        if value is None or value == "":
            pass
        elif isinstance(value, str) and value.startswith("="):
            etree.SubElement(c, X + "f").text = value[1:]
        elif isinstance(value, bool):
            c.set("t", "b")
            etree.SubElement(c, X + "v").text = "1" if value else "0"
        elif isinstance(value, (int, float)):
            etree.SubElement(c, X + "v").text = repr(float(value)) if isinstance(value, float) and not float(value).is_integer() else str(int(value))
        elif isinstance(value, dt.date):
            etree.SubElement(c, X + "v").text = str(excel_date(value))
        else:
            c.set("t", "inlineStr")
            is_ = etree.SubElement(c, X + "is")
            t = etree.SubElement(is_, X + "t")
            t.text = str(value)
            t.set(XML_SPACE, "preserve")
        self.changes.append({"sheet": sheet, "cell": ref, "old": old, "new": value, "note": note})

    def _read_display(self, c) -> str | None:
        f = c.find(X + "f")
        if f is not None:
            return "=" + (f.text or "")
        v = c.find(X + "v")
        if c.get("t") == "inlineStr":
            return "".join(c.itertext())
        return None if v is None else v.text

    # ---- template-level edits -----------------------------------------------------------------------------
    def set_dv_sqref(self, sheet: str, old: str, new: str) -> bool:
        root = self.tree(self.sheet_part(sheet))
        for dv in root.iter(X + "dataValidation"):
            if dv.get("sqref") == old:
                dv.set("sqref", new)
                return True
        return False

    def full_calc_on_load(self):
        """Ask Excel to recalculate everything on open, and drop calcChain (it lists formula cells and goes stale)."""
        wb = self.tree("xl/workbook.xml")
        calc = wb.find(X + "calcPr")
        if calc is None:
            calc = etree.SubElement(wb, X + "calcPr")
        calc.set("fullCalcOnLoad", "1")
        if "xl/calcChain.xml" in self.parts:
            del self.parts["xl/calcChain.xml"]
            rels = self.tree("xl/_rels/workbook.xml.rels")
            for r in list(rels):
                if r.get("Target", "").endswith("calcChain.xml"):
                    rels.remove(r)
            ct = self.tree("[Content_Types].xml")
            for o in list(ct):
                if o.get("PartName") == "/xl/calcChain.xml":
                    ct.remove(o)

    def add_styles(self) -> dict[str, int]:
        """Append three cell formats for the added sheets: header (bold, fill), wrap text, and bold title."""
        st = self.tree("xl/styles.xml")
        fonts, fills, xfs = st.find(X + "fonts"), st.find(X + "fills"), st.find(X + "cellXfs")
        bold = etree.SubElement(fonts, X + "font")
        etree.SubElement(bold, X + "b")
        etree.SubElement(bold, X + "sz", val="10")
        etree.SubElement(bold, X + "name", val="Calibri")
        title = etree.SubElement(fonts, X + "font")
        etree.SubElement(title, X + "b")
        etree.SubElement(title, X + "sz", val="13")
        etree.SubElement(title, X + "name", val="Calibri")
        normal = etree.SubElement(fonts, X + "font")
        etree.SubElement(normal, X + "sz", val="10")
        etree.SubElement(normal, X + "name", val="Calibri")
        fonts.set("count", str(len(fonts)))
        fill = etree.SubElement(fills, X + "fill")
        pf = etree.SubElement(fill, X + "patternFill", patternType="solid")
        etree.SubElement(pf, X + "fgColor", rgb="FFD9E1F2")
        fills.set("count", str(len(fills)))
        nb, nt, nn, nf = len(fonts) - 3, len(fonts) - 2, len(fonts) - 1, len(fills) - 1

        def xf(font, fill_id, wrap=True):
            e = etree.SubElement(xfs, X + "xf", numFmtId="0", fontId=str(font), fillId=str(fill_id), borderId="0",
                                 xfId="0", applyFont="1", applyFill="1", applyAlignment="1")
            etree.SubElement(e, X + "alignment", vertical="top", wrapText="1" if wrap else "0")
            return len(xfs) - 1

        ids = {"header": xf(nb, nf), "wrap": xf(nn, 0), "title": xf(nt, 0, wrap=False), "bold": xf(nb, 0)}
        xfs.set("count", str(len(xfs)))
        return ids

    def add_sheet(self, name: str, rows: list[list], widths: list[float], styles: dict[int, int] | None = None,
                  row_styles: dict[int, int] | None = None) -> str:
        """Append a new worksheet. rows[i][j] = value; row_styles maps row index -> style id."""
        wb, rels, ct = self.tree("xl/workbook.xml"), self.tree("xl/_rels/workbook.xml.rels"), self.tree("[Content_Types].xml")
        existing = [int(re.search(r"(\d+)", n).group(1)) for n in self.parts if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)]
        part = f"xl/worksheets/sheet{max(existing) + 1}.xml"
        rid = f"rId{max(int(r.get('Id')[3:]) for r in rels if r.get('Id', '').startswith('rId')) + 1}"
        sheets = wb.find(X + "sheets")
        sid = max(int(s.get("sheetId")) for s in sheets) + 1
        etree.SubElement(sheets, X + "sheet", name=name, sheetId=str(sid)).set(f"{{{R_NS}}}id", rid)
        etree.SubElement(rels, f"{{{PKG_REL}}}Relationship", Id=rid, Type=WS_REL, Target=part.removeprefix("xl/"))
        etree.SubElement(ct, f"{{{CT_NS}}}Override", PartName="/" + part, ContentType=SHEET_CT)

        ws = etree.Element(X + "worksheet", nsmap={None: NS, "r": R_NS})
        views = etree.SubElement(ws, X + "sheetViews")
        etree.SubElement(views, X + "sheetView", workbookViewId="0", showGridLines="0")
        cols = etree.SubElement(ws, X + "cols")
        for i, w in enumerate(widths, 1):
            etree.SubElement(cols, X + "col", min=str(i), max=str(i), width=str(w), customWidth="1")
        sd = etree.SubElement(ws, X + "sheetData")
        for i, row in enumerate(rows, 1):
            r = etree.SubElement(sd, X + "row", r=str(i))
            for j, v in enumerate(row):
                if v is None or v == "":
                    continue
                ref = f"{_col(j + 1)}{i}"
                c = etree.SubElement(r, X + "c", r=ref)
                s = (row_styles or {}).get(i - 1, (styles or {}).get(j))
                if s is not None:
                    c.set("s", str(s))
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    etree.SubElement(c, X + "v").text = str(v)
                else:
                    c.set("t", "inlineStr")
                    t = etree.SubElement(etree.SubElement(c, X + "is"), X + "t")
                    t.text = str(v)
                    t.set(XML_SPACE, "preserve")
        self.parts[part] = b""
        self.trees[part] = ws
        return part

    # ---- output -------------------------------------------------------------------------------------------------
    def to_bytes(self) -> bytes:
        for part, tree in self.trees.items():
            self.parts[part] = etree.tostring(tree, xml_declaration=True, encoding="UTF-8", standalone=True)
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            order = [n for n in self.zin.namelist() if n in self.parts] + [n for n in self.parts if n not in self.zin.namelist()]
            for name in order:
                z.writestr(name, self.parts[name])
        return out.getvalue()


def _col(n: int) -> str:
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def integrity(original: bytes, written: bytes) -> dict:
    """Every original part is still present (calcChain removal is intentional), and key features survive."""
    a = set(zipfile.ZipFile(io.BytesIO(original)).namelist())
    zb = zipfile.ZipFile(io.BytesIO(written))
    b = set(zb.namelist())
    missing = sorted(a - b - {"xl/calcChain.xml"})
    tms = zb.read("xl/worksheets/sheet3.xml").decode("utf-8")
    checks = {
        "parts_missing": missing,
        "key_parts_present": all(p in b for p in INTEGRITY_PARTS),
        "country_dropdown_B12": "'Country Gating Screen'!$C$9:$C$62" in tms and "x14:dataValidation" in tms,
        "conditional_formatting": tms.count("<conditionalFormatting") == 5,
    }
    checks["ok"] = not missing and all(v for k, v in checks.items() if k != "parts_missing")
    return checks
