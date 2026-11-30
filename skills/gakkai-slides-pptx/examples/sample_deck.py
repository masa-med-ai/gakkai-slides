"""サンプル: 架空データの研究発表（10 分口演想定）を王道デザインで組む。

    python3 sample_deck.py [出力.pptx] [ロゴ画像]

ロゴを渡さないときは同梱の昭和医科大学ロゴ（../gakkai-slides/assets）を使う。
数値はすべて架空。
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
from oudou import Deck  # noqa: E402

out = sys.argv[1] if len(sys.argv) > 1 else "sample_oudou.pptx"
logo = sys.argv[2] if len(sys.argv) > 2 else None

BUNDLED_LOGO = HERE.parents[1] / "gakkai-slides" / "assets" / "showa-medical-university.png"
if logo is None and BUNDLED_LOGO.exists():
    logo = str(BUNDLED_LOGO)
if logo is None:
    from PIL import Image, ImageDraw, ImageFont
    logo = str(Path(out).with_name("_placeholder_logo.png"))
    im = Image.new("RGB", (890, 120), "white")
    dr = ImageDraw.Draw(im)
    dr.rectangle([2, 2, 887, 117], outline="black", width=3)
    try:
        font = ImageFont.truetype("NotoSansCJK-Regular.ttc", 52)
    except OSError:
        font = ImageFont.load_default()
    dr.text((30, 28), "所属ロゴ（Your Institution）", fill="black", font=font)
    im.save(logo)

d = Deck(logo=logo)

d.cover(
    title="大腸内視鏡 AI 検出支援が\n腺腫検出率に与える効果\n単施設ランダム化比較試験",
    authors="○演者 太郎¹、共同 花子¹、研究 一郎²",
    affiliations="¹○○大学病院 消化器内科　²○○大学 統計学教室",
    event="第○回 ○○学会総会　一般演題 O-123\n2026年○月○日　第 3 会場",
    notes="（ダミーデータの見本です）",
)
d.coi(["演題発表に関連し、開示すべき COI 関係にある", "企業などはありません。"])
d.text(
    "背景",
    ["- 腺腫検出率（ADR）は中間期大腸がんの\n  リスクと逆相関する",
     "- AI 検出支援（CADe）は ADR を高める",
     "- 日本の日常診療での効果は{b:十分に検証されていない}"],
    citations=[("Corley DA", "N Engl J Med", 2014), ("Repici A", "Gastroenterology", 2020)],
)
d.text("目的", ["CADe が腺腫検出率を高めるかを", "ランダム化比較試験で明らかにする"])
d.two_column(
    "方法：研究デザインと対象",
    "登録基準", ["- 40〜79 歳", "- スクリーニング・精査目的", "- 文書同意あり"],
    "除外基準", ["- 炎症性腸疾患", "- ポリポーシス", "- 大腸切除後"],
    caption="単施設ランダム化比較試験（2024年4月〜2025年9月）。倫理審査承認番号 0000",
)
d.flow(
    "方法：患者フロー",
    ["適格性評価　n = 1,024", "ランダム化　n = 822"],
    excludes={0: ["除外　n = 202", "- 基準不適合　120", "- 同意なし　82"]},
    arms=[("CADe 群\nn = 412", "intervention"), ("対照群\nn = 410", "control")],
)
d.table(
    "結果：患者背景",
    ["項目", "CADe 群\nn = 412", "対照群\nn = 410", "P 値"],
    [["年齢（歳）", "63.2 ± 9.8", "62.9 ± 10.1", "0.66"],
     ["男性", "238（57.8%）", "231（56.3%）", "0.68"],
     ["スクリーニング目的", "201（48.8%）", "205（50.0%）", "0.73"],
     ["BBPS ≥ 6", "389（94.4%）", "385（93.9%）", "0.75"],
     ["盲腸到達", "409（99.3%）", "406（99.0%）", "0.69"]],
    message="両群の背景因子に有意差はなかった",
)
d.bar(
    "結果：主要評価項目",
    [{"label": "対照群", "value": 35.9, "denom": "147 / 410", "role": "control"},
     {"label": "CADe 群", "value": 44.4, "denom": "183 / 412", "role": "intervention"}],
    axis_label="腺腫検出率（%）",
    ymax=60,
    side=["差 {bn:8.5} {b:ポイント}", "95% CI 1.6–15.3", "P = 0.015"],
    message="腺腫検出率は CADe 群で 8.5 ポイント高かった",
    caption="ADR：腺腫検出率、CI：信頼区間",
)
d.text(
    "考察",
    ["- ADR の上昇幅は海外の RCT と同程度だった",
     "- 増えたのは 5 mm 以下の平坦な腺腫が中心",
     "- 検査時間の延長は 1 分未満にとどまった"],
    citations=[("Repici A", "Gastroenterology", 2020)],
)
d.text("本研究の限界", ["- 単施設の研究である", "- 内視鏡医は盲検化できない", "- 長期の中間期がんは評価していない"])
d.text("結語", ["CADe は日常診療の大腸内視鏡で", "腺腫検出率を {bn:8.5} {b:ポイント} 高めた"], placement="upper")

print(d.save(out))
