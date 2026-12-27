"""Small editable SVG primitives for two-column figures (183 mm; about 2 units per point)."""

from html import escape

INK = "#181819"
SUB = "#53565c"
HAIR = "#a9aaae"
SIGNAL = "#ae183e"
W = 1000


class Panel:
    def __init__(self, height, title, description):
        self.parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" '
            f'viewBox="0 0 {W} {height}" role="img" aria-labelledby="title desc">',
            f'<title id="title">{escape(title)}</title><desc id="desc">{escape(description)}</desc>',
            '<rect width="100%" height="100%" fill="white"/>',
            '<g font-family="Arial, Helvetica, sans-serif" fill="#181819">',
        ]

    def text(
        self, x, y, label, anchor="start", size=14, bold=False, color=INK, rotate=False
    ):
        tr = f' transform="rotate(-90 {x} {y})"' if rotate else ""
        self.parts.append(
            f'<text x="{x}" y="{y}" font-weight="{700 if bold else 400}" '
            f'font-size="{size}" fill="{color}" text-anchor="{anchor}"{tr}>{escape(str(label))}</text>'
        )

    def rule(self, x, y, x2, y2, color=HAIR, w=1.2, dash=""):
        ds = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(
            f'<line x1="{x}" y1="{y}" x2="{x2}" y2="{y2}" '
            f'stroke="{color}" stroke-width="{w}"{ds}/>'
        )

    def box(self, x, y, w, h, fill, edge="none", weight=1):
        if w < 0 or h < 0:
            raise ValueError("Negative extent")
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{edge}" stroke-width="{weight}"/>'
        )

    def triangle(self, x, y, color):
        self.parts.append(
            f'<path d="M{x} {y - 6}l6 11h-12Z" fill="{color}" stroke="white" stroke-width=".8"/>'
        )

    def round(self, x, y, color):
        self.parts.append(
            f'<circle cx="{x}" cy="{y}" r="7" fill="none" stroke="{color}" stroke-width="2.4"/>'
        )

    def svg(self):
        return "\n".join(self.parts + ["</g></svg>"]) + "\n"
