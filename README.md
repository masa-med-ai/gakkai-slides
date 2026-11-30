# gakkai-slides

医学系学会の口演スライドを「学会スライド 王道デザイン」で作る Claude Code プラグインです。Claude Slides のデッキと PowerPoint（.pptx）ファイルのどちらでも作れます。

## インストール

```
/plugin marketplace add masa-med-ai/gakkai-slides
/plugin install gakkai-slides@gakkai-slides
```

## 使い方

| 作りたいもの | 頼み方の例 | 起動するスキル |
|---|---|---|
| Claude Slides のデッキ | 「学会スライドを作って」「王道デザインで口演スライド」「この抄録を学会スライドにして」 | `gakkai-slides` |
| PowerPoint（.pptx） | 「王道デザインで pptx を作って」「PowerPoint で学会スライド」「スライド番号入りで」「この pptx を王道デザインに直して」 | `gakkai-slides-pptx` |

`/gakkai-slides:gakkai-slides 抄録や要点`、`/gakkai-slides:gakkai-slides-pptx 抄録や要点` でも呼び出せます。

PowerPoint 版は、Claude Slides ではできない次のことまで仕上げます。

- スライドマスターのスライド番号（表紙を除いて自動採番）
- 本物の三線表（線は 3 本だけ、全セル中央揃え）
- 1 つのテキストボックスの中で、数字を単位より 2 段大きくする
- ルール違反の自動点検（色・文字サイズ・太字・行数・角丸・影など）

## 中身

| パス | 内容 |
|---|---|
| `skills/gakkai-slides/SKILL.md` | Claude Slides 版の作成手順と必ず守るルール |
| `skills/gakkai-slides/references/design-rules.md` | デザインルール全文（両スキル共通） |
| `skills/gakkai-slides/references/tokens.json` | 色・文字サイズ・余白のトークン（両スキル共通） |
| `skills/gakkai-slides/references/evidence-guide.md` | ルールの根拠と文献 |
| `skills/gakkai-slides/references/slide-templates.md` | スライド種別ごとの HTML ひな形（Claude Slides 版） |
| `skills/gakkai-slides/assets/showa-medical-university.png` | 左下に置く所属ロゴ（両スキル共通） |
| `skills/gakkai-slides/assets/gakkai-template.potx` | スライド番号プレースホルダ入りの PowerPoint テンプレート |
| `skills/gakkai-slides-pptx/SKILL.md` | PowerPoint 版の作成手順 |
| `skills/gakkai-slides-pptx/scripts/oudou.py` | python-pptx でスライドを組むライブラリ |
| `skills/gakkai-slides-pptx/scripts/check_deck.py` | ルール違反の点検 |
| `skills/gakkai-slides-pptx/references/api.md` | ライブラリの使い方 |
| `skills/gakkai-slides-pptx/examples/` | 見本（架空データの研究発表 11 枚） |

## PowerPoint 版に必要なもの

- Python 3 と `python-pptx`、`Pillow`（`pip install python-pptx pillow`）
- 見た目の確認用に LibreOffice（`soffice`）と `pdftoppm`（あれば）
- 発表 PC に BIZ UDP ゴシック（Windows 10 以降は標準。Mac はモリサワの無償配布版を入れる）

## 制約

- Claude Slides は 1 つのテキスト内で文字サイズを変えられません。数字と単位は別要素を横に並べます。
- Claude Slides の PowerPoint 書き出しにはスライド番号プレースホルダがありません。番号や三線表が必要な場合は PowerPoint 版（`gakkai-slides-pptx`）を使います。
- 学会指定のテンプレート・規定があればそちらが優先です。
