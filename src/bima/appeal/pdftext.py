"""Unicode letters as PDF, with embedded fonts: the rupee sign and Devanagari.

The built-in PDF fonts cover Western European text only, so a letter with
"₹" or a Hindi line cannot be printed with them (`export._to_pdf_courier`,
the fallback). This writer embeds two small fonts instead and shapes the text
with HarfBuzz:

* **Noto Sans** (Latin, punctuation, the rupee sign), subset to 28 KB;
* **Noto Sans Devanagari**, subset to 161 KB, with every OpenType layout
  feature kept, because Devanagari is not a string of independent glyphs:
  the vowel sign ि is drawn *before* the consonant it follows, conjuncts such
  as क्ष are single glyphs, and marks sit on their base. A writer that mapped
  characters to glyphs one by one would print Hindi that looks broken to
  every reader of it. HarfBuzz does the shaping; this module only places the
  glyphs it returns.

Both fonts are SIL Open Font License 1.1 (``fonts/OFL.txt``); where they came
from, their hashes and the subsetting command are in ``fonts/fonts.json`` and
``scripts/build_pdf_fonts.py``. The Devanagari font is embedded only in a
letter that uses it, so an English letter stays about 20 KB.

**Text stays extractable.** Every glyph is drawn through its own character
code, and a ToUnicode table maps the codes of each shaped cluster back to the
cluster's characters in reading order (`_codes`), so copying a reordered
vowel sign or a conjunct gives back the Hindi the user wrote.

Needs ``uharfbuzz`` (one wheel, Apache-2.0, in ``requirements-demo.txt``).
Without it, `available()` says why and the caller falls back to Courier.
"""
from __future__ import annotations

import hashlib
import json
import struct
import unicodedata
import zlib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

FONT_DIR = Path(__file__).with_name("fonts")
LATIN_FONT = "NotoSans-Regular-subset.ttf"
DEVANAGARI_FONT = "NotoSansDevanagari-Regular-subset.ttf"

PAGE_W, PAGE_H = 595, 842          # A4 in points
MARGIN = 60
FONT_SIZE = 10
#: Line spacing. Latin-only letters keep the Courier writer's 13 pt (55 lines
#: a page); a letter with Devanagari gets 16 pt, because its vowel signs reach
#: well above and below the Latin line and would touch at 13.
LEADING_LATIN = 13
LEADING_DEVANAGARI = 16
TEXT_WIDTH = PAGE_W - 2 * MARGIN   # 475 pt

#: Devanagari, Devanagari Extended, Vedic Extensions.
_DEVANAGARI = ((0x0900, 0x097F), (0xA8E0, 0xA8FF), (0x1CD0, 0x1CFF))
#: Characters that belong to whichever run they sit in: joiners, the dotted
#: circle, and the space (so a Hindi sentence is shaped as one run).
_NEUTRAL = {0x200B, 0x200C, 0x200D, 0x25CC, 0x0020, 0x00A0}
REPLACEMENT = "�"


def _is_devanagari(cp: int) -> bool:
    return any(lo <= cp <= hi for lo, hi in _DEVANAGARI)


@lru_cache(maxsize=1)
def available() -> tuple[bool, str]:
    """(True, "") when the embedded-font writer can run, else (False, why)."""
    try:
        import uharfbuzz  # noqa: F401
    except ImportError:
        return False, ("uharfbuzz is not installed (pip install -r "
                       "requirements-demo.txt), so the PDF uses the built-in "
                       "Courier font")
    record_path = FONT_DIR / "fonts.json"
    if not record_path.exists():
        return False, f"{record_path.name} is missing from {FONT_DIR}"
    record = json.loads(record_path.read_text(encoding="utf-8"))
    for name in (LATIN_FONT, DEVANAGARI_FONT):
        path = FONT_DIR / name
        if not path.exists():
            return False, f"the font {name} is missing from {FONT_DIR}"
        want = record["fonts"][name]["sha256"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != want:
            return False, f"the font {name} failed its hash check"
    return True, ""


# ------------------------------------------------------------------ fonts


class _Font:
    """One embedded TrueType font: shaping, metrics, and what was used."""

    def __init__(self, name: str, resource: str) -> None:
        import uharfbuzz as hb
        self.name = name
        self.resource = resource                    # "F1", "F2"
        self.data = (FONT_DIR / name).read_bytes()
        self.face = hb.Face(hb.Blob(self.data))
        self.font = hb.Font(self.face)
        self.upem = self.face.upem
        self._hb = hb
        self.cids: list[tuple[int, str]] = []       # CID n is cids[n - 1]: (gid, text)
        self.cid_of: dict[tuple[int, str], int] = {}
        self.nominal: dict[int, str] = {}           # gid -> the one char it draws
        for cp in sorted(self.face.unicodes):
            gid = self.font.get_nominal_glyph(cp)
            if gid is not None and gid not in self.nominal:
                self.nominal[gid] = chr(cp)

    def has(self, ch: str) -> bool:
        return self.font.get_nominal_glyph(ord(ch)) is not None

    def table(self, tag: str) -> bytes:
        return self.face.reference_table(tag).data

    def metrics(self) -> dict:
        head, hhea, os2 = self.table("head"), self.table("hhea"), self.table("OS/2")
        x_min, y_min, x_max, y_max = struct.unpack(">hhhh", head[36:44])
        ascent, descent = struct.unpack(">hh", hhea[4:8])
        version = struct.unpack(">H", os2[0:2])[0]
        cap = struct.unpack(">h", os2[88:90])[0] if version >= 2 else ascent
        k = 1000 / self.upem
        return {"bbox": [round(v * k) for v in (x_min, y_min, x_max, y_max)],
                "ascent": round(ascent * k), "descent": round(descent * k),
                "cap_height": round(cap * k)}

    def advance(self, gid: int) -> int:
        return self.font.get_glyph_h_advance(gid)

    def shape(self, text: str, devanagari: bool) -> list[tuple[int, int, int, int, int]]:
        """[(gid, x_advance, x_offset, y_offset, cluster)] in font units."""
        buf = self._hb.Buffer()
        buf.add_str(text)
        buf.direction = "ltr"
        if devanagari:
            buf.script = "Deva"
            buf.language = "hi"
        else:
            buf.guess_segment_properties()
        self._hb.shape(self.font, buf, {})
        return [(i.codepoint, p.x_advance, p.x_offset, p.y_offset, i.cluster)
                for i, p in zip(buf.glyph_infos, buf.glyph_positions, strict=True)]


@dataclass
class _Cluster:
    font: _Font
    text: str
    glyphs: list[tuple[int, int, int, int]]     # gid, x_advance, x_off, y_off

    @property
    def advance(self) -> int:
        return sum(g[1] for g in self.glyphs)

    @property
    def simple(self) -> bool:
        """One glyph, drawn where its own width says, that is exactly the
        character it stands for: it can join a plain ``Tj`` string."""
        if len(self.glyphs) != 1:
            return False
        gid, adv, xo, yo = self.glyphs[0]
        return (xo == 0 and yo == 0 and adv == self.font.advance(gid)
                and self.font.nominal.get(gid) == self.text)


class _Layout:
    """Shapes lines into clusters, measures and wraps them."""

    def __init__(self) -> None:
        self.latin = _Font(LATIN_FONT, "F1")
        self.deva = _Font(DEVANAGARI_FONT, "F2")
        self.unsupported: list[str] = []
        self._clusters: dict[str, tuple[_Cluster, ...]] = {}

    def clean(self, text: str) -> str:
        out = []
        for ch in text.replace("\t", "    "):
            cp = ord(ch)
            if ch == "\n" or cp in _NEUTRAL or _is_devanagari(cp):
                out.append(ch)
            elif not ch.isprintable():
                out.append(" ")
            elif self.latin.has(ch) or self.deva.has(ch):
                out.append(ch)
            else:
                if ch not in self.unsupported:
                    self.unsupported.append(ch)
                out.append(REPLACEMENT)
        return "".join(out)

    def runs(self, line: str) -> list[tuple[_Font, str]]:
        """Split a line into runs of one font. Neutral characters join the
        run they sit in, so "बीमा लोकपाल" is shaped as one Devanagari run."""
        runs: list[list] = []
        for ch in line:
            cp = ord(ch)
            if cp in _NEUTRAL and runs:
                runs[-1][1] += ch
                continue
            if _is_devanagari(cp) or cp in _NEUTRAL - {0x0020, 0x00A0}:
                font = self.deva
            elif self.latin.has(ch):
                font = self.latin
            else:
                font = self.deva if self.deva.has(ch) else self.latin
            if runs and runs[-1][0] is font:
                runs[-1][1] += ch
            else:
                runs.append([font, ch])
        return [(f, t) for f, t in runs]

    def clusters(self, line: str) -> tuple[_Cluster, ...]:
        """The line shaped into clusters (memoised: wrapping measures the
        same prefixes many times)."""
        if line in self._clusters:
            return self._clusters[line]
        out: list[_Cluster] = []
        for font, text in self.runs(line):
            glyphs = font.shape(text, devanagari=font is self.deva)
            starts = sorted({g[4] for g in glyphs})
            ends = {s: (starts[i + 1] if i + 1 < len(starts) else len(text))
                    for i, s in enumerate(starts)}
            current: _Cluster | None = None
            current_start = -1
            for gid, adv, xo, yo, cl in glyphs:
                if current is None or cl != current_start:
                    current = _Cluster(font, text[cl:ends[cl]], [])
                    current_start = cl
                    out.append(current)
                current.glyphs.append((gid, adv, xo, yo))
        self._clusters[line] = tuple(out)
        return self._clusters[line]

    def width(self, line: str) -> float:
        """Width in points at FONT_SIZE."""
        return sum(c.advance * FONT_SIZE / c.font.upem for c in self.clusters(line))

    def wrap(self, line: str, width: float = TEXT_WIDTH) -> list[str]:
        """Break at spaces, keeping the indentation on continuation lines (and
        a hanging indent under "- " items), as the Courier writer does. A word
        wider than the line is split between clusters, never dropped."""
        if self.width(line) <= width:
            return [line]
        indent = line[: len(line) - len(line.lstrip(" "))]
        hang = indent + ("    " if line.lstrip().startswith("- ") else "")
        out: list[str] = []
        current = indent
        for word in line.split():
            sep = " " if current.strip() else ""
            if self.width(current + sep + word) <= width:
                current += sep + word
                continue
            if current.strip():
                out.append(current)
                current = hang
            while self.width(current + word) > width:
                cut = self._fit(current, word, width)
                out.append(current + word[:cut])
                word = word[cut:]
                current = hang
            current += word
        if current.strip():
            out.append(current)
        return out

    def _fit(self, prefix: str, word: str, width: float) -> int:
        """The longest head of ``word`` that fits after ``prefix``, cut only
        before a character that starts a new cluster (never before a mark)."""
        best = 1
        for i in range(1, len(word)):
            if unicodedata.category(word[i]).startswith("M") or word[i - 1] == "्":
                continue
            if self.width(prefix + word[:i]) > width:
                break
            best = i
        return best


# -------------------------------------------------------------------- pdf


def _hex(code: int) -> str:
    return f"{code:04X}"


def _utf16(text: str) -> str:
    return text.encode("utf-16-be").hex().upper()


def _stream(body: bytes, extra: str = "") -> bytes:
    packed = zlib.compress(body, 9)
    return (f"<< /Length {len(packed)} /Filter /FlateDecode{extra} >>\nstream\n"
            .encode() + packed + b"\nendstream")


def _to_unicode_cmap(font: _Font) -> bytes:
    lines = ["/CIDInit /ProcSet findresource begin", "12 dict begin", "begincmap",
             "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def",
             "/CMapName /Adobe-Identity-UCS def", "/CMapType 2 def",
             "1 begincodespacerange", "<0000> <FFFF>", "endcodespacerange"]
    items = [(cid, text) for cid, (_, text) in enumerate(font.cids, start=1)]
    for i in range(0, len(items), 100):
        block = items[i:i + 100]
        lines.append(f"{len(block)} beginbfchar")
        lines += [f"<{_hex(c)}> <{_utf16(t)}>" for c, t in block]
        lines.append("endbfchar")
    lines += ["endcmap", "CMapName currentdict /CMap defineresource pop", "end", "end"]
    return "\n".join(lines).encode("ascii")


def _pieces(text: str, n: int) -> list[str]:
    """Split a cluster's characters over its n glyphs, in drawing order, so
    that the glyphs' texts joined are exactly the cluster's text.

    Drawing order is not reading order in Devanagari (the vowel sign of शि is
    drawn first), so the split is by position, not by which glyph draws
    which character: what matters is that copying the text gives back what
    was written. A glyph left over (more glyphs than characters) maps to an
    empty string.
    """
    if n >= len(text):
        return list(text) + [""] * (n - len(text))
    return list(text[: n - 1]) + [text[n - 1:]]


def _codes(font: _Font, cluster: _Cluster) -> list[int]:
    """The character codes (CIDs) that draw a cluster.

    Each distinct (glyph, text) pair gets its own CID, mapped to the glyph by
    the CIDToGIDMap and to the text by the ToUnicode table. A glyph used with
    two different texts (the same vowel-sign glyph in two clusters) therefore
    gets two CIDs, and every cluster copies out exactly, with no reliance on
    ``/ActualText``, which several readers ignore and MuPDF repeats a mark of.
    """
    out = []
    for (gid, _, _, _), text in zip(cluster.glyphs,
                                    _pieces(cluster.text, len(cluster.glyphs)),
                                    strict=True):
        key = (gid, text)
        if key not in font.cid_of:
            font.cids.append(key)
            font.cid_of[key] = len(font.cids)
        out.append(font.cid_of[key])
    return out


def _content(layout: _Layout, lines: list[str], leading: float) -> bytes:
    """One page's content stream."""
    ops: list[str] = ["BT"]
    y = PAGE_H - MARGIN - FONT_SIZE
    for line in lines:
        x = float(MARGIN)
        pending: list[str] = []          # codes of a plain Tj string
        pending_font: _Font | None = None

        def flush() -> None:
            nonlocal pending, pending_font
            if pending:
                ops.append(f"<{''.join(pending)}> Tj")
            pending, pending_font = [], None

        for cluster in layout.clusters(line):
            font = cluster.font
            codes = _codes(font, cluster)
            k = FONT_SIZE / font.upem
            if cluster.simple:
                if pending_font is not font:
                    flush()
                    ops.append(f"/{font.resource} {FONT_SIZE} Tf")
                    ops.append(f"1 0 0 1 {x:.3f} {y:.3f} Tm")
                    pending_font = font
                pending.append(_hex(codes[0]))
                x += cluster.advance * k
                continue
            # Shaped: each glyph placed where HarfBuzz put it.
            flush()
            ops.append(f"/{font.resource} {FONT_SIZE} Tf")
            for (_, adv, xo, yo), code in zip(cluster.glyphs, codes, strict=True):
                ops.append(f"1 0 0 1 {x + xo * k:.3f} {y + yo * k:.3f} Tm "
                           f"<{_hex(code)}> Tj")
                x += adv * k
        flush()
        y -= leading
    ops.append("ET")
    return "\n".join(ops).encode("ascii")


def to_pdf(text: str) -> tuple[bytes, list[str]]:
    """The letter as A4 pages of 10-point Noto Sans (and Noto Sans Devanagari
    where the letter has Hindi). Returns ``(pdf bytes, characters neither
    font has)``; each such character prints as U+FFFD and is listed."""
    layout = _Layout()
    clean = layout.clean(text.rstrip("\n"))
    devanagari = any(_is_devanagari(ord(c)) for c in clean)
    leading = LEADING_DEVANAGARI if devanagari else LEADING_LATIN
    rows = int((PAGE_H - 2 * MARGIN) / leading)
    lines: list[str] = []
    for line in clean.split("\n"):
        lines.extend(layout.wrap(line))
    pages = [lines[i:i + rows] for i in range(0, len(lines), rows)] or [[]]
    contents = [_content(layout, p, leading) for p in pages]

    fonts = [f for f in (layout.latin, layout.deva) if f.cids]
    objects: list[bytes] = []          # object n is objects[n - 1]

    def add(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    add(b"")                           # 1: catalog, filled in below
    add(b"")                           # 2: page tree, filled in below
    font_refs: dict[str, int] = {}
    for font in fonts:
        m = font.metrics()
        file_id = add(_stream(font.data, f" /Length1 {len(font.data)}"))
        base = font.name.removesuffix(".ttf").replace("-subset", "")
        desc_id = add(
            (f"<< /Type /FontDescriptor /FontName /{base} /Flags 32 "
             f"/FontBBox [{' '.join(map(str, m['bbox']))}] /ItalicAngle 0 "
             f"/Ascent {m['ascent']} /Descent {m['descent']} "
             f"/CapHeight {m['cap_height']} /StemV 80 /FontFile2 {file_id} 0 R >>")
            .encode())
        k = 1000 / font.upem
        widths = " ".join(f"{cid} [{round(font.advance(gid) * k)}]"
                          for cid, (gid, _) in enumerate(font.cids, start=1))
        cid_to_gid = add(_stream(b"\0\0" + b"".join(
            struct.pack(">H", gid) for gid, _ in font.cids)))
        cid_id = add(
            (f"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /{base} "
             f"/CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> "
             f"/FontDescriptor {desc_id} 0 R /W [{widths}] "
             f"/CIDToGIDMap {cid_to_gid} 0 R >>").encode())
        cmap_id = add(_stream(_to_unicode_cmap(font)))
        font_refs[font.resource] = add(
            (f"<< /Type /Font /Subtype /Type0 /BaseFont /{base} /Encoding /Identity-H "
             f"/DescendantFonts [{cid_id} 0 R] /ToUnicode {cmap_id} 0 R >>").encode())

    resources = " ".join(f"/{r} {i} 0 R" for r, i in font_refs.items())
    page_ids = []
    for body in contents:
        content_id = add(_stream(body))
        page_ids.append(add(
            (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_W} {PAGE_H}] "
             f"/Resources << /Font << {resources} >> >> /Contents {content_id} 0 R >>")
            .encode()))
    objects[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    kids = " ".join(f"{i} 0 R" for i in page_ids)
    objects[1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode()

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref_at = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_at}\n%%EOF\n").encode()
    return bytes(out), layout.unsupported
