# oudou.py API

寸法は cm（ワイド画面 33.87 × 19.05 基準）。どの型も `notes=`（話者ノート）を受け取る。`caption=`（注記 1 行、14 pt）と `citations=[(第一著者, 雑誌名, 年), ...]`（右下、雑誌名は太字イタリック）は表紙・COI・内視鏡スタイル以外で使える。

## Deck(logo=None, aspect="16:9")

- `logo`: 所属ロゴ画像のパス。3 枚目以降の左下（0.3, 17.3, 8.9 × 1.2）に縦横比を保って入る。
- `aspect`: `"16:9"` か `"4:3"`。
- ページ番号はスライドマスターのスライド番号プレースホルダを各スライドに複製して入れる（PowerPoint 上で自動採番、表紙なし）。

## スライドの型

| メソッド | 用途 | 主な引数 |
|---|---|---|
| `cover(title, authors, affiliations="", event="", title_size=48)` | 表紙。ロゴ・番号なし | `title` は `\n` で 3 行まで。収まらなければ `title_size=40` |
| `coi(lines, title="COI 開示")` | COI。ロゴなし | 段落のリスト |
| `text(title, *blocks, placement="upper")` | 本文だけ（メッセージ行なし） | ブロック = 段落リスト。3 行以下なら自動で 32 pt。`placement`: top / upper / center |
| `two_column(title, left_head, left, right_head, right)` | 登録 / 除外など 2 列 | 見出し 26 pt、本文 22 pt。枠なし |
| `figure(title, image=None, side=None, message=None, fig_ratio=0.55)` | 図 + 右説明 + メッセージ行 | 画像なしなら黒枠の置き場所 |
| `bar(title, groups, side=None, message=None, ymax=None, unit="%", axis_label=None, value_fmt="{:.1f}")` | 図形で作る棒グラフ | `groups=[{"label","value","denom","role"}]`、role: intervention / control / other |
| `table(title, header, rows, message=None, highlight=None, col_widths=None)` | 三線表 | `highlight={(行, 列): "blue"}`（行は rows の添字） |
| `flow(title, steps, excludes=None, arms=None, message=None)` | CONSORT 型フロー | `excludes={段: ["除外 n = …", "- 理由 n"]}`、`arms=[("群名\nn = …", "intervention"), ...]` |
| `endo_text(title, lines)` | 黒背景の文字スライド | 強調は `{y:…}` |
| `endo_image(image=None, label="")` | 黒背景・画像 1 枚全画面 | `label` は右下に機種・モード |
| `endo_overview_zoom(overview=None, zoom=None, frame_color="yellow", label="")` | 俯瞰 28% + 拡大 70% | 拡大像の外枠を枠色で。俯瞰側の範囲枠は `add_rect(..., line=YELLOW_ENDO, line_pt=3)` で足す |

各メソッドは python-pptx の slide を返すので、下の部品で書き足せる。

## 部品

- `add_text(slide, x, y, w, h, paragraphs, size, color=BLACK, align=PP_ALIGN.LEFT, ...)`
- `add_rect(slide, x, y, w, h, fill=None, line=BLACK, line_pt=1.0)` — 角丸なし・影なし
- `add_line(slide, x1, y1, x2, y2, color=BLACK, width_pt=1.0, arrow=False)`
- 色定数：`WHITE BLACK BLUE RED YELLOW_ENDO`、文字サイズの階段：`STEPS`、`step(size, n)`

## インライン記法

| 記法 | 意味 |
|---|---|
| `{b:文字}` | 青 |
| `{r:文字}` | 赤（1 か所だけ） |
| `{n:44.4}` | 数字を 2 段大きく（色はそのまま） |
| `{bn:44.4}` | 青い数字を 2 段大きく。続く単位も `{b:%}` で青に |
| `{y:文字}` / `{yn:…}` | 黄（黒背景だけ） |
| 行頭 `- ` | 箇条書き（・） |
| `\n` | 段落内の手動改行 |
