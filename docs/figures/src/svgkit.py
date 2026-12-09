"""Small SVG toolkit for consistent article figures, rendered to JPEG with headless Chromium."""
import html, os, math
from pathlib import Path

ROOT = Path(__file__).parent
REPO = ROOT.parents[2]          # repository root
OUT = ROOT.parent                # docs/figures
FONTS = ROOT / "node_modules" / "@fontsource"

def _ff(family, pkg, weight):
    p = FONTS / pkg / "files" / f"{pkg}-latin-{weight}-normal.woff2"
    return f"@font-face{{font-family:'{family}';src:url('file://{p}') format('woff2');font-weight:{weight};}}"

FONT_CSS = "".join([
    *[_ff("Inter", "inter", w) for w in (400, 500, 600, 700, 800)],
    *[_ff("JBMono", "jetbrains-mono", w) for w in (400, 600)],
    *[_ff("Grotesk", "space-grotesk", w) for w in (500, 700)],
])

# ---------------- palette ----------------
INK = "#14213D"
SLATE = "#475569"
MUTED = "#94A3B8"
PAPER = "#F7F6F2"
TEAL = "#0F766E"
AMBER = "#B45309"
RED = "#B91C1C"
INDIGO = "#3730A3"

KINDS = {
    #            fill       stroke    title     text
    "trusted":  ("#E5F2EF", "#0F766E", "#0B4F4A", "#1F3B38"),
    "untrusted": ("#EEF0F3", "#64748B", "#1E293B", "#334155"),
    "attack":   ("#FBE9E7", "#B91C1C", "#7F1D1D", "#5B1A1A"),
    "warn":     ("#FDF1DF", "#B45309", "#7C3A06", "#5C3410"),
    "crypto":   ("#ECEEFB", "#3730A3", "#28237A", "#2E2A66"),
    "neutral":  ("#FFFFFF", "#94A3B8", "#14213D", "#334155"),
    "ink":      ("#14213D", "#14213D", "#FFFFFF", "#CBD5E1"),
    "good":     ("#E7F4EA", "#15803D", "#14532D", "#1F3D2A"),
}

def esc(s):
    return html.escape(str(s), quote=True)


class SVG:
    def __init__(self, w, h, bg=PAPER):
        self.w, self.h, self.bg = w, h, bg
        self.el = []
        self.defs = []

    def add(self, s):
        self.el.append(s)

    # ---------- primitives ----------
    def rect(self, x, y, w, h, fill="none", stroke="none", sw=1.5, rx=10, dash=None, opacity=1):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" '
                 f'stroke="{stroke}" stroke-width="{sw}"{d} opacity="{opacity}"/>')

    def text(self, x, y, s, size=18, weight=400, fill=INK, anchor="start", family="Inter",
             ls=0, opacity=1, italic=False):
        st = ' font-style="italic"' if italic else ""
        self.add(f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" '
                 f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" '
                 f'letter-spacing="{ls}" opacity="{opacity}"{st} xml:space="preserve">{esc(s)}</text>')

    def line(self, x1, y1, x2, y2, stroke=MUTED, sw=1.5, dash=None, opacity=1):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" '
                 f'stroke-width="{sw}"{d} opacity="{opacity}"/>')

    def circle(self, cx, cy, r, fill="none", stroke="none", sw=1.5, opacity=1):
        self.add(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" stroke="{stroke}" '
                 f'stroke-width="{sw}" opacity="{opacity}"/>')

    def path(self, d, fill="none", stroke=INK, sw=1.5, dash=None, opacity=1, cap="round"):
        ds = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{ds} '
                 f'stroke-linecap="{cap}" stroke-linejoin="round" opacity="{opacity}"/>')

    # ---------- composites ----------
    def _marker(self, color):
        mid = "m" + color.strip("#")
        if mid not in "".join(self.defs):
            self.defs.append(
                f'<marker id="{mid}" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7" '
                f'markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" '
                f'fill="{color}"/></marker>')
        return mid

    def arrow(self, pts, color=INK, sw=2, dash=None, both=False, label=None, lx=None, ly=None,
              lsize=14, lcolor=None, lanchor="middle", lbg=True, lweight=500):
        mid = self._marker(color)
        d = "M" + " L".join(f"{x},{y}" for x, y in pts)
        ds = f' stroke-dasharray="{dash}"' if dash else ""
        start = f' marker-start="url(#{mid})"' if both else ""
        self.add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}"{ds} '
                 f'stroke-linejoin="round" marker-end="url(#{mid})"{start}/>')
        if label:
            if lx is None:
                (x1, y1), (x2, y2) = pts[0], pts[-1]
                lx, ly = (x1 + x2) / 2, (y1 + y2) / 2 - 8
            if lbg:
                wpx = len(label) * lsize * 0.56 + 12
                ox = {"middle": -wpx / 2, "start": -6, "end": -wpx + 6}[lanchor]
                self.rect(lx + ox, ly - lsize, wpx, lsize + 8, fill=self.bg, rx=4)
            self.text(lx, ly, label, size=lsize, weight=lweight, fill=lcolor or color, anchor=lanchor)

    def box(self, x, y, w, h, title=None, lines=(), kind="neutral", tsize=20, lsize=15,
            align="center", mono=False, rx=12, sw=1.8, dash=None, tweight=700, lgap=None,
            title_family="Inter", pad=18, valign="center"):
        fill, stroke, tcol, lcol = KINDS[kind]
        self.rect(x, y, w, h, fill=fill, stroke=stroke, sw=sw, rx=rx, dash=dash)
        lgap = lgap or lsize * 1.45
        n = len(lines)
        block = (tsize * 1.25 if title else 0) + n * lgap
        if valign == "center":
            ty = y + (h - block) / 2 + tsize * 0.95
        else:
            ty = y + pad + tsize * 0.9
        if align == "center":
            ax, anc = x + w / 2, "middle"
        else:
            ax, anc = x + pad, "start"
        if title:
            self.text(ax, ty, title, size=tsize, weight=tweight, fill=tcol, anchor=anc, family=title_family)
            ly = ty + tsize * 0.3 + lgap
        else:
            ly = ty
        for ln in lines:
            self.text(ax, ly, ln, size=lsize, weight=400, fill=lcol, anchor=anc,
                      family="JBMono" if mono else "Inter")
            ly += lgap

    def pill(self, x, y, s, kind="trusted", size=13, anchor="start", weight=600, h=None):
        fill, stroke, tcol, _ = KINDS[kind]
        w = len(s) * size * 0.62 + 20
        h = h or size + 12
        if anchor == "middle":
            x -= w / 2
        elif anchor == "end":
            x -= w
        self.rect(x, y, w, h, fill=fill, stroke=stroke, sw=1.2, rx=h / 2)
        self.text(x + w / 2, y + h / 2 + size * 0.36, s, size=size, weight=weight, fill=tcol, anchor="middle")
        return w

    def header(self, eyebrow, title, subtitle=None):
        self.rect(0, 0, self.w, 6, fill=TEAL, rx=0)
        self.text(64, 66, eyebrow.upper(), size=15, weight=700, fill=TEAL, ls=2.2)
        self.text(self.w - 64, 66, "TRUST STARTS IN SILICON", size=13, weight=600, fill=MUTED,
                  anchor="end", ls=2.4)
        self.text(64, 116, title, size=40, weight=700, family="Grotesk", fill=INK)
        if subtitle:
            self.text(64, 152, subtitle, size=19, weight=400, fill=SLATE)

    def footer(self, note=None, legend=None):
        y = self.h - 38
        self.line(64, y - 22, self.w - 64, y - 22, stroke="#DDDAD2", sw=1)
        if note:
            self.text(64, y + 4, note, size=14, fill=SLATE)
        if legend:
            x = self.w - 64
            for label, kind in reversed(legend):
                w = len(label) * 13 * 0.62 + 20
                x -= w
                self.pill(x, y - 14, label, kind=kind, size=13)
                x -= 10

    def lock_icon(self, cx, cy, s=1.0, color=TEAL, fill="none", sw=3, closed=True):
        bw, bh = 34 * s, 28 * s
        x, y = cx - bw / 2, cy - bh / 2 + 6 * s
        shackle_r = 11 * s
        lift = 0 if closed else 9 * s
        self.path(f"M{cx - shackle_r},{y - lift} v{-8 * s} a{shackle_r},{shackle_r} 0 0 1 {2 * shackle_r},0 "
                  f"v{8 * s + lift}", stroke=color, sw=sw)
        self.rect(x, y, bw, bh, fill=fill if fill != "none" else color, stroke=color, sw=sw, rx=5 * s)
        self.circle(cx, y + bh * 0.42, 3.6 * s, fill="#FFFFFF")
        self.rect(cx - 1.6 * s, y + bh * 0.42, 3.2 * s, 8 * s, fill="#FFFFFF", rx=1)

    def svg(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}"><defs>{"".join(self.defs)}</defs>'
                f'<rect width="100%" height="100%" fill="{self.bg}"/>{"".join(self.el)}</svg>')


def render(figs, outdir, scale=1.25, quality=92):
    """figs: list of (name, SVG). Writes JPEGs into outdir."""
    from playwright.sync_api import sync_playwright
    outdir = Path(outdir); outdir.mkdir(parents=True, exist_ok=True)
    tmp = ROOT / "_build"; tmp.mkdir(exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        for name, s in figs:
            f = tmp / f"{name}.html"
            f.write_text(f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{FONT_CSS}"
                         f"html,body{{margin:0;padding:0;background:{s.bg}}}</style></head>"
                         f"<body>{s.svg()}</body></html>")
            pg = b.new_page(viewport={"width": s.w, "height": s.h}, device_scale_factor=scale)
            pg.goto(f"file://{f}")
            pg.evaluate("document.fonts.ready")
            pg.wait_for_timeout(150)
            pg.screenshot(path=str(outdir / f"{name}.jpg"), type="jpeg", quality=quality,
                          clip={"x": 0, "y": 0, "width": s.w, "height": s.h})
            pg.close()
        b.close()
