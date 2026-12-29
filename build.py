#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
暮らしメモ (jp.koreainsuranceinfo.com) 静的サイトビルダー。

- Python 3.11+ 標準ライブラリのみ使用します。(Cloudflare Pages のビルド環境でそのまま実行)
- 入力:  content/site.json, content/posts.json, content/pages.json, static/**
- 出力:  dist/**
- 実行:  python3 build.py

新しい記事を公開するには content/posts.json 配列へ記事オブジェクトを追加してコミット・プッシュします。
Cloudflare Pages がこのスクリプトを実行し dist/ を配信します。
"""

from __future__ import annotations

import html
import json
import re
import shutil
import sys
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

import calculator_pages

ROOT = Path(__file__).resolve().parent
CONTENT_DIR = ROOT / "content"
STATIC_DIR = ROOT / "static"
OUT_DIR = ROOT / "dist"
KST = timezone(timedelta(hours=9))

MIN_BODY_CHARS = 1750  # 空白を含む本文の最小文字数 (品質ゲート)

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


# ---------------------------------------------------------------------------
# 유틸
# ---------------------------------------------------------------------------

def esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def kst_now() -> datetime:
    return datetime.now(KST)


def date_ko(iso: str) -> str:
    """2026-12-25 -> 2026年12月25日"""
    d = datetime.strptime(iso, "%Y-%m-%d")
    return f"{d.year}年{d.month}月{d.day}日"


def date_dot(iso: str) -> str:
    d = datetime.strptime(iso, "%Y-%m-%d")
    return f"{d.year}.{d.month:02d}.{d.day:02d}"


def weekday_ko(dt: datetime) -> str:
    return "月火水木金土日"[dt.weekday()]


WEEKDAY_EN = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def rfc822(iso: str) -> str:
    d = datetime.strptime(iso, "%Y-%m-%d").replace(tzinfo=KST)
    return d.strftime("%a, %d %b %Y 09:00:00 +0900")


# ---------------------------------------------------------------------------
# 미니 마크다운 렌더러
#   지원: h2(##), h3(###), 문단, - / 1. 목록, - [ ] 체크리스트,
#         > 인용, | 표 |, --- 구분선, **굵게**, [링크](url), `코드`
# ---------------------------------------------------------------------------

def inline_md(text: str) -> str:
    """이스케이프 후 굵게·링크·코드만 처리한 인라인 HTML."""
    s = esc(text)
    # `코드`
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    # [텍스트](url)
    def link_repl(m: re.Match) -> str:
        label, url = m.group(1), m.group(2)
        if url.startswith("http://") or url.startswith("https://"):
            return (f'<a href="{url}" target="_blank" '
                    f'rel="noopener noreferrer">{label}</a>')
        return f'<a href="{url}">{label}</a>'

    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link_repl, s)
    # **굵게**
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    return s


def strip_inline(text: str) -> str:
    s = re.sub(r"\[([^\]]+)\]\([^)\s]+\)", r"\1", text)
    s = s.replace("**", "").replace("`", "")
    return s


TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?\s*$")


def split_table_row(line: str) -> list[str]:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [c.strip() for c in line.split("|")]


def render_markdown(md: str) -> tuple[str, list[dict], str]:
    """마크다운을 HTML로 변환. (html, headings, plain_text) 반환."""
    lines = md.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    headings: list[dict] = []
    plain_parts: list[str] = []
    h2_count = 0
    i = 0
    n = len(lines)

    def para_buffer_flush(buf: list[str]) -> None:
        if not buf:
            return
        text = " ".join(x.strip() for x in buf).strip()
        if text:
            out.append(f"<p>{inline_md(text)}</p>")
            plain_parts.append(strip_inline(text))
        buf.clear()

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # 구분선
        if stripped in ("---", "***", "___"):
            out.append('<hr class="rule">')
            i += 1
            continue

        # 제목
        if stripped.startswith("### "):
            text = stripped[4:].strip()
            out.append(f"<h3>{inline_md(text)}</h3>")
            plain_parts.append(strip_inline(text))
            i += 1
            continue
        if stripped.startswith("## "):
            text = stripped[3:].strip()
            h2_count += 1
            hid = f"sec-{h2_count}"
            headings.append({"id": hid, "text": strip_inline(text)})
            out.append(f'<h2 id="{hid}">{inline_md(text)}</h2>')
            plain_parts.append(strip_inline(text))
            i += 1
            continue

        # 표
        if "|" in stripped and i + 1 < n and TABLE_SEP_RE.match(lines[i + 1]):
            header = split_table_row(stripped)
            i += 2
            rows: list[list[str]] = []
            while i < n and "|" in lines[i] and lines[i].strip():
                rows.append(split_table_row(lines[i]))
                i += 1
            thead = "".join(f"<th>{inline_md(c)}</th>" for c in header)
            body_rows = []
            for r in rows:
                cells = "".join(f"<td>{inline_md(c)}</td>" for c in r)
                plain_parts.append(strip_inline(" ".join(r)))
                body_rows.append(f"<tr>{cells}</tr>")
            plain_parts.append(strip_inline(" ".join(header)))
            out.append(
                '<div class="table-wrap"><table><thead><tr>'
                + thead
                + "</tr></thead><tbody>"
                + "".join(body_rows)
                + "</tbody></table></div>"
            )
            continue

        # 체크리스트 / 목록
        if re.match(r"^-\s+\[[ xX]\]\s+", stripped):
            items = []
            while i < n and re.match(r"^-\s+\[[ xX]\]\s+", lines[i].strip()):
                t = re.sub(r"^-\s+\[[ xX]\]\s+", "", lines[i].strip())
                plain_parts.append(strip_inline(t))
                items.append(f'<li><span class="box" aria-hidden="true"></span>{inline_md(t)}</li>')
                i += 1
            out.append('<ul class="checklist">' + "".join(items) + "</ul>")
            continue

        if re.match(r"^-\s+", stripped):
            items = []
            while i < n and re.match(r"^-\s+", lines[i].strip()) and not re.match(
                r"^-\s+\[[ xX]\]\s+", lines[i].strip()
            ):
                t = re.sub(r"^-\s+", "", lines[i].strip())
                plain_parts.append(strip_inline(t))
                items.append(f"<li>{inline_md(t)}</li>")
                i += 1
            out.append("<ul>" + "".join(items) + "</ul>")
            continue

        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < n and re.match(r"^\d+\.\s+", lines[i].strip()):
                t = re.sub(r"^\d+\.\s+", "", lines[i].strip())
                plain_parts.append(strip_inline(t))
                items.append(f"<li>{inline_md(t)}</li>")
                i += 1
            out.append('<ol class="numlist">' + "".join(items) + "</ol>")
            continue

        # 인용
        if stripped.startswith("> "):
            buf = []
            while i < n and lines[i].strip().startswith("> "):
                t = lines[i].strip()[2:].strip()
                buf.append(inline_md(t))
                plain_parts.append(strip_inline(t))
                i += 1
            out.append("<blockquote><p>" + " ".join(buf) + "</p></blockquote>")
            continue

        # 문단
        buf = [line]
        i += 1
        while i < n:
            nxt = lines[i]
            nt = nxt.strip()
            if (not nt or nt.startswith("#") or nt.startswith("> ")
                    or re.match(r"^-\s+", nt) or re.match(r"^\d+\.\s+", nt)
                    or nt in ("---", "***", "___")
                    or ("|" in nt and i + 1 < n and TABLE_SEP_RE.match(lines[i + 1]))):
                break
            buf.append(nxt)
            i += 1
        para_buffer_flush(buf)

    plain = unicodedata.normalize("NFC", "\n".join(plain_parts))
    return "\n".join(out), headings, plain


# ---- In-article ads (Google AdSense) ---------------------------------
# Ad unit: "subsites-in-article-auto" (In-article / fluid) shared by all 5 subdomains.
# The adsbygoogle.js loader is already in <head>; only <ins> + push() go into the body.
IN_ARTICLE_AD_SLOT = "6550255881"


def in_article_ad(client: str) -> str:
    """One responsive in-article ad slot (no second adsbygoogle.js <script async>)."""
    return (
        '\n<div class="ad-inarticle">\n'
        '  <ins class="adsbygoogle" style="display:block; text-align:center;"'
        ' data-ad-layout="in-article" data-ad-format="fluid"'
        f' data-ad-client="{esc(client)}" data-ad-slot="{IN_ARTICLE_AD_SLOT}"></ins>\n'
        '  <script>(adsbygoogle = window.adsbygoogle || []).push({});</script>\n'
        '</div>\n'
    )


def inject_in_article_ads(html_body: str, client: str) -> str:
    """Place in-article ads: (1) right after the intro (after the 2nd paragraph, or just
    before the first <h2> when the intro is a single paragraph), and (2) at the end of the
    body when the article is long enough (>= 2,000 plain chars). Max 2 per page."""
    if not client or not IN_ARTICLE_AD_SLOT:
        return html_body
    ad = in_article_ad(client)
    h2s = [m.start() for m in re.finditer(r"<h2[\s>]", html_body)]
    if not h2s:
        ps = [m.end() for m in re.finditer(r"</p>", html_body)]
        if len(ps) < 2:
            return html_body
        return html_body[: ps[1]] + ad + html_body[ps[1] :]
    intro_ps = [m.end() for m in re.finditer(r"</p>", html_body[: h2s[0]])]
    cut = intro_ps[1] if len(intro_ps) >= 2 else h2s[0]
    filled = html_body[:cut] + ad + html_body[cut:]
    plain_chars = len(re.sub(r"<[^>]+>", "", html_body).replace("\n", ""))
    if plain_chars >= 2000:
        filled = filled.rstrip() + "\n" + ad
    return filled


def body_char_count(plain: str) -> int:
    """空白を含む文字数 (改行除く)。"""
    return len(plain.replace("\n", ""))


def reading_char_count(plain: str) -> int:
    """空白を除いた文字数 — 読了時間の計算用。"""
    return len(re.sub(r"\s+", "", plain))


def reading_minutes(chars: int) -> int:
    """日本語: 空白を除いた文字数 ÷ 500字/分 (切り上げ、最小1分)。"""
    return max(1, -(-chars // 500))


FAQ_SECTION_RE = re.compile(r"^##\s+.*(?:FAQ|よくある質問|よくあるご質問|frequently asked|questions people ask).*$", re.I)


def extract_faq(body: str) -> list[dict]:
    """본문 FAQ 섹션에서 Q/A 추출.

    - '### 질문' + 답변 문단 형식
    - '**질문** 답변' 문단 형식
    """
    lines = body.replace("\r\n", "\n").split("\n")
    start = None
    for idx, line in enumerate(lines):
        if line.startswith("## ") and FAQ_SECTION_RE.match(line.strip()):
            start = idx + 1
            break
    if start is None:
        return []
    section: list[str] = []
    for line in lines[start:]:
        if line.startswith("## "):
            break
        section.append(line)
    text = "\n".join(section)
    faqs: list[dict] = []
    if re.search(r"^### ", text, re.M):
        blocks = re.split(r"^### ", text, flags=re.M)[1:]
        for block in blocks:
            q, _, rest = block.partition("\n")
            a = " ".join(x.strip() for x in rest.split("\n") if x.strip())
            q, a = strip_inline(q.strip()), strip_inline(a)
            if q and a:
                faqs.append({"q": q, "a": a})
        return faqs
    paras = [x.strip() for x in re.split(r"\n\s*\n", text) if x.strip()]
    for para in paras:
        m = re.match(r"^\*\*(.+?)\*\*\s*(.*)$", para, re.S)
        if not m:
            continue
        q = strip_inline(m.group(1).strip())
        a = strip_inline(" ".join(m.group(2).split()))
        if q and a:
            faqs.append({"q": q, "a": a})
    return faqs


def faq_jsonld(faqs: list[dict]) -> dict | None:
    if not faqs:
        return None
    return {
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": f["q"],
                "acceptedAnswer": {"@type": "Answer", "text": f["a"]},
            }
            for f in faqs
        ],
    }


def pick_related(post: dict, posts_sorted: list[dict], limit: int = 3) -> list[dict]:
    """클러스터 related(명시) 우선, 부족하면 같은 카테고리·공유 태그 점수순으로 보충."""
    by_slug = {q["slug"]: q for q in posts_sorted}
    picked: list[dict] = []
    for s in post.get("related", []) or []:
        q = by_slug.get(s)
        if q and q["slug"] != post["slug"] and q not in picked:
            picked.append(q)
    if len(picked) < limit:
        orig_tags = set(post.get("tags", []))
        scored = []
        for q in posts_sorted:
            if q["slug"] == post["slug"] or q in picked:
                continue
            score = (3 if q["category"] == post["category"] else 0)
            score += 2 * len(orig_tags & set(q.get("tags", [])))
            scored.append((score, q))
        scored.sort(key=lambda t: -t[0])
        for _, q in scored:
            if len(picked) >= limit:
                break
            picked.append(q)
    return picked[:limit]


# ---------------------------------------------------------------------------
# 템플릿 조각
# ---------------------------------------------------------------------------

FOOTER_LINKS = [
    ("/calculators/", "無料計算機"),
    ("/calculators/furusato/", "ふるさと納税 控除上限額シミュレーター"),
    ("/about/", "運営者情報"),
    ("/privacy/", "プライバシーポリシー"),
    ("/contact/", "お問い合わせ"),
    ("/disclaimer/", "免責事項"),
    ("/feed.xml", "RSS"),
]


def logo_svg(cls: str = "logo-mark") -> str:
    return (
        f'<svg class="{cls}" viewBox="0 0 64 64" width="40" height="40" aria-hidden="true">'
        '<rect width="64" height="64" rx="14" fill="#2e2824"/>'
        '<text x="32" y="44" text-anchor="middle" font-family="Hiragino Mincho ProN, Yu Mincho, Noto Serif JP, serif" font-weight="800" font-size="30" fill="#f6efe3">暮</text>'
        "</svg>"
    )


def head_block(site: dict, *, title: str, description: str, canonical: str,
               og_type: str, og_image: str, jsonld: list | None = None,
               noindex: bool = False, ads: bool = True) -> str:
    base = site["base_url"].rstrip("/")
    img = og_image if og_image.startswith("http") else f"{base}{og_image}"
    ld = ""
    if jsonld:
        payload = jsonld[0] if len(jsonld) == 1 else {"@context": "https://schema.org", "@graph": jsonld}
        ld = (
            '<script type="application/ld+json">'
            + json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
            + "</script>\n"
        )
    robots = '<meta name="robots" content="noindex, follow">\n' if noindex else ""
    return (
        "<!DOCTYPE html>\n"
        f'<html lang="{esc(site["lang"])}">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{esc(title)}</title>\n"
        f'<meta name="description" content="{esc(description)}">\n'
        f'<link rel="canonical" href="{esc(canonical)}">\n'
        + robots
        + '<meta property="og:type" content="' + esc(og_type) + '">\n'
        f'<meta property="og:site_name" content="{esc(site["name"])}">\n'
        f'<meta property="og:locale" content="{esc(site["locale"])}">\n'
        f'<meta property="og:title" content="{esc(title)}">\n'
        f'<meta property="og:description" content="{esc(description)}">\n'
        f'<meta property="og:url" content="{esc(canonical)}">\n'
        f'<meta property="og:image" content="{esc(img)}">\n'
        '<meta property="og:image:width" content="1200">\n'
        '<meta property="og:image:height" content="630">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
        f'<meta name="twitter:title" content="{esc(title)}">\n'
        f'<meta name="twitter:description" content="{esc(description)}">\n'
        f'<meta name="twitter:image" content="{esc(img)}">\n'
        '<meta name="theme-color" content="#2e2824">\n'
        f'<meta name="google-adsense-account" content="{esc(site["adsense_client"])}">\n'
        + (f'<meta name="google-site-verification" content="{esc(site["google_site_verification"])}">\n' if site.get("google_site_verification") else "")
        + (f'<meta name="naver-site-verification" content="{esc(site["naver_site_verification"])}">\n' if site.get("naver_site_verification") else "")
        + '<link rel="icon" href="/favicon.svg" type="image/svg+xml">\n'
        '<link rel="icon" href="/assets/images/favicon-32.png" sizes="32x32" type="image/png">\n'
        '<link rel="apple-touch-icon" href="/assets/images/apple-touch-icon.png">\n'
        '<link rel="stylesheet" href="/assets/style.css">\n'
        f'<link rel="alternate" type="application/rss+xml" title="{esc(site["name"])} RSS" href="/feed.xml">\n'
        # Google AdSense — official-host-gated async loader (ads=False on 404/search/category/archive, and never on private hosts)
        + (
            # Host gate: only official *.koreainsuranceinfo.com hosts load adsbygoogle.js.
            # Private hosts (127.0.0.1, localhost, *.pages.dev previews) request nothing -> no invalid pageviews.
            '<script data-ads-guard="official-host-only">(function(){var h=location.hostname.toLowerCase();'
            'if(h==="koreainsuranceinfo.com"||/(^|\\.)koreainsuranceinfo\\.com$/.test(h)){'
            'var s=document.createElement("script");s.async=true;s.crossOrigin="anonymous";'
            f's.src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={esc(site["adsense_client"])}";'
            'document.head.appendChild(s);}})();</script>\n'
            if ads else ""
        )
        # Google Analytics 4 — gtag.js, 모든 페이지 <head>에 1회
        + (
            f'<script async src="https://www.googletagmanager.com/gtag/js?id={esc(site["ga4_measurement_id"])}"></script>\n'
            f'<script>window.dataLayer = window.dataLayer || []; function gtag(){{dataLayer.push(arguments);}} gtag(\'js\', new Date()); gtag(\'config\', \'{esc(site["ga4_measurement_id"])}\');</script>\n'
            if site.get("ga4_measurement_id") else ""
        )
        + ld
        + "</head>\n"
    )


def header_block(site: dict, active: str) -> str:
    now = kst_now()
    today = f"{now.year}年{now.month}月{now.day}日 ({weekday_ko(now)})"
    cats = site["categories"]

    def nav_link(href: str, label: str, key: str) -> str:
        cur = ' aria-current="page"' if key == active else ""
        return f'<a href="{href}"{cur}>{esc(label)}</a>'

    links = [nav_link("/", "ホーム", "home")]
    for c in cats:
        links.append(nav_link(f'/category/{c["slug"]}/', c["name"], c["slug"]))
    links.append(nav_link("/calculators/", "計算機", "calculators"))
    links.append(nav_link("/search/", "検索", "search"))

    return (
        '<a class="skip-link" href="#main">本文へスキップ</a>\n'
        '<header class="site-header" id="site-header">\n'
        '  <div class="topbar">\n'
        f'    <div class="wrap topbar-inner"><span class="today">{esc(today)}</span>'
        f'<span class="topbar-tag">{esc(site["tagline"])}</span></div>\n'
        "  </div>\n"
        '  <div class="wrap header-inner">\n'
        f'    <a class="brand" href="/" aria-label="{esc(site["name"])} ホーム">{logo_svg()}'
        f'<span class="brand-text"><span class="brand-name">{esc(site["name"])}</span>'
        f'<span class="brand-sub">{esc(site["name_en"])}</span></span></a>\n'
        '    <button class="nav-toggle" type="button" aria-expanded="false" aria-controls="site-nav" aria-label="メニューを開く">'
        '<span></span><span></span><span></span></button>\n'
        f'    <nav class="nav" id="site-nav" aria-label="メインメニュー">{"".join(links)}</nav>\n'
        "  </div>\n"
        "</header>\n"
        '<div class="read-progress" id="read-progress" aria-hidden="true"></div>\n'
    )


def footer_block(site: dict) -> str:
    cats = site["categories"]
    cat_links = "".join(f'<li><a href="/category/{c["slug"]}/">{esc(c["name"])}</a></li>' for c in cats)
    policy_links = "".join(f'<li><a href="{href}">{esc(label)}</a></li>' for href, label in FOOTER_LINKS)
    return (
        '<footer class="site-footer">\n'
        '  <div class="wrap footer-grid">\n'
        '    <div class="footer-brand">\n'
        f'      <a class="brand brand-footer" href="/">{logo_svg()}<span class="brand-name">{esc(site["name"])}</span></a>\n'
        f'      <p>{esc(site["description"])}</p>\n'
        f'      <p class="footer-contact"><span>お問い合わせ</span> <a href="mailto:{esc(site["email"])}">{esc(site["email"])}</a></p>\n'
        "    </div>\n"
        '    <div class="footer-col">\n'
        "      <h2>カテゴリー</h2>\n"
        f"      <ul>{cat_links}</ul>\n"
        "    </div>\n"
        '    <div class="footer-col">\n'
        "      <h2>サイト案内</h2>\n"
        f"      <ul>{policy_links}</ul>\n"
        "    </div>\n"
        "  </div>\n"
        '  <div class="wrap footer-bottom">\n'
        f'    <p class="copy">© {kst_now().year} {esc(site["name"])} · jp.koreainsuranceinfo.com</p>\n'
        '    <p class="disclaimer-mini">本サイトの情報は一般的な案内を目的としており、税務・法務・金融・医療の専門的助言ではありません。 '
        '金額や制度は変わる可能性があるため、公式機関の最新案内もあわせてご確認ください。</p>\n'
        "  </div>\n"
        "</footer>\n"
        '<button class="to-top" id="to-top" type="button" aria-label="ページ上部へ">↑</button>\n'
        '<script src="/assets/main.js" defer></script>\n'
    )


def page_shell(site: dict, *, head_html: str, active: str, main_html: str) -> str:
    return (
        head_html
        + '<body>\n'
        + header_block(site, active)
        + '<main id="main">\n'
        + main_html
        + "</main>\n"
        + footer_block(site)
        + "</body>\n</html>\n"
    )


def cat_by_slug(site: dict) -> dict:
    return {c["slug"]: c for c in site["categories"]}


def post_url(post: dict, site: dict) -> str:
    return f'{site["base_url"].rstrip("/")}/posts/{post["slug"]}/'


def post_card(post: dict, site: dict, *, size: str = "md", show_excerpt: bool = True) -> str:
    cats = cat_by_slug(site)
    c = cats[post["category"]]
    cover = post.get("cover")
    media = ""
    if cover:
        media = (
            f'<a class="card-media" href="/posts/{post["slug"]}/" tabindex="-1" aria-hidden="true">'
            f'<img src="/{esc(cover)}" alt="{esc(post.get("cover_alt", post["title"]))}" '
            f'width="1200" height="630" loading="lazy" decoding="async"></a>'
        )
    excerpt = f'<p class="card-excerpt">{esc(post["excerpt"])}</p>' if show_excerpt else ""
    return (
        f'<article class="card card-{size}">\n'
        f"  {media}\n"
        '  <div class="card-body">\n'
        f'    <a class="pill pill-{esc(c["slug"])}" href="/category/{c["slug"]}/">{esc(c["name"])}</a>\n'
        f'    <h3 class="card-title"><a href="/posts/{post["slug"]}/">{esc(post["title"])}</a></h3>\n'
        f"    {excerpt}\n"
        f'    <div class="meta"><time datetime="{esc(post["date"])}">{esc(date_dot(post["date"]))}</time>'
        f'<span class="dot">·</span><span>読了 {post.get("reading_minutes", 1)}分</span></div>\n'
        "  </div>\n"
        "</article>"
    )


# ---------------------------------------------------------------------------
# 페이지 빌드
# ---------------------------------------------------------------------------

def build() -> int:
    site = json.loads((CONTENT_DIR / "site.json").read_text("utf-8"))
    posts = json.loads((CONTENT_DIR / "posts.json").read_text("utf-8"))
    pages = json.loads((CONTENT_DIR / "pages.json").read_text("utf-8"))
    cats = cat_by_slug(site)
    base = site["base_url"].rstrip("/")
    errors: list[str] = []

    # ---- 검증 ------------------------------------------------------------
    seen = set()
    for idx, p in enumerate(posts):
        where = f"posts[{idx}] {p.get('slug', '?')}"
        for key in ("slug", "title", "category", "date", "description", "excerpt", "body"):
            if not p.get(key):
                errors.append(f"{where}: 必須フィールドなし — {key}")
        slug = p.get("slug", "")
        if not SLUG_RE.match(slug):
            errors.append(f"{where}: slug は英小文字・数字・ハイフンのみ — {slug}")
        if slug in seen:
            errors.append(f"{where}: slug 重複 — {slug}")
        seen.add(slug)
        if p.get("category") not in cats:
            errors.append(f"{where}: 不明なカテゴリー — {p.get('category')}")
        if not DATE_RE.match(p.get("date", "")):
            errors.append(f"{where}: date は YYYY-MM-DD 形式 — {p.get('date')}")
        cover = p.get("cover")
        if cover and not (STATIC_DIR / cover).exists():
            errors.append(f"{where}: cover ファイルなし — static/{cover}")
        if p.get("body"):
            _, _, plain = render_markdown(p["body"])
            cc = body_char_count(plain)
            p["_chars"] = cc
            if cc < MIN_BODY_CHARS:
                errors.append(f"{where}: 本文 {cc}字 — 最小 {MIN_BODY_CHARS}字以上必要")
    if errors:
        print("[build] 検証エラー:", file=sys.stderr)
        for e in errors:
            print("  -", e, file=sys.stderr)
        return 1

    # ---- 정렬 및 파생 값 -------------------------------------------------
    posts_sorted = sorted(posts, key=lambda p: (p["date"], p.get("order", 0)), reverse=True)
    for p in posts_sorted:
        html_body, headings, plain = render_markdown(p["body"])
        p["_html"] = inject_in_article_ads(html_body, site["adsense_client"])
        p["_headings"] = headings
        p["_chars"] = body_char_count(plain)
        p["_reading_chars"] = reading_char_count(plain)
        p["reading_minutes"] = reading_minutes(p["_reading_chars"])
        p["_faq"] = extract_faq(p["body"])
        p["_updated"] = p.get("updated") or p["date"]
        p["_author"] = p.get("author") or site["author"]

    # ---- dist 초기화 -----------------------------------------------------
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True)
    shutil.copytree(STATIC_DIR, OUT_DIR, dirs_exist_ok=True)

    def write(rel: str, text: str) -> None:
        path = OUT_DIR / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    org_ld = {
        "@type": "Organization",
        "name": site["name"],
        "url": base + "/",
        "logo": {"@type": "ImageObject", "url": f"{base}/assets/images/icon-512.png", "width": 512, "height": 512},
        "email": site["email"],
    }
    website_ld = {
        "@type": "WebSite",
        "name": site["name"],
        "url": base + "/",
        "inLanguage": "ja-JP",
        "description": site["description"],
        "publisher": {"@type": "Organization", "name": site["name"]},
        "potentialAction": {
            "@type": "SearchAction",
            "target": f"{base}/search/?q={{search_term_string}}",
            "query-input": "required name=search_term_string",
        },
    }

    # ---- 홈 --------------------------------------------------------------
    featured = next((p for p in posts_sorted if p.get("featured")), posts_sorted[0])
    others = [p for p in posts_sorted if p["slug"] != featured["slug"]]

    fc = cats[featured["category"]]
    hero = (
        '<section class="hero wrap" aria-labelledby="hero-title">\n'
        f'  <a class="hero-media" href="/posts/{featured["slug"]}/" tabindex="-1" aria-hidden="true">'
        f'<img src="/{esc(featured["cover"])}" alt="{esc(featured.get("cover_alt", featured["title"]))}" '
        'width="1200" height="630" fetchpriority="high" decoding="async"></a>\n'
        '  <div class="hero-body">\n'
        f'    <div class="hero-kicker"><span class="pill pill-{esc(fc["slug"])}">{esc(fc["name"])}</span>'
        '<span class="kicker-label">まず読む記事</span></div>\n'
        f'    <h1 id="hero-title" class="hero-title"><a href="/posts/{featured["slug"]}/">{esc(featured["title"])}</a></h1>\n'
        f'    <p class="hero-excerpt">{esc(featured["excerpt"])}</p>\n'
        f'    <div class="meta"><span>{esc(featured["_author"])}</span><span class="dot">·</span>'
        f'<time datetime="{esc(featured["date"])}">{esc(date_ko(featured["date"]))}</time><span class="dot">·</span>'
        f'<span>読了 {featured["reading_minutes"]}分</span></div>\n'
        f'    <a class="btn" href="/posts/{featured["slug"]}/">記事を読む <span aria-hidden="true">→</span></a>\n'
        "  </div>\n"
        "</section>"
    )

    latest_cards = "".join(post_card(p, site) for p in others[:9])
    cat_tiles = ""
    for c in site["categories"]:
        cposts = [p for p in posts_sorted if p["category"] == c["slug"]]
        if cposts:
            lis = "".join(
                f'<li><a href="/posts/{p["slug"]}/">{esc(p["title"])}</a></li>' for p in cposts[:3]
            )
            cat_list = f'<ul class="cat-tile-list">{lis}</ul>'
        else:
            cat_list = '<p class="cat-tile-latest">新しい記事を準備中です</p>'
        cat_tiles += (
            f'<div class="cat-tile cat-tile-{c["slug"]}">'
            f'<span class="cat-tile-count">記事 {len(cposts)}本</span>'
            f'<h3><a href="/category/{c["slug"]}/">{esc(c["name"])}</a></h3>'
            f'<p>{esc(c["desc"])}</p>{cat_list}'
            f'<a class="cat-tile-more" href="/category/{c["slug"]}/">一覧を見る <span aria-hidden="true">→</span></a></div>\n'
        )

    tag_count: dict[str, int] = {}
    for p in posts_sorted:
        for t in p.get("tags", []):
            tag_count[t] = tag_count.get(t, 0) + 1
    tags_sorted = sorted(tag_count.items(), key=lambda kv: (-kv[1], kv[0]))
    tag_cloud = "".join(
        f'<a class="tag" href="/search/?q={quote(t)}">{esc(t)}</a>' for t, _ in tags_sorted[:14]
    )

    home_main = (
        hero
        + calculator_pages.home_calc_section()
        + '\n<section class="section wrap" aria-labelledby="latest-title">\n'
        '  <div class="section-head"><h2 id="latest-title">新着記事</h2>'
        '<div class="section-links"><a class="section-more" href="/articles/">すべての記事 <span aria-hidden="true">→</span></a>'
        '<a class="section-more" href="/feed.xml">RSSで購読 <span aria-hidden="true">→</span></a></div></div>\n'
        f'  <div class="grid grid-2">{latest_cards}</div>\n'
        "</section>\n"
        '<section class="section wrap" aria-labelledby="cats-title">\n'
        '  <div class="section-head"><h2 id="cats-title">カテゴリー</h2></div>\n'
        f'  <div class="cat-tiles">{cat_tiles}</div>\n'
        "</section>\n"
        '<section class="section wrap" aria-labelledby="tags-title">\n'
        '  <div class="section-head"><h2 id="tags-title">テーマから探す</h2></div>\n'
        f'  <div class="tags">{tag_cloud}</div>\n'
        "</section>\n"
        '<section class="section wrap" aria-labelledby="trust-title">\n'
        '  <div class="trust-box">\n'
        '    <div><p class="eyebrow">EDITORIAL STANDARD</p>'
        '<h2 id="trust-title">数字には出典を、金額には確認日を</h2>\n'
        '<p>暮らしメモは、総務省・国税庁・金融庁などの公的機関が公表する資料や窓口の案内を先に確認して記事を書きます。 '
        'すべての記事の末尾には公式の出典リンクと確認日があり、確認できない推測は書きません。</p></div>\n'
        '    <div class="trust-links"><a class="btn btn-ghost" href="/about/">編集方針を見る</a>'
        '<a class="btn btn-ghost" href="/privacy/">プライバシーポリシー</a></div>\n'
        "  </div>\n"
        "</section>"
    )
    home_title = f'{site["name"]} | お金・制度と暮らしの実用メモ'
    home_head = head_block(
        site, title=home_title, description=site["description"], canonical=base + "/",
        og_type="website", og_image="/assets/images/og-default.jpg", jsonld=[org_ld, website_ld],
    )
    write("index.html", page_shell(site, head_html=home_head, active="home", main_html=home_main))

    # ---- 카테고리 페이지 -------------------------------------------------
    for c in site["categories"]:
        cposts = [p for p in posts_sorted if p["category"] == c["slug"]]
        cards = "".join(post_card(p, site, size="lg") for p in cposts)
        if not cposts:
            cards = '<p class="empty">このカテゴリーにはまだ記事がありません。まもなく公開します。</p>'
        main = (
            '<section class="page-head wrap">\n'
            f'  <nav class="breadcrumb" aria-label="パンくず"><a href="/">ホーム</a><span aria-hidden="true">›</span><span>{esc(c["name"])}</span></nav>\n'
            f'  <p class="eyebrow">CATEGORY</p>\n'
            f'  <h1>{esc(c["name"])}</h1>\n'
            f'  <p class="lede">{esc(c["desc"])}</p>\n'
            f'  <p class="count">記事 {len(cposts)}本</p>\n'
            "</section>\n"
            '<section class="section wrap">\n'
            f'  <div class="grid grid-2">{cards}</div>\n'
            "</section>"
        )
        canonical = f'{base}/category/{c["slug"]}/'
        ld = [
            {
                "@type": "CollectionPage",
                "name": f'{c["name"]} — {site["name"]}',
                "url": canonical,
                "description": c["desc"],
                "inLanguage": "ja-JP",
                "isPartOf": {"@type": "WebSite", "name": site["name"], "url": base + "/"},
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "ホーム", "item": base + "/"},
                    {"@type": "ListItem", "position": 2, "name": c["name"], "item": canonical},
                ],
            },
        ]
        head = head_block(
            site, title=f'{c["name"]} | {site["name"]}',
            description=f'{c["name"]} — {c["desc"]}', canonical=canonical,
            og_type="website", og_image="/assets/images/og-default.jpg", jsonld=ld,
            noindex=len(cposts) < 2, ads=False,
        )
        write(f'category/{c["slug"]}/index.html',
              page_shell(site, head_html=head, active=c["slug"], main_html=main))

    # ---- 전체 글 보기 -----------------------------------------------------
    all_cards = "".join(post_card(p, site, size="lg") for p in posts_sorted)
    articles_main = (
        '<section class="page-head wrap">\n'
        '  <nav class="breadcrumb" aria-label="パンくず"><a href="/">ホーム</a><span aria-hidden="true">›</span><span>すべての記事</span></nav>\n'
        '  <p class="eyebrow">ALL ARTICLES</p>\n'
        '  <h1>すべての記事</h1>\n'
        f'  <p class="lede">{esc(site["name"])}に公開された記事 {len(posts_sorted)}本を新しい順にまとめました。</p>\n'
        f'  <p class="count">記事 {len(posts_sorted)}本</p>\n'
        "  </section>\n"
        '<section class="section wrap">\n'
        f'  <div class="grid grid-2">{all_cards}</div>\n'
        "  </section>"
    )
    articles_canonical = f"{base}/articles/"
    articles_ld = [
        {
            "@type": "CollectionPage",
            "name": f'すべての記事 — {site["name"]}',
            "url": articles_canonical,
            "description": f'{site["name"]}のすべての記事一覧',
            "inLanguage": "ja-JP",
            "isPartOf": {"@type": "WebSite", "name": site["name"], "url": base + "/"},
        },
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "ホーム", "item": base + "/"},
                {"@type": "ListItem", "position": 2, "name": "すべての記事", "item": articles_canonical},
            ],
        },
    ]
    articles_head = head_block(
        site, title=f'すべての記事 | {site["name"]}',
        description=f'{site["name"]}のすべての記事を新しい順にまとめました。',
        canonical=articles_canonical, og_type="website",
        og_image="/assets/images/og-default.jpg", jsonld=articles_ld, ads=False,
    )
    write("articles/index.html",
          page_shell(site, head_html=articles_head, active="", main_html=articles_main))

    # ---- 글 페이지 -------------------------------------------------------
    for i, p in enumerate(posts_sorted):
        c = cats[p["category"]]
        canonical = post_url(p, site)
        cover = p.get("cover") or "assets/images/og-default.jpg"
        toc = ""
        if len(p["_headings"]) >= 3:
            items = "".join(
                f'<li><a href="#{h["id"]}">{esc(h["text"])}</a></li>' for h in p["_headings"]
            )
            toc = (
                '<nav class="toc" aria-label="目次">\n'
                '  <p class="toc-title">目次</p>\n'
                f"  <ol>{items}</ol>\n"
                "</nav>\n"
            )
        summary = ""
        if p.get("summary"):
            lis = "".join(f"<li>{inline_md(s)}</li>" for s in p["summary"])
            summary = (
                '<aside class="summary-box" aria-label="この記事の要点">\n'
                '  <p class="summary-title">この記事の要点</p>\n'
                f"  <ul>{lis}</ul>\n"
                "</aside>\n"
            )
        tags = ""
        if p.get("tags"):
            tags = '<div class="tags tags-post">' + "".join(
                f'<a class="tag" href="/search/?q={quote(t)}">#{esc(t)}</a>' for t in p["tags"]
            ) + "</div>"
        sources = ""
        if p.get("sources"):
            sitems = "".join(
                f'<li><a href="{esc(s["url"])}" target="_blank" rel="noopener noreferrer">{esc(s["label"])}</a></li>'
                for s in p["sources"]
            )
            sources = (
                '<section class="sources" aria-labelledby="sources-title">\n'
                '  <h2 id="sources-title">公式の出典</h2>\n'
                f"  <ul>{sitems}</ul>\n"
                "</section>\n"
            )
        # 관련 글 — 클러스터 3개
        related = pick_related(p, posts_sorted, 3)
        related_html = ""
        if related:
            related_html = (
                '<section class="section related wrap" aria-labelledby="related-title">\n'
                '  <div class="section-head"><h2 id="related-title">あわせて読みたい記事</h2></div>\n'
                f'  <div class="grid grid-3">{"".join(post_card(q, site) for q in related)}</div>\n'
                "</section>\n"
            )
        prev_post = posts_sorted[i - 1] if i > 0 else None
        next_post = posts_sorted[i + 1] if i + 1 < len(posts_sorted) else None
        pn = '<nav class="post-nav" aria-label="前後の記事">'
        pn += (
            f'<a class="pn prev" href="/posts/{prev_post["slug"]}/"><span>新しい記事</span><strong>{esc(prev_post["title"])}</strong></a>'
            if prev_post else '<span class="pn prev is-empty"></span>'
        )
        pn += (
            f'<a class="pn next" href="/posts/{next_post["slug"]}/"><span>前の記事</span><strong>{esc(next_post["title"])}</strong></a>'
            if next_post else '<span class="pn next is-empty"></span>'
        )
        pn += "</nav>"

        credit = f' · 写真 {esc(p["cover_credit"])}' if p.get("cover_credit") else ""
        main = (
            '<article class="post">\n'
            '  <header class="post-head wrap">\n'
            f'    <nav class="breadcrumb" aria-label="パンくず"><a href="/">ホーム</a><span aria-hidden="true">›</span>'
            f'<a href="/category/{c["slug"]}/">{esc(c["name"])}</a><span aria-hidden="true">›</span><span class="current">{esc(p["title"])}</span></nav>\n'
            f'    <a class="pill pill-{esc(c["slug"])}" href="/category/{c["slug"]}/">{esc(c["name"])}</a>\n'
            f'    <h1 class="post-title">{esc(p["title"])}</h1>\n'
            f'    <p class="post-desc">{esc(p["description"])}</p>\n'
            f'    <div class="meta meta-post"><span class="author">{esc(p["_author"])}</span><span class="dot">·</span>'
            f'<span>公開 <time datetime="{esc(p["date"])}">{esc(date_ko(p["date"]))}</time></span><span class="dot">·</span>'
            f'<span>更新 <time datetime="{esc(p["_updated"])}">{esc(date_ko(p["_updated"]))}</time></span><span class="dot">·</span>'
            f'<span>読了 {p["reading_minutes"]}分</span><span class="dot">·</span><span>本文 {p["_chars"]:,}字</span></div>\n'
            "  </header>\n"
            '  <figure class="post-cover wrap">\n'
            f'    <img src="/{esc(cover)}" alt="{esc(p.get("cover_alt", p["title"]))}" width="1200" height="630" fetchpriority="high" decoding="async">\n'
            f'    <figcaption>{esc(p.get("cover_alt", p["title"]))}{credit}</figcaption>\n'
            "  </figure>\n"
            '  <div class="post-layout wrap">\n'
            '    <div class="post-main">\n'
            f"      {summary}"
            f'      <div class="post-body">\n{p["_html"]}\n      </div>\n'
            f"      {sources}"
            f"      {tags}"
            '      <div class="author-box">\n'
            f'        <div class="author-avatar" aria-hidden="true">{logo_svg()}</div>\n'
            '        <div>\n'
            f'          <p class="author-name">{esc(p["_author"])}</p>\n'
            f'          <p class="author-note">{esc(site["author_note"])}</p>\n'
            f'          <p class="author-meta">公開日 {esc(date_ko(p["date"]))} · 最終更新日 {esc(date_ko(p["_updated"]))}'
            + ' · この記事は一般的な情報案内であり、税務・法務・金融の専門的助言ではありません。</p>\n'
            "        </div>\n"
            "      </div>\n"
            '      <div class="subscribe-box">\n'
            '        <p class="subscribe-title">新着記事を受け取る</p>\n'
            f'        <p>新しい記事は <a href="/feed.xml">RSS</a> ですぐ受け取れます。メールでの購読を希望される方は <a href="mailto:{esc(site["email"])}?subject={quote("暮らしメモ 購読申込")}">購読申込メール</a> をお送りください。</p>\n'
            '      </div>\n'
            f"      {pn}\n"
            "    </div>\n"
            "    <aside class=\"post-side\">\n"
            f"      {toc}"
            '      <div class="side-box">\n'
            '        <p class="side-title">公式の出典を確認</p>\n'
            '        <p>金額や日程は変わる可能性があります。申込み・申告の前に、本文下の公式出典で最新の案内をご確認ください。</p>\n'
            '      </div>\n'
            '      <div class="side-box side-ad-note">\n'
            '        <p class="side-title">広告について</p>\n'
            '        <p>このページには Google AdSense の広告が表示されることがあります。広告主は記事の内容に関与しません。</p>\n'
            '      </div>\n'
            "    </aside>\n"
            "  </div>\n"
            f"  {related_html}"
            "</article>"
        )
        ld_article = {
            "@type": "Article",
            "headline": p["title"],
            "description": p["description"],
            "image": [f'{base}/{cover}'],
            "datePublished": f'{p["date"]}T09:00:00+09:00',
            "dateModified": f'{p["_updated"]}T09:00:00+09:00',
            "inLanguage": "ja-JP",
            "articleSection": c["name"],
            "keywords": ", ".join(p.get("tags", [])),
            "author": {"@type": "Organization", "name": p["_author"], "url": base + "/about/"},
            "publisher": {
                "@type": "Organization",
                "name": site["name"],
                "logo": {"@type": "ImageObject", "url": f"{base}/assets/images/icon-512.png", "width": 512, "height": 512},
            },
            "mainEntityOfPage": {"@type": "WebPage", "@id": canonical},
            "isPartOf": {"@type": "WebSite", "name": site["name"], "url": base + "/"},
        }
        ld_bread = {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "ホーム", "item": base + "/"},
                {"@type": "ListItem", "position": 2, "name": c["name"], "item": f'{base}/category/{c["slug"]}/'},
                {"@type": "ListItem", "position": 3, "name": p["title"], "item": canonical},
            ],
        }
        title = f'{p["title"]} | {site["name"]}'
        post_jsonld = [ld_article, ld_bread]
        faq_obj = faq_jsonld(p.get("_faq") or [])
        if faq_obj:
            post_jsonld.append(faq_obj)
        head = head_block(
            site, title=title, description=p["description"], canonical=canonical,
            og_type="article", og_image=f'/{cover}', jsonld=post_jsonld,
        )
        write(f'posts/{p["slug"]}/index.html',
              page_shell(site, head_html=head, active=c["slug"], main_html=main))

    # ---- 고정 페이지 (소개·개인정보처리방침·문의·면책조항) ----------------
    for pg in pages:
        html_body, headings, plain = render_markdown(pg["body"])
        canonical = f'{base}/{pg["slug"]}/'
        main = (
            '<article class="page">\n'
            '  <header class="page-head wrap">\n'
            f'    <nav class="breadcrumb" aria-label="パンくず"><a href="/">ホーム</a><span aria-hidden="true">›</span><span>{esc(pg["title"])}</span></nav>\n'
            f'    <p class="eyebrow">{esc(pg.get("eyebrow", "ABOUT"))}</p>\n'
            f'    <h1>{esc(pg["title"])}</h1>\n'
            f'    <p class="lede">{esc(pg["description"])}</p>\n'
            f'    <p class="count">施行・基準日 {esc(date_ko(pg.get("updated", site.get("founded", "2026-12-25"))))}</p>\n'
            "  </header>\n"
            '  <div class="page-body wrap">\n'
            f'    <div class="prose">{html_body}</div>\n'
            "  </div>\n"
            "</article>"
        )
        ld_page = {
            "@type": "WebPage",
            "name": pg["title"],
            "url": canonical,
            "description": pg["description"],
            "inLanguage": "ja-JP",
            "isPartOf": {"@type": "WebSite", "name": site["name"], "url": base + "/"},
        }
        head = head_block(
            site, title=f'{pg["title"]} | {site["name"]}', description=pg["description"],
            canonical=canonical, og_type="website", og_image="/assets/images/og-default.jpg",
            jsonld=[ld_page],
        )
        write(f'{pg["slug"]}/index.html',
              page_shell(site, head_html=head, active=pg["slug"], main_html=main))

    # ---- 무료 계산기 페이지 (/calculators/, /calculators/furusato/) -----
    calc_pages_out, calc_sitemap = calculator_pages.calculator_pages(
        site, base, head_block, page_shell, in_article_ad, esc
    )
    for rel, html_text in calc_pages_out:
        write(rel, html_text)

    # ---- 검색 페이지 -----------------------------------------------------
    search_main = (
        '<section class="page-head wrap">\n'
        '  <nav class="breadcrumb" aria-label="パンくず"><a href="/">ホーム</a><span aria-hidden="true">›</span><span>検索</span></nav>\n'
        '  <p class="eyebrow">SEARCH</p>\n'
        '  <h1>記事を探す</h1>\n'
        '  <p class="lede">タイトル・要約・タグから、検索語に合う記事を探せます。</p>\n'
        "</section>\n"
        '<section class="section wrap">\n'
        '  <form class="search-form" id="search-form" role="search" action="/search/" method="get">\n'
        '    <label class="sr-only" for="search-input">検索語</label>\n'
        '    <input id="search-input" name="q" type="search" placeholder="例: ふるさと納税, 新NISA, 防災" autocomplete="off">\n'
        '    <button class="btn" type="submit">検索</button>\n'
        "  </form>\n"
        '  <p class="search-status" id="search-status" aria-live="polite"></p>\n'
        '  <div class="grid grid-2" id="search-results"></div>\n'
        "</section>"
    )
    head = head_block(
        site, title=f'検索 | {site["name"]}', description="暮らしメモの記事検索",
        canonical=f"{base}/search/", og_type="website", og_image="/assets/images/og-default.jpg",
        noindex=True, ads=False,
    )
    write("search/index.html", page_shell(site, head_html=head, active="search", main_html=search_main))

    # ---- 검색 색인 -------------------------------------------------------
    index = [
        {
            "title": p["title"], "url": f'/posts/{p["slug"]}/', "category": cats[p["category"]]["name"],
            "catSlug": p["category"], "date": p["date"], "description": p["description"],
            "excerpt": p["excerpt"], "tags": p.get("tags", []), "cover": p.get("cover", ""),
            "readingMinutes": p["reading_minutes"],
        }
        for p in posts_sorted
    ]
    write("search-index.json", json.dumps(index, ensure_ascii=False))

    # ---- 404 -------------------------------------------------------------
    main_404 = (
        '<section class="notfound wrap">\n'
        '  <p class="eyebrow">ERROR 404</p>\n'
        '  <h1>ページが見つかりません</h1>\n'
        '  <p class="lede">アドレスが変わったか、記事が取り下げられた可能性があります。ホームに戻るか、下から記事を探してください。</p>\n'
        '  <div class="trust-links"><a class="btn" href="/">ホームへ</a><a class="btn btn-ghost" href="/search/">記事を探す</a></div>\n'
        "</section>"
    )
    head = head_block(
        site, title=f'ページが見つかりません | {site["name"]}',
        description="お探しのページが見つかりません。", canonical=f"{base}/404.html",
        og_type="website", og_image="/assets/images/og-default.jpg", noindex=True, ads=False,
    )
    write("404.html", page_shell(site, head_html=head, active="", main_html=main_404))

    # ---- robots.txt · sitemap.xml · feed.xml -----------------------------
    write(
        "robots.txt",
        f"User-agent: *\nAllow: /\n\nSitemap: {base}/sitemap.xml\n",
    )

    latest_date = max((p["_updated"] for p in posts_sorted), default=site.get("founded", "2026-12-25"))
    urls: list[tuple[str, str, str, str]] = [  # (loc, lastmod, changefreq, priority)
        (base + "/", latest_date, "daily", "1.0"),
    ]
    for c in site["categories"]:
        cposts = [p for p in posts_sorted if p["category"] == c["slug"]]
        if len(cposts) < 2:
            continue  # 글 5편 미만(noindex) 카테고리는 사이트맵에서 제외
        urls.append((f'{base}/category/{c["slug"]}/', max(p["_updated"] for p in cposts), "weekly", "0.7"))
    urls.append((f"{base}/articles/", latest_date, "daily", "0.6"))
    urls.extend(calc_sitemap)
    for p in posts_sorted:
        urls.append((post_url(p, site), p["_updated"], "monthly", "0.8"))
    for pg in pages:
        urls.append((f'{base}/{pg["slug"]}/', pg.get("updated", latest_date), "yearly", "0.4"))
    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, lm, cf, pr in urls:
        sm.append(
            f"  <url><loc>{esc(loc)}</loc><lastmod>{esc(lm)}</lastmod>"
            f"<changefreq>{cf}</changefreq><priority>{pr}</priority></url>"
        )
    sm.append("</urlset>\n")
    write("sitemap.xml", "\n".join(sm))

    rss = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">',
        "<channel>",
        f"  <title>{esc(site['name'])} — {esc(site['tagline'])}</title>",
        f"  <link>{esc(base)}/</link>",
        f"  <description>{esc(site['description'])}</description>",
        "  <language>ja</language>",
        f'  <atom:link href="{esc(base)}/feed.xml" rel="self" type="application/rss+xml"/>',
    ]
    for p in posts_sorted[:30]:
        rss.append("  <item>")
        rss.append(f"    <title>{esc(p['title'])}</title>")
        rss.append(f"    <link>{esc(post_url(p, site))}</link>")
        rss.append(f'    <guid isPermaLink="true">{esc(post_url(p, site))}</guid>')
        rss.append(f"    <pubDate>{rfc822(p['date'])}</pubDate>")
        rss.append(f"    <category>{esc(cats[p['category']]['name'])}</category>")
        rss.append(f"    <description>{esc(p['excerpt'])}</description>")
        rss.append("  </item>")
    rss.append("</channel>")
    rss.append("</rss>\n")
    write("feed.xml", "\n".join(rss))

    # ---- 결과 요약 -------------------------------------------------------
    files = sorted(str(f.relative_to(OUT_DIR)) for f in OUT_DIR.rglob("*") if f.is_file())
    print(f"[build] OK — {len(files)} files, {len(posts_sorted)} posts, {len(pages)} pages")
    for p in posts_sorted:
        print(f"  - /posts/{p['slug']}/  ({p['date']}, {p['_chars']}字, {p['reading_minutes']}分)")
    return 0


if __name__ == "__main__":
    sys.exit(build())
