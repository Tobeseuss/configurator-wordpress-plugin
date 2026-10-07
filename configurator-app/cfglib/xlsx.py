"""Minimal .xlsx writer (v0.9.0) — stdlib only.

Builds a valid single-sheet Excel workbook (zip of small XML parts) with
inline strings, so the installation log needs no third-party dependency.
Every cell is written as text (t="inlineStr") — dates and 16-hex serials are
stored verbatim, with no Excel auto-conversion or locale surprises.
"""
import zipfile
from xml.sax.saxutils import escape

XLSX_NAME = "Configurator-Install-Log.xlsx"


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
