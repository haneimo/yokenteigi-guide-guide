#!/usr/bin/env python3
"""content/*.html（本文の断片）を、共通レイアウト付きの静的HTMLに変換する。

使い方:  python3 tools/build.py
出力:    リポジトリ直下の index.html, ch01.html ... （GitHub Pages などにそのまま置ける）

本文断片では、次の簡易タグが使える（ビルド時に通常のHTMLへ置換される）。
  <kid>…</kid>    中学生向けのやさしい言い換え
  <eg>…</eg>      たとえ話
  <sum>…</sum>    章の冒頭のひとことまとめ
  <point>…</point> 勘どころ（原典が強調しているコツ）
  <src>…</src>    原典のどこに書いてあるか
  <warn>…</warn>  つまずきやすい点
  <memo>…</memo>  筆者の現場感覚（原典の記述と区別するための枠）
  <quiz> <ask>問題</ask> <opt>誤り</opt> <opt ok>正解</opt> <why>解説</why> </quiz>
      → JS があれば対話式クイズ、無ければ答え付きの静的表示になる
"""
import html
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "content"

SITE = "要件定義ガイド・ガイド"
ORIGINAL_URL = "https://www.ipa.go.jp/archive/publish/tn20191220.html"

# slug, ナビ表示名, 見出し(H1), リード文, 原典ページ, 読む目安(分)
PAGES = [
    dict(slug="index", nav="トップ", h1=SITE,
         lead="IPA『ユーザのための要件定義ガイド 第2版』（約470ページ）を、やさしい言葉で一緒に読み進めるための副読本サイトです。",
         orig="", mins=0),
    dict(slug="ch00", nav="0　このガイドは何のガイド？", h1="このガイドは、何のガイド？",
         kicker="はじめに",
         lead="本を開く前に。誰が、何のために、どんな順番で書いた本なのかをつかみます。",
         orig="はじめに（p.1〜14）", mins=10),
    dict(slug="ch01", nav="1　背景：なぜ今、要件定義が大事？", h1="背景：なぜ今、要件定義が大事なのか",
         kicker="第1章",
         lead="システム開発が失敗する理由の半分以上は「要件定義」にあります。時代の流れと数字から、その理由を見ます。",
         orig="第1章（p.15〜40）", mins=15),
    dict(slug="ch02", nav="2　問題認識：立場ごとの心がまえ", h1="問題認識：立場ごとの心がまえと「問題の地図」",
         kicker="第2章",
         lead="経営層・業務部門・システム部門・ベンダ企業、それぞれが意識すべきことと、本書全体の「問題カテゴリマップ」です。",
         orig="第2章（p.41〜72）", mins=15),
    dict(slug="ch03", nav="3　全体像：プロセスと用語", h1="全体像：要件定義のプロセスと、まず揃える言葉",
         kicker="第3章",
         lead="要件定義はどこからどこまで？ BR・SR・RM・DD という4つの区分と、間違えやすい用語（要求と要件、検証と妥当性確認）を整理します。",
         orig="第3章（p.73〜88）", mins=15),
    dict(slug="ch04", nav="4　ビジネス要求定義（BR）", h1="ビジネス要求定義（BR）：「何のために作るのか」を固める",
         kicker="第4章",
         lead="現状を知り、本当の問題を見つけ、ゴールを決め、要求に優先順位を付けて合意するまで。本書でいちばん分量の多い章の道案内です。",
         orig="第4章（p.89〜156）", mins=25),
    dict(slug="ch05", nav="5　システム化要求定義（SR）", h1="システム化要求定義（SR）：「システムは何をするのか」を正確に書く",
         kicker="第5章",
         lead="ビジネス要求を、作る人に誤解なく伝わる仕様にします。あいまいな文章を排除し、レビューで確かめる方法です。",
         orig="第5章（p.157〜188）", mins=15),
    dict(slug="ch06", nav="6　要件定義マネジメント（RM）", h1="要件定義マネジメント（RM）：要件定義という仕事を運営する",
         kicker="第6章",
         lead="立ち上げ・計画・監視・終結。要件定義そのものを「プロジェクト」として回すための勘どころです。",
         orig="第6章（p.189〜350）", mins=30),
    dict(slug="ch07", nav="7　主要ドキュメント（DD）", h1="主要ドキュメント（DD）：要件定義で作る「書類」の一覧",
         kicker="第7章",
         lead="要件定義で作る書類は何があり、それぞれ何のためにあるのか。13グループ・約35種類を目的別に見渡します。",
         orig="第7章（p.351〜470）", mins=20),
    dict(slug="field", nav="現場メモ：筆者の視点", h1="現場メモ：原典の「外側」で大事にしたい4つの視点",
         kicker="筆者より",
         lead="ここは原典の要約ではなく、このサイトの筆者が現場で感じていることです。原典を読むときの「もう一歩先」の問いとして使ってください。",
         orig="", mins=8),
    dict(slug="review", nav="総まとめ：復習クイズ", h1="総まとめ：全体の復習クイズ",
         kicker="ふりかえり",
         lead="ここまでの内容を横断して確かめます。まちがえたら、各問の解説にある章へ戻りましょう。",
         orig="", mins=10),
    dict(slug="glossary", nav="用語集", h1="用語集",
         kicker="資料",
         lead="本書に出てくる言葉を、やさしい言い換えつきで引けます。",
         orig="", mins=0),
]

MACROS = {
    "kid": ("kid", "中学生向けに言うと"),
    "eg": ("eg", "たとえ話"),
    "sum": ("point", "この章のひとこと"),
    "point": ("point", "勘どころ"),
    "src": ("src", "原典メモ"),
    "warn": ("warn", "つまずきポイント"),
    "memo": ("memo", "筆者の現場メモ（原典の内容ではありません）"),
}


def expand_quiz(m):
    body = m.group(1)
    ask = re.search(r"<ask>(.*?)</ask>", body, re.S)
    why = re.search(r"<why>(.*?)</why>", body, re.S)
    opts = re.findall(r"<opt( ok)?>(.*?)</opt>", body, re.S)
    if not (ask and why and len(opts) >= 2):
        sys.exit("quiz の書式エラー: <ask>, <opt>×2以上, <why> が必要です:\n" + body[:200])
    if not any(ok for ok, _ in opts):
        sys.exit("quiz に正解（<opt ok>）がありません:\n" + body[:200])
    lis = "\n".join(
        f"    <li{' data-correct' if ok else ''}>{t.strip()}</li>" for ok, t in opts
    )
    return (
        '<section class="quiz" data-quiz>\n'
        f'  <p class="q">{ask.group(1).strip()}</p>\n'
        f'  <ul class="choices">\n{lis}\n  </ul>\n'
        f'  <div class="explain">{why.group(1).strip()}</div>\n'
        "</section>"
    )


def expand(text):
    text = re.sub(r"<quiz>(.*?)</quiz>", expand_quiz, text, flags=re.S)
    for tag, (cls, title) in MACROS.items():
        text = text.replace(
            f"<{tag}>",
            f'<aside class="callout {cls}"><div class="callout-title">{title}</div>',
        )
        text = text.replace(f"</{tag}>", "</aside>")
    return text


def count_quiz(text):
    return len(re.findall(r'class="quiz"', text))


def nav_html(current, counts):
    items = []
    for p in PAGES:
        href = "index.html" if p["slug"] == "index" else f'{p["slug"]}.html'
        cur = ' aria-current="page"' if p["slug"] == current else ""
        q = counts[p["slug"]]
        items.append(
            f'<li><a href="{href}"{cur} data-slug="{p["slug"]}" data-quizzes="{q}">'
            f'<span class="nav-label">{html.escape(p["nav"])}</span>'
            f'<span class="nav-badge" data-badge></span></a></li>'
        )
    return "\n".join(items)


def page_html(i, p, body, counts):
    slug = p["slug"]
    href = lambda q: "index.html" if q["slug"] == "index" else f'{q["slug"]}.html'
    prev_p = PAGES[i - 1] if i > 0 else None
    next_p = PAGES[i + 1] if i + 1 < len(PAGES) else None
    chips = []
    if p.get("orig"):
        chips.append(f'<span class="chip">原典 {html.escape(p["orig"])}</span>')
    if p.get("mins"):
        chips.append(f'<span class="chip">読む目安 約{p["mins"]}分</span>')
    if counts[slug]:
        chips.append(f'<span class="chip">クイズ {counts[slug]}問</span>')
    kicker = f'<p class="kicker">{html.escape(p["kicker"])}</p>' if p.get("kicker") else ""
    pager = ""
    if slug != "index":
        pv = (f'<a class="pager-prev" href="{href(prev_p)}"><small>前へ</small>{html.escape(prev_p["nav"])}</a>'
              if prev_p else "<span></span>")
        nx = (f'<a class="pager-next" href="{href(next_p)}"><small>次へ</small>{html.escape(next_p["nav"])}</a>'
              if next_p else "<span></span>")
        done = ""
        if p["mins"]:
            done = '<div class="done-box"><button type="button" class="btn" data-done hidden>このページを読み終えた</button></div>'
        pager = f'{done}<nav class="pager" aria-label="前後のページ">{pv}{nx}</nav>'
    title = SITE if slug == "index" else f'{p["h1"]} | {SITE}'
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(p['lead'])}">
<script>document.documentElement.classList.add('js');</script>
<link rel="stylesheet" href="assets/site.css">
</head>
<body data-page="{slug}">
<a class="skip" href="#main">本文へ移動</a>
<header class="topbar">
  <a class="brand" href="index.html">{SITE}</a>
  <span class="brand-sub">IPA『ユーザのための要件定義ガイド 第2版』の非公式・副読本</span>
</header>
<div class="layout">
<details class="sitenav" open>
  <summary>目次</summary>
  <nav aria-label="サイト内の目次"><ol>
{nav_html(slug, counts)}
  </ol></nav>
</details>
<main id="main" class="content">
<header class="page-head">
{kicker}
<h1>{html.escape(p['h1'])}</h1>
<p class="lead">{html.escape(p['lead'])}</p>
<div class="chips">{''.join(chips)}</div>
<p class="page-progress" data-page-progress hidden></p>
</header>
{body}
{pager}
</main>
</div>
<footer class="site-footer">
<p>このサイトは、独立行政法人情報処理推進機構（IPA）が公開する『ユーザのための要件定義ガイド 第2版』を読み進めるための<strong>非公式の副読本</strong>です。IPAとは関係がありません。内容はこのサイト作成者による要約・言い換えで、原典の記述と異なる場合があります。正確な内容は必ず<a href="{ORIGINAL_URL}">原典（IPAの公開ページ）</a>でご確認ください。文中の「p.◯◯」は原典に印刷されているページ番号です（PDFビューアでは＋11ページ目）。</p>
</footer>
<script src="assets/quiz.js" defer></script>
</body>
</html>
"""


def main():
    raw = {}
    for p in PAGES:
        f = SRC / f'{p["slug"]}.html'
        if not f.exists():
            sys.exit(f"本文がありません: {f}")
        raw[p["slug"]] = expand(f.read_text(encoding="utf-8"))
    counts = {s: count_quiz(t) for s, t in raw.items()}
    for i, p in enumerate(PAGES):
        out = ROOT / ("index.html" if p["slug"] == "index" else f'{p["slug"]}.html')
        out.write_text(page_html(i, p, raw[p["slug"]], counts), encoding="utf-8")
        print("wrote", out.name, f'(quiz {counts[p["slug"]]})')
    print("quiz total:", sum(counts.values()))


if __name__ == "__main__":
    main()
