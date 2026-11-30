---
name: gakkai-slides-pptx
description: 医学系学会の口演スライド（研究発表・症例報告）を「学会スライド 王道デザイン」で PowerPoint（.pptx）ファイルとして作る・直す。白背景、中央揃えのセクション名タイトル、黒の仕切り線、白・黒・青・赤のみ、三線表、マスターのスライド番号。「王道デザインで pptx を作って」「PowerPoint で学会スライド」「スライド番号入りで」「Claude Slides ではなく pptx で」「この pptx を王道デザインに直して」「内視鏡の症例報告スライド（黒背景）を pptx で」と頼まれたときに使う。Claude Slides のデッキを作るときは gakkai-slides を使う。
---

# 学会スライド 王道デザイン（PowerPoint 版）

抄録・原稿・データから、医学系学会の口演スライドを王道デザインの .pptx で作る。Claude Slides 版（`gakkai-slides`）と同じルールで、PowerPoint にしかできないこと（マスターのスライド番号、本物の三線表、1 つのテキストボックス内で数字と単位のサイズを変える）まで仕上げる。

ルールは Claude Slides 版と共有する。最初に必ず読む:

- `../gakkai-slides/references/design-rules.md` — ルール本体
- `../gakkai-slides/references/tokens.json` — 色・文字サイズ・余白（px は pt × 2、cm は 33.87 × 19.05 cm 基準）
- `../gakkai-slides/references/evidence-guide.md` — 根拠と文献（必要なときだけ。食い違えば design-rules を優先）

スライドは同梱の Python ライブラリ `scripts/oudou.py`（python-pptx）で組む。仕切り線（影付き）・スライド番号（マスターのプレースホルダ、表紙なし）・ロゴ位置・文字サイズの階段・三線表・図形の棒グラフ・フロー図をルール通りに置くので、座標を手で計算しない。API は `references/api.md`、見本は `examples/sample_deck.py`（研究発表 11 枚、架空データ）。

## 手順

### 1. 材料と条件をそろえる

材料（抄録、原稿、結果の数値、図表の画像）を読む。次が材料から分からなければまとめて 1 回だけ尋ね、答えがなければ括弧内で進めて、仮定したことを最後に伝える。

- 発表時間（7 分）→ 枚数は 発表時間（分）× 1〜1.5 枚
- 種類：研究発表 / 症例報告 / 内視鏡症例報告（黒背景）
- 所属ロゴ（指定がなければ `../gakkai-slides/assets/showa-medical-university.png`。別の所属ならその画像を受け取る。無ければ空ける）
- 比率（16:9。学会が 4:3 を指定したときだけ `Deck(aspect="4:3")`）
- 表紙の学会名・日付・会場・演題番号・演者・所属、COI（不明なら `［ ］` で空欄にする。創作しない）

### 2. 構成を決める

design-rules の「原則」の構成（表紙 → COI → 背景 → 目的 → 方法 5 枚 → 結果 → 考察 → 限界 → 結語）を出発点に、各スライドの セクション名タイトル / 中身 / 型 を決める。結語は 3 点以内で抄録の結論と一致させる。「ご清聴ありがとうございました」は作らない。

数値・文献・共同演者名・機器名・承認番号は材料にあるものだけを使う。架空データで見本を作るときは注記に「架空データ」と書く。

### 3. ライブラリで組む

作業用の Python スクリプトを書き、`scripts/oudou.py` を import して組む（要 `pip install python-pptx pillow`）。

```python
import sys; sys.path.insert(0, "<このスキルのフォルダ>/scripts")
from oudou import Deck
d = Deck(logo="<ロゴ画像>")
d.cover(title=..., authors=..., affiliations=..., event=...)
d.coi([...])
d.text("背景", ["- ...", "- ..."], citations=[("Repici A", "Gastroenterology", 2020)])
d.two_column("方法：研究デザインと対象", "登録基準", [...], "除外基準", [...])
d.flow("方法：患者フロー", steps, excludes={...}, arms=[...])
d.table("結果：患者背景", header, rows, message="...")
d.bar("結果：主要評価項目", groups, side=[...], message="...")
d.figure("結果：副次評価項目", image="fig.png", side=[...], message="...")
d.save("out.pptx")
```

- 改行は語句の切れ目に `\n` で手動で入れる。単語・数値と単位の途中で切らない。
- 強調はインライン記法：`{b:…}` 青、`{r:…}` 赤（1 か所だけ。青と同じスライドで使わない）、`{bn:8.5}` 青い数字を 2 段大きく、`{n:…}` 数字を 2 段大きく。黒背景では `{y:…}` 黄。
- メッセージ行は図表スライド（table / bar / figure / flow）だけに付ける。
- 全スライドに話者ノート（`notes=`、です・ます調の読み上げ原稿）を付ける。
- ライブラリにない図（KM 曲線、箱ひげ図など）は `add_rect` / `add_line` / `add_text` で図形と文字から組む。画像に文字を焼き込まない。

### 4. 点検する（必須）

1. `python3 scripts/check_deck.py out.pptx` を実行し、出た違反（色・文字サイズ・太字・行数・角丸・影・オートフィット・ご清聴・青赤の同時使用）をすべて直す。
2. 画像に書き出して全枚を目で見る：`soffice --headless --convert-to pdf out.pptx` → `pdftoppm -r 60 -png out.pdf pg`。重なり、はみ出し、変な位置の改行、メッセージ行と注記の衝突を直す。LibreOffice が無い環境ではこの手順を飛ばし、確認していないことを伝える。
3. 枚をまたいで数値（n、%、差、CI、P 値）が一致しているか、抄録と結語が一致しているかを確かめる。

### 5. 渡す

.pptx を渡し、短く伝える：枚数と想定時間、空欄で残した箇所、ルールから外れた点とその理由、材料にない内容を足した点。

## 既存の pptx を王道デザインに直すとき

内容は変えずに見た目だけ直す。元の .pptx から文字・数値・図を取り出し、手順 2〜5 で組み直す。

## 注意

- 学会指定のテンプレートや規定（4:3、COI 様式、フォント）があればそれを優先し、外した点を伝える。
- 内視鏡・病理画像の患者 ID・氏名・撮影日時は必ず消す。消えていない画像は貼らずに伝える。
- BIZ UDP ゴシックが無い PC では文字幅が変わる。発表 PC にフォントがなければ埋め込みか PDF 化を勧める。
