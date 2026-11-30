"""学会スライド 王道デザイン — python-pptx でルール通りのスライドを組むライブラリ。

使い方（最小例）:

    import sys; sys.path.insert(0, "<このファイルのあるフォルダ>")
    from oudou import Deck
    d = Deck(logo="logo.png")              # ロゴは任意（無ければ空ける）
    d.cover(title="演題名を\\n語句の切れ目で改行", authors="○演者 A¹、共同 B²",
            affiliations="¹○○大学 消化器内科　²○○病院", event="第○回 ○○学会\\n2026年○月○日　○○会場")
    d.coi(["演題発表に関連し、開示すべき COI 関係にある企業などはありません。"])
    d.text("背景", ["既知のこと 1", "既知のこと 2", "未解決の問題 {b:強調}"])
    d.save("out.pptx")

本文中のインライン記法:
    {b:文字}   青で強調          {r:文字}  赤で強調（1 か所だけ）
    {n:44.4}   数字を 2 段大きく   {bn:44.4} 青い数字を 2 段大きく
    {y:文字}   黄（内視鏡スタイルだけ）
    行頭 "- "  箇条書き（・）     "\\n" 手動改行（同じ段落内）

寸法はすべて PowerPoint ワイド画面 33.87 × 19.05 cm 基準の cm。
"""
from __future__ import annotations

import copy
import re
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Cm, Emu, Pt

# ---------------------------------------------------------------- tokens
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BLACK = RGBColor(0x00, 0x00, 0x00)
BLUE = RGBColor(0x1F, 0x5A, 0xA6)
RED = RGBColor(0xD7, 0x00, 0x0F)
YELLOW_ENDO = RGBColor(0xF2, 0xC7, 0x44)
COLORS = {"white": WHITE, "black": BLACK, "blue": BLUE, "red": RED, "yellow": YELLOW_ENDO}

STEPS = [14, 18, 22, 26, 32, 40, 48]  # 7 段階だけ
FONT_JA = "BIZ UDPゴシック"
FONT_LATIN = "Arial"

SLIDE_W, SLIDE_H = 33.867, 19.05
MARGIN = 2.0
TITLE_TOP = 1.3
DIVIDER_TOP = 3.6
DIVIDER_W = 29.9
CONTENT_TOP = 4.6
CONTENT_BOTTOM = 17.1          # 注記行（17.7）の手前
FOOTER_TOP = 17.7
BLOCK_GAP = 0.9
LOGO_BOX = (0.3, 17.3, 8.9, 1.2)
BODY_W = SLIDE_W - 2 * MARGIN  # 29.87

PT_CM = 2.54 / 72


def step(size: int, n: int) -> int:
    """文字サイズの階段を n 段上げ下げする。"""
    if size not in STEPS:  # 24pt（メッセージ行）・36pt（タイトル）はトークン上の例外
        size = min(STEPS, key=lambda v: abs(v - size))
    i = STEPS.index(size) + n
    return STEPS[max(0, min(len(STEPS) - 1, i))]


# ---------------------------------------------------------------- text helpers
_TOKEN = re.compile(r"\{(b|r|n|bn|rn|y|yn):([^{}]*)\}")


def parse_runs(text: str, base_color: RGBColor, base_size: int):
    """インライン記法を (text, color, size) の列に分解する。"""
    runs, pos = [], 0
    for m in _TOKEN.finditer(text):
        if m.start() > pos:
            runs.append((text[pos:m.start()], base_color, base_size))
        kind, body = m.group(1), m.group(2)
        color = {"b": BLUE, "bn": BLUE, "r": RED, "rn": RED, "y": YELLOW_ENDO, "yn": YELLOW_ENDO}.get(kind, base_color)
        size = step(base_size, 2) if kind.endswith("n") else base_size
        runs.append((body, color, size))
        pos = m.end()
    if pos < len(text):
        runs.append((text[pos:], base_color, base_size))
    return runs


def plain(text: str) -> str:
    return _TOKEN.sub(lambda m: m.group(2), text)


def est_width_cm(text: str, size_pt: float) -> float:
    """1 行の幅の概算（全角 1em、半角 0.58em）。"""
    em = sum(1.0 if ord(c) > 0x2E7F else 0.58 for c in plain(text))
    return em * size_pt * PT_CM


def _set_font(run, size: int, color: RGBColor, bold=False, italic=False):
    f = run.font
    f.size = Pt(size)
    f.bold = bold
    f.italic = italic
    f.color.rgb = color
    f.name = FONT_LATIN
    rPr = run._r.get_or_add_rPr()
    for tag in ("a:ea", "a:cs"):
        el = rPr.find(qn(tag))
        if el is None:
            el = etree.SubElement(rPr, qn(tag))
        el.set("typeface", FONT_JA if tag == "a:ea" else FONT_LATIN)


def _no_autofit(tf, wrap: bool):
    tf.word_wrap = wrap
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = tf.margin_right = Cm(0)
    tf.margin_top = tf.margin_bottom = Cm(0)


def _bullet(paragraph, size: int):
    pPr = paragraph._p.get_or_add_pPr()
    indent = int(Cm(size * PT_CM * 1.0))
    pPr.set("marL", str(indent))
    pPr.set("indent", str(-indent))
    for tag in ("a:buNone", "a:buChar", "a:buAutoNum"):
        el = pPr.find(qn(tag))
        if el is not None:
            pPr.remove(el)
    bf = pPr.find(qn("a:buFont"))
    if bf is None:
        bf = etree.SubElement(pPr, qn("a:buFont"))
    bf.set("typeface", FONT_JA)
    bu = etree.SubElement(pPr, qn("a:buChar"))
    bu.set("char", "・")


def fill_text(tf, paragraphs, size: int, color=BLACK, align=PP_ALIGN.LEFT,
              line_spacing=1.5, space_after_pt=0):
    """paragraphs: 文字列のリスト。'- ' で始まると箇条書き、'\\n' は段落内改行。"""
    first = True
    for para in paragraphs:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.alignment = align
        p.line_spacing = line_spacing
        if space_after_pt:
            p.space_after = Pt(space_after_pt)
        text = para
        if text.startswith("- "):
            text = text[2:]
            _bullet(p, size)
        lines = text.split("\n")
        for li, line in enumerate(lines):
            if li > 0:
                br = etree.SubElement(p._p, qn("a:br"))
                br_rpr = etree.SubElement(br, qn("a:rPr"))
                br_rpr.set("sz", str(size * 100))
            for t, c, s in parse_runs(line, color, size):
                r = p.add_run()
                r.text = t
                _set_font(r, s, c)


def count_lines(paragraphs) -> int:
    return sum(len(p.split("\n")) for p in paragraphs)


def block_height_cm(paragraphs, size: int, line_spacing=1.5) -> float:
    h = 0.0
    for para in paragraphs:
        for line in para.split("\n"):
            biggest = max([s for _, _, s in parse_runs(line, BLACK, size)] or [size])
            h += biggest * line_spacing * PT_CM
    return h


# ---------------------------------------------------------------- shapes
def _line_props(shape, color=BLACK, width_pt=1.0):
    shape.line.color.rgb = color
    shape.line.width = Pt(width_pt)


def _no_shadow(shape):
    """既定のシェイプスタイル（影・文字色の参照）を外す。影は仕切り線だけ。"""
    st = shape._element.find(qn("p:style"))
    if st is not None:
        shape._element.remove(st)
    spPr = shape._element.spPr
    if spPr.find(qn("a:effectLst")) is None:
        etree.SubElement(spPr, qn("a:effectLst"))


def add_rect(slide, x, y, w, h, fill=None, line=BLACK, line_pt=1.0):
    s = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Cm(x), Cm(y), Cm(w), Cm(h))
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        _line_props(s, line, line_pt)
    _no_shadow(s)
    s.text_frame.text = ""
    return s


def add_line(slide, x1, y1, x2, y2, color=BLACK, width_pt=1.0, arrow=False):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Cm(x1), Cm(y1), Cm(x2), Cm(y2))
    st = c._element.find(qn("p:style"))
    if st is not None:
        c._element.remove(st)
    c.line.color.rgb = color
    c.line.width = Pt(width_pt)
    if arrow:
        ln = c.line._get_or_add_ln()
        tail = etree.SubElement(ln, qn("a:tailEnd"))
        tail.set("type", "triangle")
        tail.set("w", "med")
        tail.set("len", "med")
    return c


def add_text(slide, x, y, w, h, paragraphs, size, color=BLACK, align=PP_ALIGN.LEFT,
             anchor=MSO_ANCHOR.TOP, wrap=False, line_spacing=1.5, name=None):
    tb = slide.shapes.add_textbox(Cm(x), Cm(y), Cm(w), Cm(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    _no_autofit(tf, wrap)
    tf.vertical_anchor = anchor
    if isinstance(paragraphs, str):
        paragraphs = [paragraphs]
    fill_text(tf, paragraphs, size, color, align, line_spacing)
    return tb


# ---------------------------------------------------------------- deck
class Deck:
    """王道デザインのデッキ。

    logo: 所属ロゴ画像のパス（3 枚目以降の左下に入る）。None なら空ける。
    aspect: "16:9"（既定）か "4:3"（学会指定時のみ）。
    """

    def __init__(self, logo: str | None = None, aspect: str = "16:9"):
        global SLIDE_W, BODY_W
        self.prs = Presentation()
        if aspect == "4:3":
            SLIDE_W = 25.4
        else:
            SLIDE_W = 33.867
        BODY_W = SLIDE_W - 2 * MARGIN
        self.prs.slide_width = Cm(SLIDE_W)
        self.prs.slide_height = Cm(SLIDE_H)
        self.logo = logo
        self.count = 0
        self._prepare_master()

    # -- master / layouts --------------------------------------------
    def _prepare_master(self):
        """マスターとレイアウトのページ番号・タイトル位置を王道の位置に直す。"""
        master = self.prs.slide_master
        for layout_or_master in [master, *self.prs.slide_layouts]:
            for ph in layout_or_master.placeholders:
                t = ph.placeholder_format.type
                if t == 13:  # slide number
                    ph.left, ph.top = Cm(SLIDE_W - MARGIN - 3.0), Cm(FOOTER_TOP)
                    ph.width, ph.height = Cm(3.0), Cm(0.8)
                    tf = ph.text_frame
                    _no_autofit(tf, False)
                    for p in tf.paragraphs:
                        p.alignment = PP_ALIGN.RIGHT
                        for r in p.runs:
                            _set_font(r, 14, BLACK)
                    self._style_lststyle(ph, 14)
                elif t in (1, 3):  # title
                    ph.left, ph.top = Cm(MARGIN), Cm(TITLE_TOP)
                    ph.width, ph.height = Cm(BODY_W), Cm(2.0)
        self.layout_title = self.prs.slide_layouts[5]   # Title Only
        self.layout_blank = self.prs.slide_layouts[6]   # Blank

    @staticmethod
    def _style_lststyle(ph, size):
        txBody = ph._element.find(qn("p:txBody"))
        lst = txBody.find(qn("a:lstStyle"))
        if lst is None:
            lst = etree.SubElement(txBody, qn("a:lstStyle"))
        for c in list(lst):
            lst.remove(c)
        lvl = etree.SubElement(lst, qn("a:lvl1pPr"))
        lvl.set("algn", "r")
        d = etree.SubElement(lvl, qn("a:defRPr"))
        d.set("sz", str(size * 100))
        sf = etree.SubElement(d, qn("a:solidFill"))
        etree.SubElement(sf, qn("a:srgbClr")).set("val", "000000")
        etree.SubElement(d, qn("a:latin")).set("typeface", FONT_LATIN)
        etree.SubElement(d, qn("a:ea")).set("typeface", FONT_JA)

    def _add_slide_number(self, slide):
        """レイアウトのスライド番号プレースホルダをスライドに複製（自動で番号が入る）。"""
        for ph in slide.slide_layout.placeholders:
            if ph.placeholder_format.type == 13:
                el = copy.deepcopy(ph._element)
                slide.shapes._spTree.append(el)
                return

    # -- frame parts ---------------------------------------------------
    def _new(self, title: str | None, logo=True, number=True, notes=None, background=None):
        self.count += 1
        if title is None:
            slide = self.prs.slides.add_slide(self.layout_blank)
        else:
            slide = self.prs.slides.add_slide(self.layout_title)
            ph = slide.shapes.title
            tf = ph.text_frame
            _no_autofit(tf, False)
            tf.vertical_anchor = MSO_ANCHOR.TOP
            tf.text = ""
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            p.line_spacing = 1.0
            r = p.add_run()
            r.text = title
            _set_font(r, 36, BLACK)  # slide-title トークン（36pt、7 段階外の固定値）
            ph.left, ph.top, ph.width, ph.height = Cm(MARGIN), Cm(TITLE_TOP), Cm(BODY_W), Cm(2.0)
            self._divider(slide)
        if background is not None:
            bg = slide.background.fill
            bg.solid()
            bg.fore_color.rgb = background
        if logo and self.logo:
            self._logo(slide)
        if number:
            self._add_slide_number(slide)
        if notes:
            slide.notes_slide.notes_text_frame.text = notes
        return slide

    def _divider(self, slide):
        w = min(DIVIDER_W, BODY_W)
        c = add_line(slide, MARGIN, DIVIDER_TOP, MARGIN + w, DIVIDER_TOP, BLACK, 1.5)
        c.name = "Divider"
        spPr = c._element.spPr
        eff = etree.SubElement(spPr, qn("a:effectLst"))
        sh = etree.SubElement(eff, qn("a:outerShdw"))
        sh.set("blurRad", str(int(Pt(3))))
        sh.set("dist", str(int(Pt(1.5))))
        sh.set("dir", "5400000")
        sh.set("algn", "t")
        sh.set("rotWithShape", "0")
        clr = etree.SubElement(sh, qn("a:srgbClr"))
        clr.set("val", "000000")
        etree.SubElement(clr, qn("a:alpha")).set("val", "18000")

    def _logo(self, slide):
        from PIL import Image
        x, y, bw, bh = LOGO_BOX
        with Image.open(self.logo) as im:
            iw, ih = im.size
        scale = min(bw / iw, bh / ih)
        w, h = iw * scale, ih * scale
        pic = slide.shapes.add_picture(self.logo, Cm(x), Cm(y + (bh - h) / 2), Cm(w), Cm(h))
        pic.name = "Logo"

    def _footer(self, slide, caption=None, citations=None):
        if caption:
            add_text(slide, 10.5, FOOTER_TOP, 17.0, 0.8, [caption], 14, name="Caption")
        if citations:
            n = len(citations)
            y = FOOTER_TOP - 0.75 * n
            tb = slide.shapes.add_textbox(Cm(SLIDE_W - MARGIN - 17.0), Cm(y), Cm(17.0), Cm(0.75 * n))
            tb.name = "Citations"
            tf = tb.text_frame
            _no_autofit(tf, False)
            for i, cit in enumerate(citations):
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                p.alignment = PP_ALIGN.RIGHT
                p.line_spacing = 1.0
                author, journal, year = cit
                for t, it in ((f"{author}, et al. ", False), (journal, True), (f" {year}", False)):
                    r = p.add_run()
                    r.text = t
                    _set_font(r, 14, BLACK, bold=it, italic=it)

    def _message(self, slide, message, y=15.4):
        if message:
            # message トークン（24pt、7 段階外の固定値）。図表の下に中央揃え 1 行
            add_text(slide, MARGIN, y, BODY_W, 1.3, [message], 24, align=PP_ALIGN.CENTER,
                     name="Message")

    # -- slide types ---------------------------------------------------
    def cover(self, title: str, authors: str, affiliations: str = "", event: str = "",
              notes: str | None = None, title_size: int = 48):
        """表紙。演題名 48pt 中央（3 行まで、長ければ title_size=40）。ロゴ・番号なし。"""
        s = self._new(None, logo=False, number=False, notes=notes)
        if event:
            add_text(s, SLIDE_W - MARGIN - 14.0, 0.8, 14.0, 1.6, event.split("\n"), 14,
                     align=PP_ALIGN.RIGHT, line_spacing=1.3, name="Event")
        tlines = title.split("\n")
        th = len(tlines) * title_size * 1.4 * PT_CM
        top = max(3.0, 8.2 - th / 2)
        add_text(s, MARGIN, top, BODY_W, th, ["\n".join(tlines)], title_size,
                 align=PP_ALIGN.CENTER, line_spacing=1.4, name="CoverTitle")
        meta = [authors] + ([affiliations] if affiliations else [])
        mh = block_height_cm(meta, 22)
        add_text(s, MARGIN, top + th + 1.6, BODY_W, mh, meta, 22, align=PP_ALIGN.CENTER,
                 name="CoverMeta")
        return s

    def coi(self, lines, title="COI 開示", notes=None):
        """COI 開示。ロゴなし。"""
        s = self._new(title, logo=False, notes=notes)
        self._place_blocks(s, [lines], "upper")
        return s

    def text(self, title, *blocks, placement="upper", caption=None, citations=None, notes=None):
        """本文だけのスライド（メッセージ行なし）。

        blocks: 段落リストを 1 つ以上。ブロック間は 0.9cm。
        placement: "top" / "upper"（既定、余白を上 1：下 2）/ "center"。
        本文が合計 3 行以下なら自動で 26→32pt に上げる。
        """
        if len(blocks) == 1 and isinstance(blocks[0], str):
            blocks = ([blocks[0]],)
        s = self._new(title, notes=notes)
        self._place_blocks(s, list(blocks), placement)
        self._footer(s, caption, citations)
        return s

    def two_column(self, title, left_head, left, right_head, right, caption=None,
                   citations=None, notes=None):
        """左右 2 列（例: 登録基準 / 除外基準）。見出しは文字だけ（枠や塗りなし）。"""
        s = self._new(title, notes=notes)
        colw = (BODY_W - 1.2) / 2
        size = 22
        for i, (head, body) in enumerate(((left_head, left), (right_head, right))):
            x = MARGIN + i * (colw + 1.2)
            add_text(s, x, CONTENT_TOP + 0.4, colw, 1.4, [head], 26)
            add_text(s, x, CONTENT_TOP + 2.0, colw, block_height_cm(body, size), body, size)
        self._footer(s, caption, citations)
        return s

    def _place_blocks(self, s, blocks, placement):
        total_lines = sum(count_lines(b) for b in blocks)
        size = 32 if total_lines <= 3 else 26
        heights = [block_height_cm(b, size) for b in blocks]
        total = sum(heights) + BLOCK_GAP * (len(blocks) - 1)
        free = max(0.0, CONTENT_BOTTOM - CONTENT_TOP - total)
        y = CONTENT_TOP + {"top": 0.0, "upper": free / 3, "center": free / 2}[placement]
        for b, h in zip(blocks, heights):
            add_text(s, MARGIN, y, BODY_W, h, b, size, name="Body")
            y += h + BLOCK_GAP

    def figure(self, title, image=None, side=None, message=None, caption=None, citations=None,
               notes=None, fig_ratio=0.55, placeholder_label="［図を入れる］"):
        """図 + 右に説明（22pt）+ 下にメッセージ行。image が無ければ黒枠の置き場所。"""
        s = self._new(title, notes=notes)
        fw = BODY_W * fig_ratio if side else BODY_W
        fh = 15.3 - CONTENT_TOP if message else CONTENT_BOTTOM - CONTENT_TOP
        if image:
            from PIL import Image
            with Image.open(image) as im:
                iw, ih = im.size
            sc = min(fw / iw, fh / ih)
            w, h = iw * sc, ih * sc
            s.shapes.add_picture(image, Cm(MARGIN + (fw - w) / 2), Cm(CONTENT_TOP + (fh - h) / 2), Cm(w), Cm(h))
        else:
            r = add_rect(s, MARGIN, CONTENT_TOP, fw, fh)
            r.name = "FigurePlaceholder"
            tf = r.text_frame
            fill_text(tf, [placeholder_label], 18, align=PP_ALIGN.CENTER)
            tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        if side:
            sx = MARGIN + fw + 0.8
            sh = block_height_cm(side, 22)
            add_text(s, sx, CONTENT_TOP + max(0, (fh - sh) / 3), BODY_W - fw - 0.8, sh, side, 22, name="Side")
        self._message(s, message)
        self._footer(s, caption, citations)
        return s

    def bar(self, title, groups, side=None, message=None, ymax=None, unit="%",
            caption=None, citations=None, notes=None, axis_label=None, value_fmt="{:.1f}"):
        """棒グラフ（図形で作るので文字は後から編集できる）。

        groups: [{"label": "対照群", "value": 35.9, "denom": "n = 410", "role": "control"},
                 {"label": "CADe 群", "value": 44.4, "denom": "n = 412", "role": "intervention"}]
        role: intervention（青塗り）/ control（白塗り黒枠）/ other（黒塗り）
        棒の上の数字は 32pt、単位は 22pt（2 段差）。
        """
        s = self._new(title, notes=notes)
        fw = BODY_W * (0.55 if side else 0.8)
        x0 = MARGIN + (0 if side else (BODY_W - fw) / 2)
        top = CONTENT_TOP + 1.8
        base = 12.6 if message else 14.6
        ah = base - top
        ymax = ymax or max(g["value"] for g in groups) * 1.25
        axis_x = x0 + 2.4
        add_line(s, axis_x, top - 0.3, axis_x, base, BLACK, 1.0)
        add_line(s, axis_x, base, x0 + fw, base, BLACK, 1.0)
        for v in (0, ymax / 2, ymax):
            y = base - ah * v / ymax
            add_line(s, axis_x - 0.2, y, axis_x, y, BLACK, 1.0)
            add_text(s, x0, y - 0.4, 2.0, 0.8, [f"{v:g}"], 18, align=PP_ALIGN.RIGHT)
        if axis_label:
            add_text(s, x0 - 0.2, top - 1.6, 8.0, 0.8, [axis_label], 18)
        n = len(groups)
        slot = (x0 + fw - axis_x) / n
        bw = min(4.2, slot * 0.55)
        for i, g in enumerate(groups):
            cx = axis_x + slot * (i + 0.5)
            h = ah * g["value"] / ymax
            role = g.get("role", "control")
            fill, line = {"intervention": (BLUE, BLUE), "control": (WHITE, BLACK), "other": (BLACK, BLACK)}[role]
            add_rect(s, cx - bw / 2, base - h, bw, h, fill=fill, line=line)
            col = BLUE if role == "intervention" else BLACK
            val = value_fmt.format(g["value"])
            add_text(s, cx - 3.5, base - h - 1.75, 7.0, 1.6,
                     [f"{{{'bn' if col == BLUE else 'n'}:{val}}}" + ("{b:" + unit + "}" if col == BLUE else unit)],
                     22, align=PP_ALIGN.CENTER, line_spacing=1.0)
            lab = [g["label"]] + ([g["denom"]] if g.get("denom") else [])
            add_text(s, cx - 3.5, base + 0.25, 7.0, 1.6, lab, 18, align=PP_ALIGN.CENTER, line_spacing=1.2)
        if side:
            sx = MARGIN + fw + 0.8
            sh = block_height_cm(side, 22)
            add_text(s, sx, CONTENT_TOP + 1.0, BODY_W - fw - 0.8, sh, side, 22, name="Side")
        self._message(s, message)
        self._footer(s, caption, citations)
        return s

    def table(self, title, header, rows, message=None, highlight=None, col_widths=None,
              caption=None, citations=None, notes=None):
        """三線表。全セル中央揃え 18pt、行高 1.36cm、線は 3 本（黒 1pt）。

        highlight: {(row, col): "blue"} — row は rows の添字（0 起点）。1〜2 か所まで。
        """
        s = self._new(title, notes=notes)
        ncol = len(header)
        nrow = len(rows) + 1
        widths = col_widths or ([0.36, 0.20, 0.20, 0.14][:ncol] if ncol == 4 else [1 / ncol] * ncol)
        tw = BODY_W * 0.9
        rh = 1.36
        x = MARGIN + (BODY_W - tw) / 2
        gf = s.shapes.add_table(nrow, ncol, Cm(x), Cm(CONTENT_TOP + 0.3), Cm(tw), Cm(rh * nrow))
        tbl = gf.table
        tblPr = tbl._tbl.tblPr
        for a in ("firstRow", "bandRow", "firstCol", "lastRow", "lastCol", "bandCol"):
            tblPr.set(a, "0")
        sid = tblPr.find(qn("a:tableStyleId"))
        if sid is None:
            sid = etree.SubElement(tblPr, qn("a:tableStyleId"))
        sid.text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"  # No Style, No Grid
        tot = sum(widths)
        for j, w in enumerate(widths):
            tbl.columns[j].width = Cm(tw * w / tot)
        for i in range(nrow):
            tbl.rows[i].height = Cm(rh)
        hl = highlight or {}
        for i in range(nrow):
            for j in range(ncol):
                cell = tbl.cell(i, j)
                txt = header[j] if i == 0 else rows[i - 1][j]
                color = BLUE if (i > 0 and hl.get((i - 1, j)) == "blue") else BLACK
                cell.text = ""
                tf = cell.text_frame
                tf.word_wrap = True
                fill_text(tf, [str(txt)], 18, color, PP_ALIGN.CENTER, line_spacing=1.0)
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                cell.margin_top = cell.margin_bottom = Cm(0.1)
                cell.fill.background()
                top_line = i == 0
                bottom_line = i == 0 or i == nrow - 1
                self._cell_borders(cell, top=top_line, bottom=bottom_line)
        self._message(s, message, y=max(CONTENT_TOP + 0.3 + rh * nrow + 0.7, 14.2) if message else 15.4)
        self._footer(s, caption, citations)
        return s

    @staticmethod
    def _cell_borders(cell, top=False, bottom=False):
        tcPr = cell._tc.get_or_add_tcPr()
        for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
            old = tcPr.find(qn(tag))
            if old is not None:
                tcPr.remove(old)
        for tag, on in (("a:lnL", False), ("a:lnR", False), ("a:lnT", top), ("a:lnB", bottom)):
            ln = etree.Element(qn(tag))
            if on:
                ln.set("w", str(int(Pt(1))))
                sf = etree.SubElement(ln, qn("a:solidFill"))
                etree.SubElement(sf, qn("a:srgbClr")).set("val", "000000")
            else:
                ln.set("w", "0")
                etree.SubElement(ln, qn("a:noFill"))
            tcPr.append(ln)
        # lnX は塗りより前に並べる必要がある
        fills = [c for c in tcPr if c.tag in (qn("a:noFill"), qn("a:solidFill"))]
        for f in fills:
            tcPr.remove(f)
            tcPr.append(f)

    def flow(self, title, steps, excludes=None, arms=None, message=None, caption=None, notes=None):
        """患者フロー（CONSORT / STROBE 型）。

        steps: 縦の主流 ["適格性評価 n = 1,024", "登録 n = 822", ...]
        excludes: {段の添字: ["除外 n = 202", "- 同意なし 120", ...]} — その段から右へ分岐
        arms: 最下段の群分け [("CADe 群\\nn = 412", "intervention"), ("対照群\\nn = 410", "control")]
        箱は黒 1pt 枠・塗りなし・角丸なし。群の箱だけ枠を青 / 黒。
        """
        s = self._new(title, notes=notes)
        excludes = excludes or {}
        nrows = len(steps) + (1 if arms else 0)
        avail = (15.3 if message else CONTENT_BOTTOM) - CONTENT_TOP - 0.2
        bh = 1.8
        gap = (avail - nrows * bh) / max(1, nrows - 1)
        gap = max(1.8, min(gap, 2.8))
        used = nrows * bh + (nrows - 1) * gap
        mw = 11.0
        mx = MARGIN + 3.0
        cx = mx + mw / 2
        y = CONTENT_TOP + 0.2 + max(0.0, (avail - used) / 3)
        prev_bottom = None
        for i, st in enumerate(steps):
            if prev_bottom is not None:
                add_line(s, cx, prev_bottom, cx, y, arrow=True)
            b = add_rect(s, mx, y, mw, bh)
            tf = b.text_frame
            _no_autofit(tf, True)
            tf.vertical_anchor = MSO_ANCHOR.MIDDLE
            fill_text(tf, [st], 18, align=PP_ALIGN.CENTER, line_spacing=1.1)
            if i in excludes:
                ex = excludes[i]
                eh = max(bh, block_height_cm(ex, 18, 1.2) + 0.8)
                ey = y + bh + gap / 2 - eh / 2
                exx = mx + mw + 2.2
                add_line(s, cx, y + bh + gap / 2, exx, y + bh + gap / 2, arrow=True)
                e = add_rect(s, exx, ey, 12.0, eh)
                etf = e.text_frame
                _no_autofit(etf, True)
                etf.vertical_anchor = MSO_ANCHOR.MIDDLE
                etf.margin_left = Cm(0.3)
                fill_text(etf, ex, 18, line_spacing=1.2)
            prev_bottom = y + bh
            y += bh + gap
        if arms:
            k = len(arms)
            aw = 7.0
            total = k * aw + (k - 1) * 1.0
            ax0 = cx - total / 2
            mid = prev_bottom + gap / 2
            add_line(s, cx, prev_bottom, cx, mid)
            add_line(s, ax0 + aw / 2, mid, ax0 + total - aw / 2, mid)
            for j, (label, role) in enumerate(arms):
                axx = ax0 + j * (aw + 1.0)
                add_line(s, axx + aw / 2, mid, axx + aw / 2, y, arrow=True)
                col = BLUE if role == "intervention" else BLACK
                b = add_rect(s, axx, y, aw, bh, line=col)
                tf = b.text_frame
                _no_autofit(tf, True)
                tf.vertical_anchor = MSO_ANCHOR.MIDDLE
                fill_text(tf, [label], 18, col, PP_ALIGN.CENTER, line_spacing=1.1)
        self._message(s, message)
        self._footer(s, caption)
        return s

    # -- 内視鏡症例報告スタイル（黒背景） -------------------------------
    def endo_text(self, title, lines, notes=None):
        """黒背景の文字スライド（症例、診断など）。白文字、強調は {y:…}。"""
        s = self._new(None, logo=False, notes=notes, background=BLACK)
        add_text(s, MARGIN, TITLE_TOP, BODY_W, 2.0, [title], 32, WHITE, PP_ALIGN.CENTER, name="Title")
        h = block_height_cm(lines, 26)
        add_text(s, MARGIN, CONTENT_TOP + 0.5, BODY_W, h, lines, 26, WHITE, name="Body")
        return s

    def endo_image(self, image=None, label="", notes=None):
        """黒背景・画像 1 枚全画面。タイトルなし。label は右下に小さく（機種・モード）。"""
        s = self._new(None, logo=False, notes=notes, background=BLACK)
        self._endo_pic(s, image, 1.0, 0.3, SLIDE_W - 2.0, SLIDE_H - 1.6)
        if label:
            add_text(s, SLIDE_W - 12.0, SLIDE_H - 1.2, 11.5, 0.8, [label], 14, WHITE, PP_ALIGN.RIGHT)
        return s

    def endo_overview_zoom(self, overview=None, zoom=None, frame_color="yellow", label="", notes=None):
        """左上に俯瞰（幅 28%）+ 右に拡大（幅 70%）。拡大像の外枠を枠色で示す。"""
        s = self._new(None, logo=False, notes=notes, background=BLACK)
        col = COLORS[frame_color]
        ow = SLIDE_W * 0.28
        self._endo_pic(s, overview, 0.3, 0.3, ow, ow * 0.9)
        zw = SLIDE_W * 0.70 - 0.3
        zh = SLIDE_H - 1.6
        zx = SLIDE_W - zw - 0.3
        self._endo_pic(s, zoom, zx, 0.3, zw, zh)
        add_rect(s, zx, 0.3, zw, zh, line=col, line_pt=3)
        if label:
            add_text(s, SLIDE_W - 12.0, SLIDE_H - 1.2, 11.5, 0.8, [label], 14, WHITE, PP_ALIGN.RIGHT)
        return s

    def _endo_pic(self, s, image, x, y, w, h):
        if image:
            from PIL import Image
            with Image.open(image) as im:
                iw, ih = im.size
            sc = min(w / iw, h / ih)
            pw, ph = iw * sc, ih * sc
            s.shapes.add_picture(image, Cm(x + (w - pw) / 2), Cm(y + (h - ph) / 2), Cm(pw), Cm(ph))
        else:
            r = add_rect(s, x, y, w, h, line=WHITE)
            tf = r.text_frame
            tf.vertical_anchor = MSO_ANCHOR.MIDDLE
            fill_text(tf, ["［内視鏡画像］"], 18, WHITE, PP_ALIGN.CENTER)

    # -- output ----------------------------------------------------------
    def save(self, path):
        self.prs.save(path)
        return Path(path)
