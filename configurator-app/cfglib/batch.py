"""Batch configuration via Excel (v0.10.0 / v0.13.1).

Workflow (field request):
  1. The operator generates a TEMPLATE from the app (menu) — one workbook that
     carries the settings fields of EVERY synced modem model (the template must
     be regenerated after new models are defined — the generator always reads
     the current synced DB, so it can never go stale).
  2. v0.13.1 (field request): the template ships ONE FILLED SAMPLE ROW PER
     MODEL, pre-filled with that model's default (Yara) profile values, at the
     top of the sheet. Sample rows are marked in the status column (`sample —
     …`) so the auto-queue NEVER consumes them; the operator copies/duplicates
     a sample, or just CLEARS THE STATUS CELL to turn it into a live row, or
     deletes it. Fields left EMPTY keep the modem's own defaults; a `profile`
     name or an install `address` may also be given.
  3. "Load batch" points the app at the file. Modems are connected ONE BY ONE;
     on every modem match the app takes the NEXT PENDING row (a row is pending
     while its `serial` column is empty), matches it to the detected model and
     applies ONLY the columns that exist in that model's schema.
  4. After a successful apply the app writes serial + model + status (+date)
     back INTO THE SAME FILE, so the next modem can never receive the previous
     modem's settings; the queue then continues automatically.
  5. "Browse / search" lets the operator pick any row manually (search by any
     column: tag, serial, address, ...) and apply exactly that row.

Column design:
  * fixed columns: status | serial | model | tag | profile | address
  * dynamic columns: one per schema field of every model, header == the field
    key `group.field` (e.g. tr069.url, wan_1.ppp_user). The app decides per
    DETECTED model which columns to use — columns unknown to the model are
    ignored (that is the 'the app knows which settings apply' requirement).

The reader/writer is the stdlib xlsx module — no third-party dependency.
"""
from .xlsx import read_xlsx, write_xlsx

# fixed bookkeeping columns (first sheet, always in this order)
FIXED_COLS = ("status", "serial", "model", "tag", "profile", "address")
STATUS_DONE_PREFIX = "done"
STATUS_SKIPPED_PREFIX = "skipped"

# template sample-row placeholders — a cell still holding one of these is
# treated as EMPTY (the operator forgot to fill the cell; applying the
# literal placeholder text would have written garbage into the modem config)
PLACEHOLDERS = ("<fill-or-leave-empty>", "(not used by this model)")

# v0.13.1 — filled sample rows -------------------------------------------------
# Sample rows carry this status so the AUTO QUEUE skips them (pending() filters
# on it); clearing the status cell turns the row into a normal pending row.
STATUS_SAMPLE_PREFIX = "sample"
SAMPLE_STATUS = "sample — clear this cell to use the row"
# the default profile is found by name hints ('yara' / its Persian spelling —
# same hints the GUI auto-apply uses), preferring the is_default flag
DEFAULT_PROFILE_HINTS = ("yara", "\u06cc\u0627\u0631\u0627")


def cell_value(row, key):
    """Effective cell value: '' for missing/empty/placeholder cells."""
    v = str(row.get(key) or "").strip()
    if not v or v in PLACEHOLDERS:
        return ""
    return v


class BatchError(Exception):
    pass


def _group_sort_key(gid):
    """tr069 first, then wan_N in numeric order, then wifi, then the rest."""
    order = {"tr069": 0, "wifi": 2}
    if gid in order:
        return (order[gid], 0, "")
    if gid.startswith("wan_"):
        tail = gid[4:]
        try:
            return (1, int(tail), "")
        except ValueError:
            return (1, 999, tail)
    return (3, 0, gid)


def model_field_keys(model):
    """Ordered schema field keys of ONE model: ['tr069.url', ..., 'wan_1.enable', ...]."""
    keys = []
    schema = (model or {}).get("schema") or {}
    groups = sorted(schema.get("groups") or [], key=lambda g: _group_sort_key(g.get("id", "")))
    for g in groups:
        gid = g.get("id", "")
        for f in g.get("fields", []):
            keys.append("{}.{}".format(gid, f.get("id", "")))
    return keys


def default_profile_for(model):
    """The model's DEFAULT (Yara) profile from the synced DB: the first profile
    whose name contains a hint ('yara' / Persian spelling), preferring the one
    flagged is_default. Returns the profile dict or None."""
    cands = []
    for p in (model or {}).get("_profiles") or []:
        name = (p.get("name") or "").strip().lower()
        if any(h in name for h in DEFAULT_PROFILE_HINTS):
            cands.append(p)
    if not cands:
        return None
    for p in cands:
        if p.get("is_default"):
            return p
    return cands[0]


def field_headers(models):
    """UNION of the field columns of all models (stable, de-duplicated)."""
    seen = set()
    out = []
    for m in models or []:
        for k in model_field_keys(m):
            if k not in seen:
                seen.add(k)
                out.append(k)
    return out


def field_docs(models):
    """Documentation rows for the Fields sheet: [key, models, group, field, type]."""
    rows = []
    for m in models or []:
        schema = (m.get("schema") or {})
        name = m.get("display_name") or m.get("base_model") or "?"
        for g in sorted(schema.get("groups") or [], key=lambda g: _group_sort_key(g.get("id", ""))):
            gid = g.get("id", "")
            for f in g.get("fields", []):
                rows.append(["{}.{}".format(gid, f.get("id", "")), name, gid,
                             f.get("label") or f.get("id", ""), f.get("type") or "text"])
    return rows


def _sample_row_for(m, headers):
    """ONE FILLED sample row for ONE model (v0.13.1 field request):
    the model's default (Yara) profile values go into the model's own field
    columns, so the operator sees a complete real-world example and can use it
    directly (clear the status cell) or duplicate it. Cells the profile does
    not define stay as the classic placeholder."""
    name = m.get("display_name") or m.get("base_model") or "?"
    prof = default_profile_for(m)
    pdata = (prof or {}).get("data") or {}
    keys = set(model_field_keys(m))
    row = [SAMPLE_STATUS, "", name,
           "sample: {} — edit or delete freely".format(name),
           (prof or {}).get("name") or "", ""]
    for h in headers[len(FIXED_COLS):]:
        if h not in keys:
            row.append("(not used by this model)")
            continue
        val = str(pdata.get(h, "") or "").strip()
        row.append(val if val else "<fill-or-leave-empty>")
    return row


def write_template(path, models):
    """Write the batch TEMPLATE workbook (always regenerated from the CURRENT
    synced models — call again whenever models change).

    Sheet 'Batch'  : fixed columns + every field column of every model + ONE
                     FILLED sample row per model (Yara values when the model
                     has a default profile — marked `sample` in the status
                     column so the auto queue never consumes them).
    Sheet 'Fields' : what each dynamic column means and which model uses it.
    Returns the path."""
    headers = list(FIXED_COLS) + field_headers(models)
    rows = [headers]
    # one FILLED sample row per model (v0.13.1) — Yara settings when available
    for m in models or []:
        rows.append(_sample_row_for(m, headers))
    write_xlsx(path, rows, sheet="Batch")

    docs = [["column key", "used by model", "group", "field", "type"]]
    docs.extend(field_docs(models))
    # second sheet → write a sibling workbook (single-sheet writer) and merge
    _append_second_sheet(path, "Fields", docs)
    return path


def _append_second_sheet(path, sheet_name, rows):
    """Minimal multi-sheet support for the template: rewrite the workbook with
    two sheets (the writer is single-sheet; this merges part-by-part)."""
    import zipfile
    from xml.sax.saxutils import escape as _esc
    with zipfile.ZipFile(path) as z:
        parts = {n: z.read(n) for n in z.namelist()}
    wb = parts["xl/workbook.xml"].decode("utf-8")
    wb = wb.replace("</sheets>",
                    '<sheet name="{}" sheetId="2" r:id="rId2"/></sheets>'.format(_esc(sheet_name)))
    wb = wb.replace('sheetId="1"', 'sheetId="1"')  # keep first as-is
    parts["xl/workbook.xml"] = wb.encode("utf-8")
    rels = parts["xl/_rels/workbook.xml.rels"].decode("utf-8")
    rels = rels.replace("</Relationships>",
                        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/'
                        'officeDocument/2006/relationships/worksheet" '
                        'Target="worksheets/sheet2.xml"/></Relationships>')
    parts["xl/_rels/workbook.xml.rels"] = rels.encode("utf-8")
    ct = parts["[Content_Types].xml"].decode("utf-8")
    ct = ct.replace("</Types>",
                    '<Override PartName="/xl/worksheets/sheet2.xml" ContentType='
                    '"application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
    parts["[Content_Types].xml"] = ct.encode("utf-8")
    xml = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
           '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
           '<sheetData>']
    for ri, row in enumerate(rows, 1):
        cells = []
        for ci, val in enumerate(row):
            cells.append('<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{txt}</t></is></c>'.format(
                ref="{}{}".format(_col_letter_safe(ci), ri), txt=_esc("" if val is None else str(val))))
        xml.append('<row r="{}">{}</row>'.format(ri, "".join(cells)))
    xml.append("</sheetData></worksheet>")
    parts["xl/worksheets/sheet2.xml"] = "".join(xml).encode("utf-8")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in parts.items():
            z.writestr(name, data)


def _col_letter(idx):
    s = ""
    idx += 1
    while idx:
        idx, rem = divmod(idx - 1, 26)
        s = chr(65 + rem) + s
    return s


_col_letter_safe = _col_letter


class BatchFile:
    """A loaded batch workbook: headers + data rows as dicts keyed by header."""

    def __init__(self, path):
        self.path = str(path)
        name, rows = read_xlsx(self.path)
        self.sheet_name = name
        if not rows:
            raise BatchError("the batch file is empty (no header row)")
        self.headers = [(h or "").strip() for h in rows[0]]
        missing = [c for c in ("serial", "model", "status") if c not in self.headers]
        if missing:
            raise BatchError(
                "the file does not look like a batch file — missing column(s): {} "
                "(generate a template from the menu)".format(", ".join(missing)))
        self.rows = []
        for r in rows[1:]:
            if not any((c or "").strip() for c in r):
                continue  # completely empty line
            d = {}
            for i, h in enumerate(self.headers):
                d[h] = (r[i] if i < len(r) else "") or ""
            d["__rowno"] = len(self.rows) + 2  # 1-based sheet row (header is row 1)
            self.rows.append(d)

    # ---------------- state helpers ----------------
    def is_done(self, row):
        st = (row.get("status") or "").strip().lower()
        return st.startswith(STATUS_DONE_PREFIX) or st.startswith(STATUS_SKIPPED_PREFIX)

    def is_sample(self, row):
        """v0.13.1: template sample rows (status `sample — …`) — reference rows
        pre-filled with the Yara profile; never auto-consumed by the queue."""
        st = (row.get("status") or "").strip().lower()
        return st.startswith(STATUS_SAMPLE_PREFIX)

    def pending(self):
        """Rows not yet consumed (serial column still empty / status not done
        / NOT a template sample row — clear the sample's status cell to use it)."""
        return [r for r in self.rows
                if not self.is_done(r) and not self.is_sample(r)
                and not (r.get("serial") or "").strip()]

    def next_pending(self):
        p = self.pending()
        return p[0] if p else None

    def search(self, term):
        """Rows matching the term in ANY column (case-insensitive)."""
        t = (term or "").strip().lower()
        if not t:
            return list(self.rows)
        out = []
        for r in self.rows:
            for k, v in r.items():
                if k == "__rowno":
                    continue
                if t in (v or "").strip().lower():
                    out.append(r)
                    break
        return out

    # ---------------- write-back ----------------
    def mark_done(self, row, serial, model_name, note=""):
        """Consume the row: serial + model + status('done <utc>') IN THE FILE."""
        row["serial"] = (serial or "").strip().upper()
        row["model"] = model_name or ""
        import time as _t
        stamp = _t.strftime("%Y-%m-%d %H:%M:%S")
        row["status"] = "{} {}{}".format(STATUS_DONE_PREFIX, stamp, (" | " + note) if note else "")
        self.save()

    def mark_skipped(self, row, note):
        row["status"] = "{} {} — {}".format(STATUS_SKIPPED_PREFIX,
                                            _now(), note)
        self.save()

    def save(self):
        headers = [h for h in self.headers if h != "__rowno"]
        rows = [headers]
        for r in self.rows:
            rows.append([(r.get(h) or "") for h in headers])
        write_xlsx(self.path, rows, sheet=self.sheet_name or "Batch")

    # ---------------- recipe ----------------
    def recipe_for(self, model, row):
        """Build the apply-recipe for ONE row against ONE model.

        * columns unknown to the model's schema are IGNORED (per-model decision);
        * empty cells mean 'keep the modem's own default' (key not set);
        * a `profile` name resolves to that profile's full data instead
          (inline row fields then override it where non-empty);
        * returns (recipe dict, human note list). May return {} when the row
          defines nothing for this model."""
        data = {}
        notes = []
        pname = (row.get("profile") or "").strip()
        if pname:
            prof = _find_profile(model, pname)
            if prof:
                data.update(prof.get("data") or {})
                notes.append("profile '{}': {}".format(pname, "loaded"))
            else:
                notes.append("profile '{}' not found for this model — inline fields only".format(pname))
        schema_keys = set(model_field_keys(model))
        used = 0
        for k, v in row.items():
            if k in ("__rowno", "status", "serial", "model", "tag", "profile", "address"):
                continue
            if k not in schema_keys:
                continue
            val = cell_value(row, k)
            if val == "":
                continue
            data[k] = val
            used += 1
        if used:
            notes.append("{} inline field(s) applied".format(used))
        from .engine import recipe_from_profile
        recipe = recipe_from_profile(model, data)
        for w in recipe.get("wans") or []:
            w["partial"] = True  # never touch settings the row left empty
        return recipe, notes


def _find_profile(model, name):
    """Profiles live on the model dict from the synced DB (db.json entry)."""
    target = (name or "").strip().lower()
    for p in (model or {}).get("_profiles") or []:
        if (p.get("name") or "").strip().lower() == target:
            return p
    return None


def _now():
    import time as _t
    return _t.strftime("%Y-%m-%d %H:%M:%S")
