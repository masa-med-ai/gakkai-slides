"""王道デザインのルール違反を .pptx から機械的に拾う点検スクリプト。

    python3 check_deck.py deck.pptx

見るもの:
  - 文字サイズが 14/18/22/26/32/40/48（+ タイトル 36・メッセージ行 24）以外
  - 白・黒・青・赤（黒背景スライドは + 黄）以外の文字色・塗り・線色（グレー含む）
  - 太字（引用の雑誌名＝太字イタリックだけ可）
  - 自動縮小（オートフィット）
  - 角丸・グラデーション・影（仕切り線以外）
  - 本文 7 行超、1 行が本文幅（29.9 cm）からはみ出しそうな行
  - 「ご清聴」スライド
  - 同じスライドで青と赤の両方を強調に使用
問題がなければ "OK" を出して終了コード 0、あれば一覧と終了コード 1。
見た目（重なり・改行位置）は機械では分からないので、必ず画像に書き出して目でも確認する。
"""
import sys

from pptx import Presentation
from pptx.util import Emu

OK_SIZES = {14, 18, 22, 24, 26, 32, 36, 40, 48}
PALETTE = {"FFFFFF", "000000", "1F5AA6", "D7000F"}
ENDO_EXTRA = {"F2C744"}
NS = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
PT_CM = 2.54 / 72
BODY_W_CM = 29.9


def est_width_cm(text, size_pt):
    return sum(1.0 if ord(c) > 0x2E7F else 0.58 for c in text) * size_pt * PT_CM


def slide_is_black(slide):
    bg = slide._element.find(".//{http://schemas.openxmlformats.org/presentationml/2006/main}bg")
    if bg is None:
        return False
    clr = bg.find(f".//{NS}srgbClr")
    return clr is not None and clr.get("val", "").upper() == "000000"


def check(path):
    prs = Presentation(path)
    issues = []
    for idx, slide in enumerate(prs.slides, 1):
        palette = PALETTE | (ENDO_EXTRA if slide_is_black(slide) else set())
        colors_used = set()
        body_lines = 0
        all_text = []
        el = slide._element
        for clr in el.iter(f"{NS}srgbClr"):
            v = clr.get("val", "").upper()
            parent = clr.getparent()
            if parent.tag == f"{NS}outerShdw":
                continue
            if v not in palette:
                issues.append(f"{idx}: パレット外の色 #{v}")
        if el.find(f".//{NS}gradFill") is not None:
            issues.append(f"{idx}: グラデーションがある")
        for g in el.iter(f"{NS}prstGeom"):
            if g.get("prst", "").startswith("round"):
                issues.append(f"{idx}: 角丸の図形がある（{g.get('prst')}）")
        for sh in el.iter(f"{NS}outerShdw"):
            sp = sh.getparent().getparent().getparent()
            name = sp.find(".//{http://schemas.openxmlformats.org/presentationml/2006/main}cNvPr")
            if name is None or name.get("name") != "Divider":
                issues.append(f"{idx}: 仕切り線以外に影がある")
        if el.find(f".//{NS}normAutofit") is not None:
            issues.append(f"{idx}: 自動縮小（オートフィット）が入っている")
        for shape in slide.shapes:
            if not shape.has_text_frame:
                continue
            is_body = shape.name.startswith("Body") or shape.name == "Side"
            for p in shape.text_frame.paragraphs:
                line = ""
                maxsize = 0
                for r in p.runs:
                    t = r.text
                    all_text.append(t)
                    sz = r.font.size.pt if r.font.size else None
                    if sz and sz not in OK_SIZES:
                        issues.append(f"{idx}: 7 段階外の文字サイズ {sz:g}pt「{t[:12]}」")
                    if r.font.bold and not r.font.italic:
                        issues.append(f"{idx}: 太字「{t[:12]}」（太字は雑誌名だけ）")
                    try:
                        if r.font.color and r.font.color.rgb is not None:
                            c = str(r.font.color.rgb).upper()
                            if c in ("1F5AA6", "D7000F") and t.strip() and not slide_is_black(slide):
                                colors_used.add(c)
                    except AttributeError:
                        pass
                    line += t
                    maxsize = max(maxsize, sz or 0)
                if is_body:
                    nbr = len(p._p.findall(f"{NS}br"))
                    body_lines += 1 + nbr
                    for seg in line.split("\v"):
                        if maxsize and est_width_cm(seg, maxsize) > BODY_W_CM:
                            issues.append(f"{idx}: 1 行が長すぎる可能性「{seg[:16]}…」")
        if body_lines > 7:
            issues.append(f"{idx}: 本文が {body_lines} 行（7 行まで）")
        if {"1F5AA6", "D7000F"} <= colors_used:
            issues.append(f"{idx}: 青と赤を同じスライドで強調に使っている")
        joined = "".join(all_text)
        if "ご清聴" in joined or "Thank you" in joined:
            issues.append(f"{idx}: 「ご清聴ありがとうございました」系のスライドは置かない")
    return issues


if __name__ == "__main__":
    found = check(sys.argv[1])
    if found:
        print("\n".join(found))
        sys.exit(1)
    print("OK")
