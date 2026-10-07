"""Minimal .xlsx reader/writer (v0.9.0 writer / v0.10.0 reader) — stdlib only.

write_xlsx: builds a valid single-sheet Excel workbook (zip of small XML
parts) with inline strings, so the installation log needs no third-party
dependency. Every cell is written as text (t="inlineStr") — dates and
16-hex serials are stored verbatim, with no Excel auto-conversion or
locale surprises.

read_xlsx (v0.10.0): reads the FIRST worksheet back as rows of strings.
Handles inline strings, the shared-string table, and plain numeric cells.
Excel/Google-Docs/LibreOffice exports of the batch file all parse fine.
"""
import re
import zipfile
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

XLSX_NAME = "Configurator-Install-Log.xlsx"

_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def _col_letter(idx):
    """0-based column index → spreadsheet letter (0→A, 26→AA, ...)."""
    s = ""
    idx += 1
    while idx:
        idx, rem = divmod(idx - 1, 26)
        s = chr(65 + rem) + s
    return s


def write_xlsx(path, rows, sheet="Installations"):
    """Write rows (list of lists; first row = header) as an .xlsx file.

    Returns the path. Raises only on real I/O problems."""
    rows = [list(r) for r in (rows or [])]
    parts = {
        "[Content_Types].xml":
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '</Types>',
        "_rels/.rels":
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>',
        "xl/workbook.xml":
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheets><sheet name="{name}" sheetId="1" r:id="rId1"/></sheets></workbook>'.format(
                name=escape(sheet)),
        "xl/_rels/workbook.xml.rels":
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            '</Relationships>',
    }

    xml = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
           '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
           '<sheetData>']
    for ri, row in enumerate(rows, 1):
        cells = []
        for ci, val in enumerate(row):
            text = escape("" if val is None else str(val))
            cells.append('<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{txt}</t></is></c>'.format(
                ref="{}{}".format(_col_letter(ci), ri), txt=text))
        xml.append('<row r="{}">{}</row>'.format(ri, "".join(cells)))
    xml.append("</sheetData></worksheet>")
    parts["xl/worksheets/sheet1.xml"] = "".join(xml)

    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in parts.items():
            z.writestr(name, data)
    return path


def _col_index(letters):
    """Spreadsheet letters → 0-based column index (A→0, AA→26, ...)."""
    idx = 0
    for ch in (letters or "").upper():
        if not ("A" <= ch <= "Z"):
            continue
        idx = idx * 26 + (ord(ch) - 64)
    return idx - 1


def _sheet1_name(z):
    """First sheet name from the workbook (or 'Sheet1' fallback)."""
    try:
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        sh = wb.find(".//{}sheet".format(_NS))
        if sh is not None:
            return sh.get("name") or "Sheet1"
    except (KeyError, ET.ParseError):
        pass
    return "Sheet1"


def _shared_strings(z):
    """Parse xl/sharedStrings.xml → list of strings (empty when absent)."""
    try:
        raw = z.read("xl/sharedStrings.xml")
    except KeyError:
        return []
    out = []
    try:
        root = ET.fromstring(raw)
        for si in root.findall("{}si".format(_NS)):
            parts = []
            for t in si.iter("{}t".format(_NS)):
                parts.append(t.text or "")
            out.append("".join(parts))
    except ET.ParseError:
        return []
    return out


def read_xlsx(path, sheet=None):
    """Read an .xlsx file → (sheet_name, rows). rows = list[list[str]],
    first row = header. Missing/empty cells come back as ''.

    `sheet` (optional) selects a sheet BY NAME; None = the FIRST sheet.
    Raises FileNotFoundError / KeyError on real I/O or structure problems."""
    z = zipfile.ZipFile(str(path))
    try:
        # pick the worksheet part
        sheet_path = "xl/worksheets/sheet1.xml"
        if sheet:
            try:
                wb = ET.fromstring(z.read("xl/workbook.xml"))
                rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
                rel_map = {r.get("Id"): r.get("Target") for r in rels}
                rid = None
                for sh in wb.iter("{}sheet".format(_NS)):
                    if (sh.get("name") or "") == sheet:
                        rid = sh.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
                        break
                if rid and rel_map.get(rid):
                    target = rel_map[rid].lstrip("/")
                    sheet_path = target if target.startswith("xl/") else "xl/" + target
            except (KeyError, ET.ParseError):
                pass
        try:
            xml = z.read(sheet_path)
        except KeyError:
            # Excel sometimes names parts differently — fall back to the first worksheet-*
            for n in z.namelist():
                if n.startswith("xl/worksheets/") and n.endswith(".xml"):
                    xml = z.read(n)
                    break
            else:
                raise
        shared = _shared_strings(z)
        root = ET.fromstring(xml)
        rows = []
        for row in root.iter("{}row".format(_NS)):
            cells = {}
            for c in row.findall("{}c".format(_NS)):
                ref = c.get("r") or ""
                letters = re.match(r"([A-Za-z]+)", ref)
                ci = _col_index(letters.group(1)) if letters else len(cells)
                ctype = c.get("t") or "n"
                val = ""
                if ctype == "inlineStr":
                    is_el = c.find("{}is".format(_NS))
                    if is_el is not None:
                        val = "".join(t.text or "" for t in is_el.iter("{}t".format(_NS)))
                elif ctype == "s":
                    v = c.find("{}v".format(_NS))
                    if v is not None and v.text is not None:
                        try:
                            val = shared[int(v.text)]
                        except (ValueError, IndexError):
                            val = ""
                else:
                    v = c.find("{}v".format(_NS))
                    if v is not None and v.text is not None:
                        val = v.text
                cells[ci] = val
            if cells:
                width = max(cells) + 1
                rows.append([cells.get(i, "") for i in range(width)])
            else:
                rows.append([])
        return _sheet1_name(z), rows
    finally:
        z.close()
