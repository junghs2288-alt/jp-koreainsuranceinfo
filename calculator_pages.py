#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
暮らしメモ — 無料計算機ページ（ハブ / ふるさと納税 控除上限額かんたんシミュレーター）生成モジュール。

build.py から import して呼び出します。build.py が渡す head_block / page_shell /
in_article_ad / esc をそのまま使い、既存のヘッダー・フッター・AdSense スロット
（6550255881）・GA4・デザインを維持します。外部スクリプト・サーバー呼び出しなしで、
100% クライアント JS で計算します。
"""

from __future__ import annotations

CALC_LASTMOD = "2027-01-01"

# ---------------------------------------------------------------------------
# 計算エンジン（static/assets/calculators/furusato.js と同じ計算式の Python 版）
#   サーバー側の初期表示（JavaScript 無効時・SEO 用）を JS と同じ値にするため
# ---------------------------------------------------------------------------

FUKKO = 1.021

BRACKETS = [
    (1949000, 0.05, "195万円以下"),
    (3299000, 0.10, "195万円超330万円以下"),
    (6949000, 0.20, "330万円超695万円以下"),
    (8999000, 0.23, "695万円超900万円以下"),
    (17999000, 0.33, "900万円超1,800万円以下"),
    (39999000, 0.40, "1,800万円超4,000万円以下"),
    (float("inf"), 0.45, "4,000万円超"),
]

# (id, ラベル, 配偶者控除, 高校生, 大学生)
FAMILIES = [
    ("single", "独身（配偶者なし）", 0, 0, 0),
    ("dual", "夫婦（共働き・配偶者控除なし）", 0, 0, 0),
    ("dual_hs", "共働き＋子1人（高校生 16〜18歳）", 0, 1, 0),
    ("dual_univ", "共働き＋子1人（大学生 19〜22歳）", 0, 0, 1),
    ("dual_hs_univ", "共働き＋子2人（大学生＋高校生）", 0, 1, 1),
    ("spouse", "夫婦（配偶者に収入なし）", 1, 0, 0),
    ("spouse_hs", "夫婦＋子1人（高校生 16〜18歳）", 1, 1, 0),
    ("spouse_univ", "夫婦＋子1人（大学生 19〜22歳）", 1, 0, 1),
    ("spouse_hs_univ", "夫婦＋子2人（大学生＋高校生）", 1, 1, 1),
]

TABLE_INCOMES = [
    2000000, 3000000, 4000000, 5000000, 6000000, 7000000, 8000000,
    9000000, 10000000, 11000000, 12000000, 13000000, 14000000, 15000000,
]


def _floor1000(x: float) -> int:
    return int(x // 1000) * 1000


def _format_num(n: float) -> str:
    return f"{int(round(n)):,}"


def _format_yen(n: float) -> str:
    return _format_num(n) + "円"


def _family(fid: str):
    for f in FAMILIES:
        if f[0] == fid:
            return f
    return FAMILIES[0]


def salary_deduction(income: int) -> int:
    if income <= 2200000:
        return 740000
    if income <= 3600000:
        return int(income * 0.30 + 80000)
    if income <= 6600000:
        return int(income * 0.20 + 440000)
    if income <= 8500000:
        return int(income * 0.10 + 1100000)
    return 1950000


def _salary_deduction_rule(income: int) -> str:
    if income <= 2200000:
        return "220万円以下は740,000円"
    if income <= 3600000:
        return f"{_format_yen(income)} × 30% + 80,000円"
    if income <= 6600000:
        return f"{_format_yen(income)} × 20% + 440,000円"
    if income <= 8500000:
        return f"{_format_yen(income)} × 10% + 1,100,000円"
    return "850万円超は上限1,950,000円"


def _income_basic_deduction(total_income: int) -> int:
    if total_income <= 1320000:
        return 1040000
    if total_income <= 3360000:
        return 620000
    if total_income <= 4890000:
        return 620000
    if total_income <= 6550000:
        return 670000
    if total_income <= 23500000:
        return 620000
    if total_income <= 24000000:
        return 480000
    if total_income <= 24500000:
        return 320000
    if total_income <= 25000000:
        return 160000
    return 0


def _resident_basic_deduction(total_income: int) -> int:
    if total_income <= 24000000:
        return 430000
    if total_income <= 24500000:
        return 290000
    if total_income <= 25000000:
        return 150000
    return 0


def _bracket(taxable: int):
    if taxable <= 0:
        return 0.0, ""
    for mx, rate, rng in BRACKETS:
        if taxable <= mx:
            return rate, rng
    return 0.45, BRACKETS[-1][2]


def calc(income_yen, family_id: str = "single", other: int = 0):
    try:
        income = int(float(income_yen))
    except (TypeError, ValueError):
        return None
    if income <= 0:
        return None
    _, label, spouse, hs, univ = _family(family_id)
    other = max(0, int(other or 0))

    emp_ded = salary_deduction(income)
    employment = max(0, _floor1000(income - emp_ded))
    social = int(income * 0.15)
    total_income = employment

    basic_res = _resident_basic_deduction(total_income)
    basic_inc = _income_basic_deduction(total_income)

    spouse_res = spouse_inc = spouse_diff = 0
    if spouse:
        if total_income <= 9000000:
            spouse_res, spouse_inc, spouse_diff = 330000, 380000, 50000
        elif total_income <= 9500000:
            spouse_res, spouse_inc, spouse_diff = 220000, 260000, 40000
        elif total_income <= 10000000:
            spouse_res, spouse_inc, spouse_diff = 110000, 130000, 20000

    dep_res = hs * 330000 + univ * 450000
    dep_inc = hs * 380000 + univ * 630000
    dep_diff = hs * 50000 + univ * 180000

    res_taxable = max(0, _floor1000(employment - social - basic_res - spouse_res - dep_res - other))
    diff_sum = 50000 + spouse_diff + dep_diff
    adjustment = 0
    if total_income <= 25000000:
        if res_taxable <= 2000000:
            adjustment = int(min(diff_sum, res_taxable) * 0.05)
        else:
            adjustment = int(max(diff_sum - (res_taxable - 2000000), 50000) * 0.05)
    res_levy = max(0, int(res_taxable * 0.10) - adjustment)

    inc_taxable = max(0, _floor1000(employment - social - basic_inc - spouse_inc - dep_inc - other))
    rate, rate_range = _bracket(inc_taxable)

    denominator = 0.90 - rate * FUKKO
    raw_limit = res_levy * 0.20 / denominator + 2000
    cap_by_income = _floor1000(employment * 0.30) + 2000
    if raw_limit > cap_by_income:
        raw_limit = cap_by_income
    limit = _floor1000(raw_limit)
    if limit < 2000:
        limit = 2000

    return {
        "income": income, "family_id": family_id, "family_label": label, "spouse": spouse,
        "hs": hs, "univ": univ, "other": other,
        "salary_deduction": emp_ded, "employment": employment, "social": social,
        "basic_resident": basic_res, "basic_income": basic_inc,
        "spouse_resident": spouse_res, "spouse_income": spouse_inc, "spouse_diff": spouse_diff,
        "dependent_resident": dep_res, "dependent_income": dep_inc, "dependent_diff": dep_diff,
        "diff_sum": diff_sum, "resident_taxable": res_taxable, "adjustment": adjustment,
        "resident_levy": res_levy, "income_taxable": inc_taxable,
        "rate": rate, "rate_pct": int(round(rate * 100)), "rate_range": rate_range,
        "raw_limit": raw_limit, "limit": limit, "net_donation": max(0, limit - 2000),
    }


def _breakdown_rows_html(r: dict) -> str:
    fc = r["spouse"]
    fam_label = r["family_label"]
    rows = []

    def row(label: str, amount: str, basis: str) -> None:
        rows.append(
            f'<tr><th scope="row">{label}</th><td class="num">{amount}'
            f'</td><td class="basis">{basis}</td></tr>'
        )

    row("給与収入（額面）", _format_yen(r["income"]), "源泉徴収票の「支払金額」")
    row("給与所得控除", _format_yen(r["salary_deduction"]),
        "令和8・9年分：" + _salary_deduction_rule(r["income"]))
    row("給与所得", _format_yen(r["employment"]), "給与収入 − 給与所得控除")
    row("社会保険料控除", _format_yen(r["social"]), "給与収入 × 15% と仮定")
    row("基礎控除（住民税）", _format_yen(r["basic_resident"]), "合計所得2,400万円以下は43万円")
    row("配偶者控除（住民税）", _format_yen(r["spouse_resident"]),
        (f"配偶者控除あり（{fam_label}）") if fc else "配偶者控除なしのため0円")
    row("扶養控除（住民税）", _format_yen(r["dependent_resident"]),
        f"高校生{r['hs']}人×33万円 ＋ 大学生{r['univ']}人×45万円")
    if r["other"] > 0:
        row("その他の所得控除", _format_yen(r["other"]), "iDeCo・医療費控除などの入力値")
    row("住民税の課税所得", _format_yen(r["resident_taxable"]), "給与所得 − 所得控除（1,000円未満切捨て）")
    row("住民税所得割額", _format_yen(r["resident_levy"]),
        "課税所得 × 10% − 調整控除 " + _format_yen(r["adjustment"]))
    row("所得税の課税所得", _format_yen(r["income_taxable"]),
        "給与所得 − 所得税の所得控除（基礎控除 " + _format_yen(r["basic_income"]) + " など）")
    if r["rate"] > 0:
        rate_basis = f"課税所得 {r['rate_range']}（復興特別所得税込み {r['rate'] * FUKKO * 100:.2f}%）"
    else:
        rate_basis = "所得税の課税所得が0円のため0%"
    row("所得税の限界税率", f"{r['rate_pct']}%", rate_basis)
    row("<strong>控除上限額（目安）</strong>", "<strong>" + _format_yen(r["limit"]) + "</strong>",
        f"所得割 {_format_yen(r['resident_levy'])} × 20% ÷ (90% − {r['rate_pct']}% × 1.021) + 2,000円 = "
        f"{_format_yen(round(r['raw_limit']))} → 1,000円未満切捨て")
    return "\n".join(rows)


def _annual_rows(income_yen: int, family_id: str, other: int) -> list[dict]:
    incomes = list(TABLE_INCOMES)
    cur_row = (income_yen // 10000) * 10000
    if 1000000 <= cur_row <= 15000000 and cur_row not in incomes:
        incomes.append(cur_row)
        incomes.sort()
    rows = []
    for inc in incomes:
        r = calc(inc, family_id, other)
        rows.append({"income": inc, "limit": r["limit"] if r else 0, "is_you": inc == cur_row})
    return rows


def _annual_rows_html(rows: list[dict]) -> str:
    base = 0
    for it in rows:
        if it["is_you"]:
            base = it["limit"]
    out = []
    for it in rows:
        if it["is_you"]:
            diff = "あなたの年収"
        elif not base:
            diff = "—"
        elif it["limit"] == base:
            diff = "±0円"
        else:
            sign = "+" if it["limit"] > base else "−"
            diff = sign + _format_yen(abs(it["limit"] - base))
        cls = ' class="is-you"' if it["is_you"] else ""
        you = "（あなたの年収）" if it["is_you"] else ""
        out.append(
            f'<tr{cls}><th scope="row">{_format_num(it["income"] / 10000)}万円{you}</th>'
            f'<td class="num">{_format_yen(it["limit"])}</td><td>{diff}</td></tr>'
        )
    return "\n".join(out)


def _summary_text(r: dict) -> dict:
    sub = (f"年収{_format_num(r['income'] / 10000)}万円・{r['family_label']}"
           f" · 所得税の限界税率 {r['rate_pct']}%")
    if r["rate"] > 0:
        sub += f"（復興特別所得税込み {r['rate'] * FUKKO * 100:.2f}%）"
    if r["limit"] <= 2000:
        note = f"所得割額が少ないため、控除の効果はほとんどありません（目安 {_format_yen(r['limit'])}）。"
    else:
        note = (f"年収{_format_num(r['income'] / 10000)}万円・{r['family_label']}の場合、"
                f"控除上限額は{_format_yen(r['limit'])}（目安）です。この範囲なら自己負担は2,000円で済みます。")
    return {
        "limit": _format_yen(r["limit"]),
        "sub": sub,
        "levy": _format_yen(r["resident_levy"]),
        "rate": f"{r['rate_pct']}%",
        "net": _format_yen(r["net_donation"]),
        "note": note,
    }


# ---------------------------------------------------------------------------
# FAQ（画面表示 + FAQPage JSON-LD 共用）
# ---------------------------------------------------------------------------

FURUSATO_FAQ = [
    (
        "年収500万円・独身だと、ふるさと納税の控除上限額はいくらですか?",
        "給与収入のみ、社会保険料控除を給与収入の15%と仮定した場合、控除上限額の目安は61,000円です。"
        "自己負担2,000円を除く59,000円が所得税と住民税から控除されます。配偶者や扶養親族がいると控除上限額は下がります。",
    ),
    (
        "このシミュレーターはどんな計算式を使っていますか?",
        "総務省「ふるさと納税のしくみ｜税金の控除について」が示す「控除上限額 = 住民税所得割額 × 20% ÷ (90% − 所得税の税率 × 1.021) + 2,000円」です。"
        "住民税所得割額は「課税所得 × 10% − 調整控除」、課税所得は「給与所得 − 所得控除」で求めています。",
    ),
    (
        "iDeCoや住宅ローン控除があると上限額は変わりますか?",
        "iDeCoの掛金は所得控除なので、掛けた分だけ課税所得と住民税所得割額が減り、控除上限額の目安も下がります。"
        "このページでは「その他の所得控除」に入力すると反映されます。住宅ローン控除は税額控除で住民税所得割額から直接差し引かれるため、"
        "控除上限額が下がる、または寄附しても控除しきれないことがあります。医療費控除など他の所得控除も同じく上限額を下げる方向に働きます。",
    ),
    (
        "2027年（令和9年）分から計算は変わりますか?",
        "総務省によると、令和9年分以降の寄附では、住民税の特例分の上限が「住民税所得割額の2割」と「193万円」のいずれか低い額になります。"
        "あわせて所得税の控除率には復興特別所得税に加えて防衛特別所得税が加算されます。"
        "給与収入が1億円程度以下の会社員は大きく変わらないとされますが、高額の寄附を予定している人は寄附日でどちらの年分になるか確認してください。",
    ),
    (
        "ワンストップ特例と確定申告で上限額は変わりますか?",
        "控除の合計額はどちらも同じです。ワンストップ特例を使うと所得税からの控除分も翌年度の住民税から控除されるため、控除上限額の目安は変わりません。"
        "ただし、医療費控除などで確定申告をする場合はワンストップ特例が無効になります。寄附先が6団体以上の場合や、申請書を翌年1月10日までに出し忘れた場合も確定申告で寄附金控除の申告が必要です。",
    ),
    (
        "上限額を超えて寄附するとどうなりますか?",
        "上限額を超えた部分は所得税・住民税の控除の対象にならず、自己負担が2,000円を超えます。"
        "控除上限額はあくまで目安なので、余裕を見て上限の8〜9割程度に抑えるか、寄附する年に源泉徴収票や住民税決定通知書の所得割額で確認してください。",
    ),
]


IRYO_FAQ = [
    (
        "医療費控除の還付額はどう計算しますか？",
        "医療費控除は「所得控除」なので、控除額そのものが戻ってくるわけではありません。控除額は (1年間に支払った医療費 − 保険金などで"
        "補てんされる金額) − 10万円（総所得金額等が200万円未満の人は総所得金額等の5%）で、上限は200万円です。この控除額を課税所得から"
        "差し引き、所得税の税率（5〜45%）を掛けた分だけ所得税が軽くなり、住民税は所得割の10%分が軽くなります。このシミュレーターは、"
        "この計算を令和8年分の速算表と復興特別所得税2.1%でその場で計算します。",
    ),
    (
        "医療費控除とセルフメディケーション税制は両方使えますか？",
        "いいえ。二つは選択適用で、同じ年分の確定申告ではどちらか一方しか受けられません。このシミュレーターは両方の控除額と還付・軽減額の"
        "目安を並べて計算し、有利な方を表示します。セルフメディケーション税制は、その年に健康診断・予防接種などの「一定の取組」を"
        "行った人だけが対象です。",
    ),
    (
        "セルフメディケーション税制の控除額はいくらになりますか？",
        "1年間に購入した対象医薬品（スイッチOTC医薬品など）の購入費から12,000円を引いた額で、上限は88,000円です。たとえば対象医薬品を"
        "30,000円分買った場合は18,000円、90,000円分買った場合は上限の88,000円が控除額になります。対象品かどうかはパッケージの"
        "共通識別マークや厚生労働省の対象品目一覧で確認できます。",
    ),
    (
        "総所得金額等が200万円未満のときの「5%」の違いは？",
        "通常は医療費から10万円を差し引きますが、総所得金額等が200万円未満の人は10万円の代わりに総所得金額等の5%を差し引きます。"
        "たとえば総所得金額等が150万円なら差し引く金額は75,000円になり、その分控除額が大きくなります。この計算では「総所得金額等が"
        "200万円未満」を選ぶと総所得金額等の入力欄が表示され、5%で計算します。",
    ),
    (
        "保険金や高額療養費の給付はどう扱いますか？",
        "入院給付金や高額療養費、出産育児一時金など、医療費を補てんする目的で受け取ったお金は、支払った医療費から差し引きます。"
        "給付の目的となった医療費の金額が限度なので、引ききれない部分があっても他の医療費からは差し引く必要はありません。",
    ),
    (
        "住民税の軽減はいつ反映されますか？",
        "医療費控除の申告をすると、所得税は令和8年分の確定申告で還付され、住民税は翌年度（令和9年度）の所得割で軽くなります。"
        "このシミュレーターの住民税の金額は控除額×10%で計算した目安で、実際の所得割額が上限になります。",
    ),
    (
        "令和8年分の確定申告はいつからいつまでですか？",
        "2027年2月16日（火）から3月15日（月）までです。医療費控除を受けるには、医療費控除の明細書（セルフメディケーション税制を"
        "選ぶ場合はセルフメディケーション税制の明細書）を作成して確定申告書に添付します。領収書は申告期限から5年間保管しておきましょう。",
    ),
]


def _faq_jsonld(faqs: list[tuple[str, str]]) -> dict:
    return {
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": q,
                "acceptedAnswer": {"@type": "Answer", "text": a},
            }
            for q, a in faqs
        ],
    }


def _breadcrumb_ld(base: str, items: list[tuple[str, str]]) -> dict:
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": name, "item": base + path}
            for i, (name, path) in enumerate(items)
        ],
    }


def _faq_html(faqs: list[tuple[str, str]]) -> str:
    out = []
    for q, a in faqs:
        out.append(f"<h3>{q}</h3>\n<p>{a}</p>")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# ハブ: /calculators/
# ---------------------------------------------------------------------------

def _hub_main(in_article_ad_html: str) -> str:
    tiles = (
        '<div class="hub-grid">'
        '<a class="calc-tile" href="/calculators/furusato/">'
        '<span class="calc-tile-icon" aria-hidden="true">税</span>'
        '<span class="calc-tile-kicker">CALCULATOR 01 · 令和8年分（2026年）</span>'
        '<strong class="calc-tile-title">ふるさと納税 控除上限額かんたんシミュレーター</strong>'
        '<span class="calc-tile-desc">年収（給与収入）と家族構成を選ぶだけで、自己負担2,000円で済む寄附額の上限（目安）を、'
        '総務省が示す計算式でその場で計算します。所得税・住民税の内訳と、年収別の年間目安表も表示します。</span>'
        '<span class="calc-tile-more">計算してみる <span aria-hidden="true">→</span></span>'
        '</a>'
        '<a class="calc-tile" href="/calculators/iryo-koujo/">'
        '<span class="calc-tile-icon" aria-hidden="true">医</span>'
        '<span class="calc-tile-kicker">CALCULATOR 02 · 令和8年分（2026年分）</span>'
        '<strong class="calc-tile-title">医療費控除・セルフメディケーション税制 還付額シミュレーター</strong>'
        '<span class="calc-tile-desc">医療費・補てん額・課税所得を入れると、医療費控除額と所得税・住民税の軽減（還付）額の目安を計算します。'
        'セルフメディケーション税制と比べて有利な制度も表示します。</span>'
        '<span class="calc-tile-more">計算してみる <span aria-hidden="true">→</span></span>'
        '</a>'
        '</div>'
    )
    main = (
        '<section class="page-head wrap">\n'
        '  <nav class="breadcrumb" aria-label="パンくず"><a href="/">ホーム</a><span aria-hidden="true">›</span><span>計算機</span></nav>\n'
        '  <p class="eyebrow">FREE CALCULATORS</p>\n'
        '  <h1>無料計算機</h1>\n'
        '  <p class="lede">暮らしのお金の計算を、公的機関の公表資料をもとにすぐ確かめられる道具です。'
        '入力した値はサーバーに送信せず、ブラウザの中だけで計算します。</p>\n'
        '</section>\n'
        '<section class="section wrap" aria-label="計算機一覧">\n'
        f'  {tiles}\n'
        '</section>\n'
        f'{in_article_ad_html}\n'
        '<section class="section wrap">\n'
        '  <div class="calc-guide prose">\n'
        '    <h2>計算機の前提を先に確認</h2>\n'
        '    <p>ふるさと納税の控除上限額シミュレーターは、令和8年分（2026年）の所得税・個人住民税の控除額と、'
        '総務省「ふるさと納税のしくみ｜税金の控除について」の計算式を使っています。'
        '給与収入のみ、社会保険料控除は給与収入の15%と仮定し、住宅ローン控除などの税額控除は含みません。'
        '結果はあくまで目安です。正確な金額は源泉徴収票・自治体・税理士にご確認ください。</p>\n'
        '    <p>医療費控除のシミュレーターは、国税庁 No.1120・No.1129 の計算式（医療費控除は10万円または総所得の5%を差し引き上限200万円、'
        'セルフメディケーション税制は12,000円を差し引き上限88,000円）と、令和8年分の所得税の速算表・復興特別所得税2.1%を使います。'
        '住民税の軽減は控除額×10%で計算した翌年度分の目安です。</p>\n'
        '    <h2>あわせて読みたい記事</h2>\n'
        '    <ul>'
        '<li><a href="/posts/kakutei-shinkoku-r08-medical-deduction/">確定申告は2027年2月16日から — 医療費控除で戻る人の条件と必要書類</a></li>'
        '<li><a href="/posts/iryo-hiki-self-medication-haiyou-guide/">医療費控除とセルフメディケーション税制は併用できる？損しない選び方と計算例</a></li>'
        '<li><a href="/posts/self-medication-tax-deduction-guide/">セルフメディケーション税制の対象医薬品と申請の落とし穴</a></li>'
        '<li><a href="/posts/furusato-nozei-onestop-guide/">ふるさと納税、ワンストップ特例はいつまで？5団体の壁と確定申告で消える落とし穴</a></li>'
        '<li><a href="/posts/new-nisa-2027-changes/">新NISAは2027年から何が変わる？0〜17歳の枠と年360万円の使い方</a></li>'
        '</ul>\n'
        '  </div>\n'
        '</section>'
    )
    return main


# ---------------------------------------------------------------------------
# ふるさと納税 控除上限額 かんたんシミュレーター: /calculators/furusato/
# ---------------------------------------------------------------------------

def _furusato_main(site: dict, in_article_ad_html: str) -> str:
    # サーバーが先に描く初期値：年収500万円・独身（配偶者なし）・その他控除0円
    r = calc(5000000, "single", 0)
    s = _summary_text(r)
    rows_html = _breakdown_rows_html(r)
    annual_html = _annual_rows_html(_annual_rows(5000000, "single", 0))

    chips = "".join(
        f'<button type="button" class="chip" data-value="{v}">{v}万円</button>'
        for v in (300, 400, 500, 600, 700, 800, 1000)
    )

    guide_table_1 = (
        '<div class="table-wrap"><table>'
        '<thead><tr><th>控除の種類</th><th>計算式</th><th>上限</th></tr></thead>'
        '<tbody>'
        '<tr><td>所得税（寄附金控除）</td><td>（寄附額 − 2,000円）× 所得税の税率 × 1.021</td><td>寄附額が総所得金額等の40%</td></tr>'
        '<tr><td>住民税（基本分）</td><td>（寄附額 − 2,000円）× 10%</td><td>寄附額が総所得金額等の30%</td></tr>'
        '<tr><td>住民税（特例分）</td><td>（寄附額 − 2,000円）×（90% − 所得税の税率 × 1.021）</td>'
        '<td>住民税所得割額の20%（令和8年分までの寄附）</td></tr>'
        '</tbody></table></div>'
    )
    guide_table_2 = (
        '<div class="table-wrap"><table>'
        '<thead><tr><th>所得税の税率</th><th>課税所得のめやす</th><th>控除上限額の計算式</th></tr></thead>'
        '<tbody>'
        '<tr><td>5%</td><td>195万円以下</td><td>住民税所得割額 × 23.558% ＋ 2,000円</td></tr>'
        '<tr><td>10%</td><td>195万円超〜330万円以下</td><td>住民税所得割額 × 25.065% ＋ 2,000円</td></tr>'
        '<tr><td>20%</td><td>330万円超〜695万円以下</td><td>住民税所得割額 × 28.743% ＋ 2,000円</td></tr>'
        '<tr><td>23%</td><td>695万円超〜900万円以下</td><td>住民税所得割額 × 30.067% ＋ 2,000円</td></tr>'
        '<tr><td>33%</td><td>900万円超〜1,800万円以下</td><td>住民税所得割額 × 35.519% ＋ 2,000円</td></tr>'
        '<tr><td>40%</td><td>1,800万円超〜4,000万円以下</td><td>住民税所得割額 × 40.683% ＋ 2,000円</td></tr>'
        '<tr><td>45%</td><td>4,000万円超</td><td>住民税所得割額 × 45.397% ＋ 2,000円</td></tr>'
        '</tbody></table></div>'
    )
    guide_table_3 = (
        '<div class="table-wrap"><table>'
        '<thead><tr><th>年収（給与収入）</th><th class="num">総務省の早見表（独身又は共働き）</th>'
        '<th class="num">このシミュレーター（独身）</th></tr></thead>'
        '<tbody>'
        '<tr><td>300万円</td><td class="num">28,000円</td><td class="num">28,000円</td></tr>'
        '<tr><td>500万円</td><td class="num">61,000円</td><td class="num">61,000円</td></tr>'
        '<tr><td>700万円</td><td class="num">108,000円</td><td class="num">108,000円</td></tr>'
        '</tbody></table></div>'
    )

    main = f'''<section class="page-head wrap">
  <nav class="breadcrumb" aria-label="パンくず"><a href="/">ホーム</a><span aria-hidden="true">›</span><a href="/calculators/">計算機</a><span aria-hidden="true">›</span><span>ふるさと納税 控除上限額シミュレーター</span></nav>
  <p class="eyebrow">CALCULATOR · 令和8年分（2026年）</p>
  <h1>ふるさと納税 控除上限額かんたんシミュレーター</h1>
  <p class="lede">年収（給与収入）と家族構成を選ぶだけ。自己負担2,000円で済む寄附額の上限（目安）を、総務省が示す計算式でその場で計算します。</p>
  <p class="count">基準: 令和8年分（2026年） · 総務省「税金の控除について」の計算式 · 給与収入のみ／社会保険料控除は給与収入の15%と仮定</p>
</section>

<section class="section wrap calc-layout" aria-label="控除上限額の計算">
  <div class="calc-card">
    <h2>条件を入力</h2>
    <p class="calc-card-sub">値を変えると、結果と下の年間目安表がすぐに更新されます。</p>
    <form class="calc-form" id="fs-form" novalidate>
      <div class="field">
        <label class="calc-label" for="fs-income">年収（給与収入・額面）<span class="req">必須</span></label>
        <div class="input-wrap">
          <input id="fs-income" name="income" type="text" inputmode="numeric" autocomplete="off" value="500" aria-describedby="fs-income-help">
          <span class="unit">万円</span>
        </div>
        <div class="chips" id="fs-income-chips" aria-label="年収の早見選択">{chips}</div>
        <p class="field-help" id="fs-income-help">源泉徴収票の「支払金額」を入れてください。給与以外の所得は含めません。</p>
      </div>

      <div class="field">
        <label class="calc-label" for="fs-family">家族構成</label>
        <div class="input-wrap">
          <select id="fs-family" name="family" aria-describedby="fs-family-help">
            <optgroup label="配偶者控除なし（単身・共働き）">
              <option value="single" selected>独身（配偶者なし）</option>
              <option value="dual">夫婦（共働き・配偶者控除なし）</option>
              <option value="dual_hs">共働き＋子1人（高校生 16〜18歳）</option>
              <option value="dual_univ">共働き＋子1人（大学生 19〜22歳）</option>
              <option value="dual_hs_univ">共働き＋子2人（大学生＋高校生）</option>
            </optgroup>
            <optgroup label="配偶者控除あり（配偶者に収入なし）">
              <option value="spouse">夫婦（配偶者に収入なし）</option>
              <option value="spouse_hs">夫婦＋子1人（高校生 16〜18歳）</option>
              <option value="spouse_univ">夫婦＋子1人（大学生 19〜22歳）</option>
              <option value="spouse_hs_univ">夫婦＋子2人（大学生＋高校生）</option>
            </optgroup>
          </select>
        </div>
        <p class="field-help" id="fs-family-help">控除額が変わるのは高校生（16〜18歳）と大学生（19〜22歳）の扶養親族です。中学生以下の子どもは数に入れません。</p>
      </div>

      <div class="field">
        <label class="calc-label" for="fs-other">その他の所得控除（年額・任意）<span class="opt">iDeCo・医療費控除など</span></label>
        <div class="input-wrap">
          <input id="fs-other" name="other" type="text" inputmode="numeric" autocomplete="off" value="0" aria-describedby="fs-other-help">
          <span class="unit">万円</span>
        </div>
        <p class="field-help" id="fs-other-help">iDeCoの掛金や小規模企業共済、医療費控除など、課税所得を減らす控除の年額合計です。入れると控除上限額（目安）は下がります。</p>
      </div>

      <div class="calc-actions">
        <button class="btn" type="submit">計算する</button>
        <button class="btn btn-line" type="button" id="fs-reset">初期化</button>
      </div>
      <p class="calc-error" id="fs-error" role="alert" hidden>年収は1万円以上2,500万円以下で入力してください。</p>
    </form>
  </div>

  <div class="calc-card result-card" aria-live="polite" aria-atomic="false">
    <p class="calc-kicker">控除上限額（目安）— 自己負担2,000円で済む寄附額</p>
    <p class="calc-big" id="fs-limit">{s["limit"]}</p>
    <p class="calc-sub" id="fs-sub">{s["sub"]}</p>
    <div class="calc-facts">
      <div><span>住民税所得割額（目安）</span><strong id="fs-fact-shotide">{s["levy"]}</strong></div>
      <div><span>所得税の限界税率</span><strong id="fs-fact-rate">{s["rate"]}</strong></div>
      <div><span>控除対象の寄附額</span><strong id="fs-fact-net">{s["net"]}</strong></div>
    </div>
    <div class="table-wrap calc-table-wrap">
      <table class="calc-table">
        <caption class="sr-only">控除上限額の計算内訳</caption>
        <thead>
          <tr><th scope="col">項目</th><th scope="col" class="num">金額</th><th scope="col">計算の内容</th></tr>
        </thead>
        <tbody id="fs-breakdown">{rows_html}</tbody>
      </table>
    </div>
    <p class="calc-note" id="fs-note">{s["note"]}</p>
    <p class="calc-disclaimer">※ あくまで目安（シミュレーション）です。正確な金額は源泉徴収票・自治体・税理士にご確認ください。</p>
    <noscript><p class="calc-disclaimer">JavaScriptが無効な場合、上の金額は年収500万円・独身（配偶者なし）の例です。</p></noscript>
  </div>
</section>

{in_article_ad_html}

<section class="section wrap" aria-labelledby="fs-table-title">
  <div class="section-head">
    <h2 id="fs-table-title">年収別・控除上限額の年間目安表</h2>
    <div class="section-links"><span class="calc-count" id="fs-table-cap">家族構成：独身（配偶者なし）</span></div>
  </div>
  <div class="table-wrap">
    <table class="calc-table fs-annual-table" id="fs-annual-table">
      <caption class="sr-only">年収別の控除上限額（目安）</caption>
      <thead><tr><th scope="col">年収（給与収入）</th><th scope="col" class="num">控除上限額（目安）</th><th scope="col">あなたの年収との差</th></tr></thead>
      <tbody id="fs-annual-body">{annual_html}</tbody>
    </table>
  </div>
  <p class="calc-hint">選んでいる家族構成と年収で、年収ごとの控除上限額（目安）を自動計算しています。色付きの行があなたの年収です（パソコンでは右の列に、入力した年収の控除上限額との差も表示します）。</p>
</section>

<section class="section wrap">
  <div class="calc-guide">
    <h2>ふるさと納税の控除上限額とは</h2>
    <p>ふるさと納税で寄附をすると、2,000円を超える部分が所得税と個人住民税から控除されます。すべての寄附が控除されるわけではなく、控除できる金額には上限があります。控除できる金額の上限いっぱいまでに収まる寄附額のことを「控除上限額」と呼び、この範囲なら実質的な自己負担は2,000円で済みます。</p>
    <p>控除上限額は、年収（給与収入）と家族構成、そして住民税の所得割額によって変わります。令和8年分（2026年）までの寄附では、住民税の特例分の上限が「住民税所得割額の2割」と定められているため、所得割額が大きい人ほど控除上限額も大きくなります。</p>
    <p>控除上限額を超えて寄附すると、超えた部分は控除されず、自己負担が2,000円より大きくなります。まずはこのシミュレーターで目安を確かめ、余裕を見て寄附の計画を立ててください。</p>

    <h2>控除は3つに分かれています</h2>
    <p>ふるさと納税の控除は、所得税・住民税（基本分）・住民税（特例分）の3つでできています。総務省「ふるさと納税のしくみ｜税金の控除について」では、次のように示されています。</p>
    {guide_table_1}
    <p>令和8年中の寄附は、所得税の税率に復興特別所得税（2.1%）を加えた率で計算します。令和9年分以降の寄附は防衛特別所得税も加算され、特例分の上限は「住民税所得割額の2割」と「193万円」のいずれか低い額になります。</p>
    <p>ワンストップ特例を使った場合も、控除の合計額は変わりません。所得税からの控除分が翌年度の住民税から控除されるだけなので、控除上限額の目安は同じです。手続きの期限や5団体の壁は<a href="/posts/furusato-nozei-onestop-guide/">ふるさと納税、ワンストップ特例はいつまで？</a>にまとめています。</p>

    <h2>控除上限額の計算式</h2>
    <p>住民税の特例分が「住民税所得割額の2割」に達するときの寄附額が、自己負担2,000円で済む上限額になります。これを式にすると次のとおりです。</p>
    <blockquote><p>控除上限額 ＝ 住民税所得割額 × 20% ÷（90% − 所得税の税率 × 1.021）＋ 2,000円</p></blockquote>
    <p>所得税の税率ごとに計算すると、次の係数になります。住民税所得割額に係数を掛けて2,000円を足した金額が、控除上限額の目安です。</p>
    {guide_table_2}
    <p>この式のとおり、控除上限額を決めているのは住民税所得割額です。住民税所得割額は「課税所得 × 10% − 調整控除」で求め、課税所得は「給与所得 − 所得控除」です。所得控除が増えると住民税所得割額が減り、控除上限額も下がります。</p>

    <h2>このシミュレーターの前提（令和8年分・2026年）</h2>
    <p>このシミュレーターは、総務省の早見表と同じく「給与収入のみ・社会保険料控除は給与収入の15%・他の控除なし」を基本に、令和8年分の税制で計算します。主な前提は次のとおりです。</p>
    <ul>
      <li><strong>給与収入のみ</strong>：給与所得以外の所得（事業所得・不動産所得・年金など）は含みません。</li>
      <li><strong>社会保険料控除は給与収入の15%と仮定</strong>：実際の社会保険料は勤務先や給与によって変わります。</li>
      <li><strong>給与所得控除（令和8・9年分）</strong>：収入220万円以下は74万円／220万円超360万円以下は収入×30%＋8万円／360万円超660万円以下は収入×20%＋44万円／660万円超850万円以下は収入×10%＋110万円／850万円超は195万円。</li>
      <li><strong>基礎控除</strong>：所得税は合計所得132万円以下104万円、336万円以下62万円、489万円以下62万円、655万円以下67万円、2,350万円以下62万円（2,500万円までは段階的に減少）。住民税は合計所得2,400万円以下43万円。</li>
      <li><strong>配偶者控除</strong>：所得税38万円・住民税33万円（本人の合計所得900万円超は段階的に減少、1,000万円超は適用なし）。</li>
      <li><strong>扶養控除</strong>：高校生（16〜18歳）は所得税38万円・住民税33万円、大学生（19〜22歳・特定扶養親族）は所得税63万円・住民税45万円。中学生以下は控除額に影響しません。</li>
      <li><strong>調整控除</strong>：所得税と住民税の人的控除の差（基礎控除5万円、配偶者控除5万円、扶養控除5万円、特定扶養親族18万円）をもとに住民税所得割額から差し引きます（最低2,500円）。</li>
      <li><strong>その他の所得控除</strong>：iDeCoの掛金・小規模企業共済・医療費控除などを「その他の所得控除」に入力すると、課税所得を減らして反映します。</li>
      <li><strong>端数処理</strong>：課税所得と控除上限額は1,000円未満を切り捨てています。</li>
    </ul>
    <p>※ 住宅ローン控除は税額控除なので、住民税所得割額から直接差し引かれます。住宅ローン控除を受けている年は、このシミュレーターの目安より控除上限額が下がる（または寄附しても控除しきれない）ことがあります。</p>

    <h2>総務省の早見表と比べる</h2>
    <p>総務省が公表する「全額控除されるふるさと納税額（年間上限）の目安」では、給与収入と家族構成ごとの控除上限額が示されています。同じ前提（給与収入のみ・社会保険料控除は給与収入の15%と仮定）で計算したこのシミュレーターの値と、独身又は共働きの例で比べると次のようになります。</p>
    {guide_table_3}
    <p>総務省の早見表は公表時期によって前提が異なる場合があり、年収1,000万円以上など高所得帯ではこのシミュレーターの値と数千円〜数万円の差が出ることがあります。どちらもあくまで目安なので、最終的な金額は源泉徴収票・住民税の決定通知書・自治体・税理士にご確認ください。</p>

    <h2>上限額を超えないための注意点</h2>
    <ul>
      <li><strong>上限を超えた分は自己負担</strong>：控除上限額を超えると、超えた部分は所得税・住民税から控除されません。</li>
      <li><strong>1年間の合計で判定</strong>：上限額は1回の寄附ではなく、1年間の寄附の合計で判定します。自己負担2,000円も寄附ごとではなく年1回です。</li>
      <li><strong>ワンストップ特例は5団体以内・翌年1月10日まで</strong>：確定申告が不要な給与所得者などが対象です。6団体以上に寄附した場合や、医療費控除などで確定申告をする場合は、寄附金控除を確定申告で申告します。確定申告の時期と必要書類は<a href="/posts/kakutei-shinkoku-r08-medical-deduction/">確定申告は2027年2月16日から — 医療費控除で戻る人の条件と必要書類</a>で確認できます。</li>
      <li><strong>ポイント付与はなし</strong>：2025年10月1日以降の寄附から、ポータルサイトなどによるポイントの付与は禁止されています。</li>
      <li><strong>2027年（令和9年）分以降の変更</strong>：住民税の特例分の上限が「住民税所得割額の2割」と「193万円」のいずれか低い額になります。あわせて所得税の控除率には防衛特別所得税が加算されます。高額の寄附を予定している人は、寄附日がどちらの年分になるか確認してください。</li>
    </ul>
    <p>節税とあわせて、2027年から変わる少額投資非課税制度（新NISA）も確認しておくと、家計の計画を立てやすくなります。<a href="/posts/new-nisa-2027-changes/">新NISAは2027年から何が変わる？0〜17歳の枠と年360万円の使い方</a></p>

    <h2>よくある質問</h2>
    {_faq_html(FURUSATO_FAQ)}

    <div class="sources">
      <h2>公式の出典</h2>
      <ul>
        <li><a href="https://www.soumu.go.jp/main_sosiki/jichi_zeisei/czaisei/czaisei_seido/furusato/mechanism/deduction.html" target="_blank" rel="noopener noreferrer">総務省 — ふるさと納税のしくみ｜税金の控除について</a></li>
        <li><a href="https://www.soumu.go.jp/main_sosiki/jichi_zeisei/czaisei/czaisei_seido/furusato/" target="_blank" rel="noopener noreferrer">総務省 — ふるさと納税ポータルサイト</a></li>
        <li><a href="https://www.soumu.go.jp/main_content/000816463.pdf" target="_blank" rel="noopener noreferrer">総務省 — ふるさと納税制度とは（全額控除されるふるさと納税額の年間上限の目安）</a></li>
        <li><a href="https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1155.htm" target="_blank" rel="noopener noreferrer">国税庁 — No.1155 ふるさと納税(寄附金控除)</a></li>
        <li><a href="https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1410.htm" target="_blank" rel="noopener noreferrer">国税庁 — No.1410 給与所得控除（令和8年分・令和9年分）</a></li>
        <li><a href="https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1199.htm" target="_blank" rel="noopener noreferrer">国税庁 — No.1199 基礎控除（令和8年分・令和9年分）</a></li>
        <li><a href="https://www.mof.go.jp/tax_policy/publication/brochure/zeisei2026_pdf/zeisei26_01.pdf" target="_blank" rel="noopener noreferrer">財務省 — 令和8年度税制改正 個人所得課税</a></li>
      </ul>
    </div>
    <p class="calc-count">基準日 2026-12-27 · 令和8年分（2026年）の税制に対応 · このページは一般的な情報案内であり、税務・法務の専門的助言ではありません。</p>
  </div>
</section>

<script src="/assets/calculators/furusato.js" defer></script>'''
    return main


# ---------------------------------------------------------------------------
# 組み立て: build.py から呼び出す
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# 医療費控除・セルフメディケーション税制 還付額シミュレーター: /calculators/iryo-koujo/
# ---------------------------------------------------------------------------

def _iryo_koujo_main(site: dict, in_article_ad_html: str) -> str:
    return f'''<section class="page-head wrap">
  <nav class="breadcrumb" aria-label="パンくず"><a href="/">ホーム</a><span aria-hidden="true">›</span><a href="/calculators/">計算機</a><span aria-hidden="true">›</span><span>医療費控除 還付額シミュレーター</span></nav>
  <p class="eyebrow">CALCULATOR · 令和8年分（2026年分）</p>
  <h1>医療費控除・セルフメディケーション税制 還付額シミュレーター</h1>
  <p class="lede">1年間に支払った医療費・補てんされた金額・課税される所得金額を入れると、<strong>医療費控除額</strong>と<strong>所得税・住民税の軽減（還付）額の目安</strong>を計算します。セルフメディケーション税制の控除額も同時に計算して、有利な制度を表示します。</p>
  <p class="count">根拠: 国税庁 No.1120（医療費控除）・No.1129（セルフメディケーション税制）・No.2260（所得税の税率） · 令和8年分 · 基準日 2027-01-01</p>
</section>

<section class="section wrap calc-layout" aria-label="医療費控除の還付額計算">
  <div class="calc-card">
    <h2>条件を入力</h2>
    <p class="calc-card-sub">値を変えると、右の結果と下の内訳がすぐに更新されます。</p>
    <form class="calc-form" id="ik-form" novalidate>
      <div class="field">
        <label class="calc-label" for="ik-taxable">課税される所得金額（円）<span class="req">必須</span></label>
        <div class="input-wrap">
          <input id="ik-taxable" name="taxable" type="text" inputmode="numeric" autocomplete="off" value="3000000" aria-describedby="ik-taxable-help">
          <span class="unit">円</span>
        </div>
        <p class="field-help" id="ik-taxable-help">源泉徴収票の「課税される所得金額」（所得金額 − 所得控除）です。税率と所得税の軽減額の計算に使います。</p>
      </div>

      <div class="field">
        <label class="calc-label" for="ik-low">総所得金額等が200万円未満ですか？</label>
        <div class="input-wrap">
          <select id="ik-low" name="low" aria-describedby="ik-low-help">
            <option value="no" selected>いいえ（200万円以上 — 10万円を差し引く）</option>
            <option value="yes">はい（200万円未満 — 総所得金額等の5%を差し引く）</option>
          </select>
        </div>
        <p class="field-help" id="ik-low-help">総所得金額等が200万円未満の人は、10万円の代わりに総所得金額等の5%を差し引きます。</p>
      </div>

      <div class="field" id="ik-total-field" hidden>
        <label class="calc-label" for="ik-total">総所得金額等（円）</label>
        <div class="input-wrap">
          <input id="ik-total" name="total" type="text" inputmode="numeric" autocomplete="off" value="1500000">
          <span class="unit">円</span>
        </div>
        <p class="field-help">「はい」を選んだときだけ使います。この金額の5%（最大10万円）を医療費から差し引きます。</p>
      </div>

      <div class="field">
        <label class="calc-label" for="ik-medical">1年間に支払った医療費の合計（円）</label>
        <div class="input-wrap">
          <input id="ik-medical" name="medical" type="text" inputmode="numeric" autocomplete="off" value="300000" aria-describedby="ik-medical-help">
          <span class="unit">円</span>
        </div>
        <p class="field-help" id="ik-medical-help">1月1日〜12月31日に支払った、本人と生計を一にする家族分の医療費です。未払いは支払った年の対象になります。</p>
      </div>

      <div class="field">
        <label class="calc-label" for="ik-reimburse">保険金などで補てんされる金額（円）</label>
        <div class="input-wrap">
          <input id="ik-reimburse" name="reimburse" type="text" inputmode="numeric" autocomplete="off" value="0" aria-describedby="ik-reimburse-help">
          <span class="unit">円</span>
        </div>
        <p class="field-help" id="ik-reimburse-help">入院給付金・高額療養費・出産育児一時金など。ない場合は0円のままにしてください。</p>
      </div>

      <div class="field">
        <label class="calc-label" for="ik-otc">特定一般用医薬品等の購入費（円）<span class="opt">セルフメディケーション対象分</span></label>
        <div class="input-wrap">
          <input id="ik-otc" name="otc" type="text" inputmode="numeric" autocomplete="off" value="0" aria-describedby="ik-otc-help">
          <span class="unit">円</span>
        </div>
        <p class="field-help" id="ik-otc-help">ドラッグストアで買った対象医薬品（パッケージに対象マークがあるもの）の年間購入費。医療費控除とは選択適用です。</p>
      </div>

      <div class="field">
        <label class="calc-label" for="ik-action">一定の取組（健康診断・予防接種など）を行いましたか？</label>
        <div class="input-wrap">
          <select id="ik-action" name="action">
            <option value="no" selected>いいえ（セルフメディケーション税制は対象外）</option>
            <option value="yes">はい（会社の健康診断・人間ドック・予防接種などを受けた）</option>
          </select>
        </div>
        <p class="field-help">セルフメディケーション税制は、その年に健康診断などの一定の取組を行った人だけが受けられます。</p>
      </div>

      <div class="calc-actions">
        <button class="btn" type="submit">計算する</button>
        <button class="btn btn-line" type="button" id="ik-reset">初期化</button>
      </div>
      <p class="calc-error" id="ik-error" role="alert" hidden>金額は0円以上の数字で入力してください。</p>
    </form>
  </div>

  <div class="calc-card result-card" aria-live="polite" aria-atomic="false">
    <p class="calc-kicker">還付・軽減の合計目安（所得税＋住民税）</p>
    <p class="calc-big" id="ik-big">40,420円（目安）</p>
    <p class="calc-sub" id="ik-sub">医療費控除を選択 · 控除額 200,000円 · 所得税率 10%</p>
    <div class="calc-facts">
      <div><span>控除額</span><strong id="ik-ded">200,000円</strong><small id="ik-ded-sub">控除額（上限200万円）</small></div>
      <div><span>所得税の軽減</span><strong id="ik-income">20,420円</strong><small id="ik-income-sub">所得税＋復興特別所得税2.1%の軽減目安</small></div>
      <div><span>住民税の軽減</span><strong id="ik-resident">20,000円</strong><small id="ik-resident-sub">住民税所得割10%の軽減目安（翌年度）</small></div>
    </div>
    <p class="calc-note" id="ik-compare">医療費控除：控除額 200,000円 ／ 還付・軽減の合計目安 40,420円　｜　セルフメディケーション税制：「一定の取組」をしていないため対象外</p>
    <p class="calc-note" id="ik-note">医療費控除の方が有利です。医療費控除は控除額そのものが戻るのではなく、控除額に税率を掛けた分だけ所得税・住民税が軽くなります。</p>
    <div class="table-wrap calc-table-wrap">
      <table class="calc-table">
        <caption class="sr-only">医療費控除額と還付額の計算内訳</caption>
        <thead><tr><th scope="col">項目</th><th scope="col" class="num">金額</th><th scope="col">計算の内容</th></tr></thead>
        <tbody id="ik-rows">
          <tr><th scope="row">支払った医療費</th><td class="num">300,000円</td><td class="basis">1年間（1/1〜12/31）に支払った対象医療費</td></tr>
          <tr><th scope="row">保険金などで補てんされる金額</th><td class="num">0円</td><td class="basis">高額療養費・入院給付金など</td></tr>
          <tr><th scope="row">差引金額</th><td class="num">300,000円</td><td class="basis">医療費 − 補てん</td></tr>
          <tr><th scope="row">差し引く金額</th><td class="num">100,000円</td><td class="basis">10万円（総所得200万円以上）</td></tr>
          <tr><th scope="row">医療費控除額</th><td class="num">200,000円</td><td class="basis">差引金額 − 差し引く金額（上限200万円）</td></tr>
          <tr><th scope="row">所得税の軽減（復興特別所得税込み）</th><td class="num">20,420円</td><td class="basis">控除前 206,752円 → 控除後 186,332円</td></tr>
          <tr><th scope="row">住民税の軽減（翌年度・目安）</th><td class="num">20,000円</td><td class="basis">控除額 × 10%</td></tr>
          <tr><th scope="row">還付・軽減の合計（目安）</th><td class="num">40,420円</td><td class="basis">所得税＋住民税</td></tr>
        </tbody>
      </table>
    </div>
    <p class="calc-disclaimer">※ あくまで目安（シミュレーション）です。実際の還付額は源泉徴収票の内容・他の所得控除・住民税の所得割額によって変わります。正確な金額は税務署・自治体・税理士にご確認ください。</p>
    <noscript><p class="calc-disclaimer">JavaScriptが無効の場合、上の金額は課税所得300万円・医療費30万円・補てん0円・シングル例です。</p></noscript>
  </div>
</section>

{in_article_ad_html}

<section class="section wrap">
  <div class="calc-guide">
    <h2>医療費控除の計算式（国税庁 No.1120）</h2>
    <p>医療費控除の額は、<strong>(1年間に支払った医療費 − 保険金などで補てんされる金額) − 10万円</strong>で計算します。総所得金額等が200万円未満の人は、10万円の代わりに「総所得金額等の5%」を差し引きます。控除額の上限は200万円です。</p>
    <p>医療費控除は所得から差し引く「所得控除」なので、控除額そのものが戻ってくるわけではありません。課税される所得金額から控除額を差し引き、その分に所得税の税率（5〜45%）を掛けた金額だけ所得税が安くなり、住民税は所得割の10%分が軽くなります（翌年度）。たとえば課税所得300万円・医療費30万円・補てん0円なら、控除額20万円、所得税の軽減 約20,420円、住民税の軽減 20,000円で、合計 約40,420円が目安です。</p>

    <h2>セルフメディケーション税制との選択</h2>
    <p>セルフメディケーション税制は、特定一般用医薬品等（スイッチOTC医薬品など）の年間購入費から<strong>12,000円</strong>を引いた額（上限<strong>88,000円</strong>）を控除する特例です。その年に健康診断・人間ドック・予防接種などの「一定の取組」を行った人だけが対象で、通常の医療費控除とは<strong>選択適用</strong>（どちらか一方）です。上のシミュレーターは両方の控除額と還付・軽減額の目安を並べて計算し、有利な制度と金額差を表示します。</p>

    <h2>還付額の計算に使っている税率（令和8年分・所得税の速算表）</h2>
    <div class="table-wrap">
      <table>
        <thead><tr><th>課税される所得金額</th><th>税率</th><th>控除額</th></tr></thead>
        <tbody>
          <tr><td>1,000円〜1,949,000円</td><td>5%</td><td>0円</td></tr>
          <tr><td>1,950,000円〜3,299,000円</td><td>10%</td><td>97,500円</td></tr>
          <tr><td>3,300,000円〜6,949,000円</td><td>20%</td><td>427,500円</td></tr>
          <tr><td>6,950,000円〜8,999,000円</td><td>23%</td><td>636,000円</td></tr>
          <tr><td>9,000,000円〜17,999,000円</td><td>33%</td><td>1,536,000円</td></tr>
          <tr><td>18,000,000円〜39,999,000円</td><td>40%</td><td>2,796,000円</td></tr>
          <tr><td>40,000,000円以上</td><td>45%</td><td>4,796,000円</td></tr>
        </tbody>
      </table>
    </div>
    <p>所得税額に復興特別所得税2.1%を上乗せし、住民税は控除額の10%で計算しています。課税される所得金額は1,000円未満を切り捨てます。実際の還付額は、源泉徴収票の源泉徴収税額や他の所得控除によって変わります。</p>

    <h2>対象になる医療費・ならない医療費</h2>
    <ul>
      <li><strong>対象になる</strong>: 診察・治療費、治療に必要な医薬品の購入費、入院の部屋代・食事代、通院のための交通費、分娩費用、歯の治療費など。</li>
      <li><strong>対象にならない</strong>: 健康診断・人間ドックの費用、美容目的の治療、差額ベッド代、入院中の洗濯代やおやつ代、自家用車のガソリン代など。</li>
      <li><strong>差し引くもの</strong>: 入院給付金・高額療養費・出産育児一時金・損害賠償金など、医療費を補てんする目的で受け取ったお金。</li>
    </ul>

    <h2>令和8年分の確定申告スケジュール</h2>
    <p>令和8年分（2026年分）の確定申告は<strong>2027年2月16日（火）から3月15日（月）まで</strong>です。医療費控除を受けるには「医療費控除の明細書」を、セルフメディケーション税制を選ぶ場合は「セルフメディケーション税制の明細書」を作成して確定申告書に添付します。領収書は申告期限から5年間保管しておきましょう。</p>

    <h2>よくある質問</h2>
    {_faq_html(IRYO_FAQ)}

    <div class="sources">
      <h2>出典（国税庁）</h2>
      <ul>
        <li><a href="https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1120.htm" target="_blank" rel="noopener noreferrer">国税庁 No.1120 医療費を支払ったとき（医療費控除）</a></li>
        <li><a href="https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1129.htm" target="_blank" rel="noopener noreferrer">国税庁 No.1129 特定一般用医薬品等購入費を支払ったとき（セルフメディケーション税制）</a></li>
        <li><a href="https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/2260.htm" target="_blank" rel="noopener noreferrer">国税庁 No.2260 所得税の税率（令和8年4月1日現在法令等）</a></li>
        <li><a href="https://www.keisan.nta.go.jp/r7yokuaru/ocat2/ocat22/cid171.html" target="_blank" rel="noopener noreferrer">国税庁 確定申告書等作成コーナー — 医療費控除とセルフメディケーション税制の違い</a></li>
      </ul>
    </div>
    <p class="calc-count">基準日 2027-01-01 · このページは一般的な情報で、税務相談ではありません。実際の申告は税務署や税理士にご確認ください。</p>
  </div>
</section>

<script src="/assets/calculators/iryo-koujo.js?v=20270101" defer></script>'''


def calculator_pages(site: dict, base: str, head_block, page_shell, in_article_ad, esc):
    """(list[(relpath, html)], list[(loc, lastmod, changefreq, priority)]) を返す。"""
    client = site["adsense_client"]
    ad_html = in_article_ad(client)

    pages_out: list[tuple[str, str]] = []
    sitemap: list[tuple[str, str, str, str]] = []

    # ---- ハブ /calculators/ ----
    hub_url = f"{base}/calculators/"
    hub_ld = [
        {
            "@type": "CollectionPage",
            "name": f'無料計算機 — {site["name"]}',
            "url": hub_url,
            "description": "ふるさと納税の控除上限額かんたんシミュレーターと、医療費控除・セルフメディケーション税制の還付額シミュレーターをまとめた無料計算機ページ。",
            "inLanguage": "ja",
            "isPartOf": {"@type": "WebSite", "name": site["name"], "url": base + "/"},
        },
        {
            "@type": "ItemList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "ふるさと納税 控除上限額かんたんシミュレーター",
                 "url": f"{base}/calculators/furusato/"},
                {"@type": "ListItem", "position": 2, "name": "医療費控除・セルフメディケーション税制 還付額シミュレーター",
                 "url": f"{base}/calculators/iryo-koujo/"},
            ],
        },
        _breadcrumb_ld(base, [("ホーム", "/"), ("計算機", "/calculators/")]),
    ]
    hub_head = head_block(
        site,
        title=f'無料計算機 — ふるさと納税・医療費控除シミュレーター | {site["name"]}',
        description="ふるさと納税の控除上限額を年収と家族構成から計算できる無料シミュレーターと、医療費・課税所得から医療費控除・セルフメディケーション税制の還付額の目安を計算する無料シミュレーター。令和8年分の制度に対応。",
        canonical=hub_url,
        og_type="website",
        og_image="/assets/images/og-default.jpg",
        jsonld=hub_ld,
    )
    pages_out.append(("calculators/index.html",
                      page_shell(site, head_html=hub_head, active="calculators", main_html=_hub_main(ad_html))))
    sitemap.append((hub_url, CALC_LASTMOD, "weekly", "0.9"))

    # ---- ふるさと納税 控除上限額シミュレーター /calculators/furusato/ ----
    fs_url = f"{base}/calculators/furusato/"
    fs_ld = [
        {
            "@type": "WebApplication",
            "name": "ふるさと納税 控除上限額 かんたんシミュレーター（令和8年分）",
            "url": fs_url,
            "applicationCategory": "FinanceApplication",
            "operatingSystem": "Any (ウェブブラウザ)",
            "browserRequirements": "JavaScript",
            "inLanguage": "ja",
            "isAccessibleForFree": True,
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "JPY"},
            "description": "年収（給与収入）と家族構成から、ふるさと納税の控除上限額（目安）を総務省の計算式で計算します。所得税・住民税の内訳と年収別の年間目安表も表示します。",
            "publisher": {"@type": "Organization", "name": site["name"], "url": base + "/"},
        },
        _breadcrumb_ld(base, [
            ("ホーム", "/"),
            ("計算機", "/calculators/"),
            ("ふるさと納税 控除上限額シミュレーター", "/calculators/furusato/"),
        ]),
        _faq_jsonld(FURUSATO_FAQ),
    ]
    fs_head = head_block(
        site,
        title=f'ふるさと納税 控除上限額 かんたんシミュレーター（令和8年分） | {site["name"]}',
        description="年収（給与収入）と家族構成を選ぶだけで、ふるさと納税の控除上限額（目安）を総務省の計算式でその場で計算。自己負担2,000円で済む寄附額の上限、所得税・住民税の内訳、年収別の年間目安表を表示します。",
        canonical=fs_url,
        og_type="website",
        og_image="/assets/images/og-default.jpg",
        jsonld=fs_ld,
    )
    pages_out.append(("calculators/furusato/index.html",
                      page_shell(site, head_html=fs_head, active="calculators",
                                 main_html=_furusato_main(site, ad_html))))
    sitemap.append((fs_url, CALC_LASTMOD, "weekly", "0.9"))

    # ---- 医療費控除・セルフメディケーション税制 還付額シミュレーター /calculators/iryo-koujo/ ----
    ik_url = f"{base}/calculators/iryo-koujo/"
    ik_ld = [
        {
            "@type": "WebApplication",
            "name": "医療費控除・セルフメディケーション税制 還付額シミュレーター（令和8年分）",
            "url": ik_url,
            "applicationCategory": "FinanceApplication",
            "operatingSystem": "Any (ウェブブラウザ)",
            "browserRequirements": "JavaScript",
            "inLanguage": "ja",
            "isAccessibleForFree": True,
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "JPY"},
            "description": "支払った医療費・補てん額・課税される所得金額から、医療費控除額と所得税・住民税の軽減（還付）額の目安を計算します。セルフメディケーション税制の控除額も同時に計算して有利な制度を表示します。",
            "publisher": {"@type": "Organization", "name": site["name"], "url": base + "/"},
        },
        _breadcrumb_ld(base, [
            ("ホーム", "/"),
            ("計算機", "/calculators/"),
            ("医療費控除 還付額シミュレーター", "/calculators/iryo-koujo/"),
        ]),
        _faq_jsonld(IRYO_FAQ),
    ]
    ik_head = head_block(
        site,
        title=f'医療費控除・セルフメディケーション税制 還付額シミュレーター（令和8年分） | {site["name"]}',
        description="医療費・保険金の補てん・課税所得を入れると、医療費控除額と所得税・住民税の還付・軽減額の目安を計算。セルフメディケーション税制と比べて有利な制度も表示します。国税庁の計算式と令和8年分の税率に対応。",
        canonical=ik_url,
        og_type="website",
        og_image="/assets/images/og-default.jpg",
        jsonld=ik_ld,
    )
    pages_out.append(("calculators/iryo-koujo/index.html",
                      page_shell(site, head_html=ik_head, active="calculators",
                                 main_html=_iryo_koujo_main(site, ad_html))))
    sitemap.append((ik_url, CALC_LASTMOD, "weekly", "0.9"))

    return pages_out, sitemap


def home_calc_section() -> str:
    """ホーム上部に置く「無料計算機」セクションの HTML。"""
    return (
        '\n<section class="section wrap" aria-labelledby="calc-title">\n'
        '  <div class="section-head"><h2 id="calc-title">無料計算機</h2>'
        '<div class="section-links"><a class="section-more" href="/calculators/">計算機一覧 <span aria-hidden="true">→</span></a></div></div>\n'
        '  <div class="calc-grid">'
        '<a class="calc-tile" href="/calculators/furusato/">'
        '<span class="calc-tile-icon" aria-hidden="true">税</span>'
        '<span class="calc-tile-kicker">令和8年分 · 総務省の計算式</span>'
        '<strong class="calc-tile-title">ふるさと納税 控除上限額かんたんシミュレーター</strong>'
        '<span class="calc-tile-desc">年収（給与収入）と家族構成を選ぶと、自己負担2,000円で済む寄附額の上限（目安）と、年収別の年間目安表をすぐに計算します。</span>'
        '<span class="calc-tile-more">計算してみる <span aria-hidden="true">→</span></span>'
        '</a>'
        '<a class="calc-tile" href="/calculators/iryo-koujo/">'
        '<span class="calc-tile-icon" aria-hidden="true">医</span>'
        '<span class="calc-tile-kicker">令和8年分 · 国税庁の計算式</span>'
        '<strong class="calc-tile-title">医療費控除・セルフメディケーション税制 還付額シミュレーター</strong>'
        '<span class="calc-tile-desc">医療費・補てん額・課税所得を入れると、医療費控除額と所得税・住民税の還付・軽減額の目安を計算します。</span>'
        '<span class="calc-tile-more">計算してみる <span aria-hidden="true">→</span></span>'
        '</a>'
        '</div>\n'
        '</section>\n'
    )
