/* 暮らしメモ — ふるさと納税 控除上限額かんたんシミュレーター
 *
 * 総務省「ふるさと納税のしくみ｜税金の控除について」の計算式
 *   控除上限額 = 住民税所得割額 × 20% ÷ (90% − 所得税の税率 × 1.021) + 2,000円
 * と、令和8年分（2026年）の所得税・個人住民税の控除額をつかって
 * 控除上限額（目安）を計算します。
 *
 * 入力した値はサーバーに送信せず、ブラウザの中だけで計算します。
 */
(function (global) {
  'use strict';

  var FUKKO = 1.021; /* 復興特別所得税（2.1%）を含む率 */

  /* 所得税の税率（令和8年分・課税所得は1,000円未満切捨て） */
  var BRACKETS = [
    { max: 1949000, rate: 0.05, range: '195万円以下' },
    { max: 3299000, rate: 0.10, range: '195万円超330万円以下' },
    { max: 6949000, rate: 0.20, range: '330万円超695万円以下' },
    { max: 8999000, rate: 0.23, range: '695万円超900万円以下' },
    { max: 17999000, rate: 0.33, range: '900万円超1,800万円以下' },
    { max: 39999000, rate: 0.40, range: '1,800万円超4,000万円以下' },
    { max: Infinity, rate: 0.45, range: '4,000万円超' }
  ];

  /* 家族構成（高校生 = 16〜18歳の扶養親族、大学生 = 19〜22歳の特定扶養親族） */
  var FAMILIES = [
    { id: 'single', group: '配偶者控除なし', label: '独身（配偶者なし）', spouse: 0, hs: 0, univ: 0 },
    { id: 'dual', group: '配偶者控除なし', label: '夫婦（共働き・配偶者控除なし）', spouse: 0, hs: 0, univ: 0 },
    { id: 'dual_hs', group: '配偶者控除なし', label: '共働き＋子1人（高校生 16〜18歳）', spouse: 0, hs: 1, univ: 0 },
    { id: 'dual_univ', group: '配偶者控除なし', label: '共働き＋子1人（大学生 19〜22歳）', spouse: 0, hs: 0, univ: 1 },
    { id: 'dual_hs_univ', group: '配偶者控除なし', label: '共働き＋子2人（大学生＋高校生）', spouse: 0, hs: 1, univ: 1 },
    { id: 'spouse', group: '配偶者控除あり', label: '夫婦（配偶者に収入なし）', spouse: 1, hs: 0, univ: 0 },
    { id: 'spouse_hs', group: '配偶者控除あり', label: '夫婦＋子1人（高校生 16〜18歳）', spouse: 1, hs: 1, univ: 0 },
    { id: 'spouse_univ', group: '配偶者控除あり', label: '夫婦＋子1人（大学生 19〜22歳）', spouse: 1, hs: 0, univ: 1 },
    { id: 'spouse_hs_univ', group: '配偶者控除あり', label: '夫婦＋子2人（大学生＋高校生）', spouse: 1, hs: 1, univ: 1 }
  ];

  var TABLE_INCOMES = [
    2000000, 3000000, 4000000, 5000000, 6000000, 7000000, 8000000,
    9000000, 10000000, 11000000, 12000000, 13000000, 14000000, 15000000
  ];

  var MAX_INCOME = 25000000; /* 2,500万円まで */
  var MIN_INCOME = 10000;    /* 1万円から */

  function floor1000(x) {
    return Math.floor(x / 1000) * 1000;
  }

  function formatNum(n) {
    return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  }

  function formatYen(n) {
    return formatNum(n) + '円';
  }

  function formatManYen(yen) {
    var man = yen / 10000;
    if (Math.floor(man) === man) return formatNum(man) + '万円';
    return formatNum(Math.round(man * 10) / 10) + '万円';
  }

  function familyById(id) {
    for (var i = 0; i < FAMILIES.length; i++) {
      if (FAMILIES[i].id === id) return FAMILIES[i];
    }
    return FAMILIES[0];
  }

  /* 給与所得控除（令和8・9年分） */
  function salaryDeduction(income) {
    if (income <= 2200000) return 740000;
    if (income <= 3600000) return Math.floor(income * 0.30 + 80000);
    if (income <= 6600000) return Math.floor(income * 0.20 + 440000);
    if (income <= 8500000) return Math.floor(income * 0.10 + 1100000);
    return 1950000;
  }

  function salaryDeductionRule(income) {
    if (income <= 2200000) return '220万円以下は740,000円';
    if (income <= 3600000) return formatYen(income) + ' × 30% + 80,000円';
    if (income <= 6600000) return formatYen(income) + ' × 20% + 440,000円';
    if (income <= 8500000) return formatYen(income) + ' × 10% + 1,100,000円';
    return '850万円超は上限1,950,000円';
  }

  /* 所得税の基礎控除（令和8年分） */
  function incomeTaxBasicDeduction(totalIncome) {
    if (totalIncome <= 1320000) return 1040000;
    if (totalIncome <= 3360000) return 620000;
    if (totalIncome <= 4890000) return 620000;
    if (totalIncome <= 6550000) return 670000;
    if (totalIncome <= 23500000) return 620000;
    if (totalIncome <= 24000000) return 480000;
    if (totalIncome <= 24500000) return 320000;
    if (totalIncome <= 25000000) return 160000;
    return 0;
  }

  /* 住民税の基礎控除 */
  function residentTaxBasicDeduction(totalIncome) {
    if (totalIncome <= 24000000) return 430000;
    if (totalIncome <= 24500000) return 290000;
    if (totalIncome <= 25000000) return 150000;
    return 0;
  }

  function bracketFor(taxable) {
    if (taxable <= 0) return { rate: 0, range: '' };
    for (var i = 0; i < BRACKETS.length; i++) {
      if (taxable <= BRACKETS[i].max) return BRACKETS[i];
    }
    return BRACKETS[BRACKETS.length - 1];
  }

  /**
   * 控除上限額（目安）を計算する。
   * params = { incomeYen: 給与収入（円）, family: 家族構成ID, otherDeductionYen: その他の所得控除（円・任意） }
   */
  function calc(params) {
    params = params || {};
    var income = Number(params.incomeYen);
    if (!isFinite(income) || income <= 0) return null;
    income = Math.floor(income);
    var fam = familyById(params.family || 'single');
    var other = Math.max(0, Math.floor(Number(params.otherDeductionYen) || 0));

    var empDed = salaryDeduction(income);
    var employment = Math.max(0, floor1000(income - empDed));
    var social = Math.floor(income * 0.15); /* 社会保険料控除は給与収入の15%と仮定 */
    var totalIncome = employment;           /* 給与収入のみ */

    var basicRes = residentTaxBasicDeduction(totalIncome);
    var basicInc = incomeTaxBasicDeduction(totalIncome);

    var spouseRes = 0, spouseInc = 0, spouseDiff = 0;
    if (fam.spouse) {
      if (totalIncome <= 9000000) { spouseRes = 330000; spouseInc = 380000; spouseDiff = 50000; }
      else if (totalIncome <= 9500000) { spouseRes = 220000; spouseInc = 260000; spouseDiff = 40000; }
      else if (totalIncome <= 10000000) { spouseRes = 110000; spouseInc = 130000; spouseDiff = 20000; }
    }

    var depRes = fam.hs * 330000 + fam.univ * 450000;
    var depInc = fam.hs * 380000 + fam.univ * 630000;
    var depDiff = fam.hs * 50000 + fam.univ * 180000;

    /* 住民税 */
    var resTaxable = Math.max(0, floor1000(employment - social - basicRes - spouseRes - depRes - other));
    var diffSum = 50000 + spouseDiff + depDiff;
    var adjustment = 0;
    if (totalIncome <= 25000000) {
      if (resTaxable <= 2000000) {
        adjustment = Math.floor(Math.min(diffSum, resTaxable) * 0.05);
      } else {
        adjustment = Math.floor(Math.max(diffSum - (resTaxable - 2000000), 50000) * 0.05);
      }
    }
    var resLevy = Math.max(0, Math.floor(resTaxable * 0.10) - adjustment);

    /* 所得税 */
    var incTaxable = Math.max(0, floor1000(employment - social - basicInc - spouseInc - depInc - other));
    var bracket = bracketFor(incTaxable);
    var rate = bracket.rate;

    var denominator = 0.90 - rate * FUKKO;
    var rawLimit = resLevy * 0.20 / denominator + 2000;
    var capByIncome = floor1000(employment * 0.30) + 2000; /* 寄附金控除の対象は総所得金額等の30%が上限 */
    if (rawLimit > capByIncome) rawLimit = capByIncome;
    var limit = Math.floor(rawLimit / 1000) * 1000;
    if (limit < 2000) limit = 2000;

    return {
      income: income,
      family: fam,
      other: other,
      salaryDeduction: empDed,
      employment: employment,
      social: social,
      basicResident: basicRes,
      basicIncome: basicInc,
      spouseResident: spouseRes,
      spouseIncome: spouseInc,
      spouseDiff: spouseDiff,
      dependentResident: depRes,
      dependentIncome: depInc,
      dependentDiff: depDiff,
      diffSum: diffSum,
      residentTaxable: resTaxable,
      adjustment: adjustment,
      residentLevy: resLevy,
      incomeTaxable: incTaxable,
      rate: rate,
      ratePct: Math.round(rate * 100),
      rateRange: bracket.range,
      rawLimit: rawLimit,
      limit: limit,
      netDonation: Math.max(0, limit - 2000)
    };
  }

  /* 年収ごとの控除上限額（目安）の一覧 */
  function annualTable(familyId, otherDeductionYen, currentIncomeYen) {
    var incomes = TABLE_INCOMES.slice();
    var cur = Number(currentIncomeYen);
    var curRow = null;
    if (isFinite(cur) && cur >= MIN_INCOME && cur <= MAX_INCOME) {
      var rounded = Math.floor(cur / 10000) * 10000;
      if (rounded >= 1000000 && incomes.indexOf(rounded) === -1 && rounded <= 15000000) {
        incomes.push(rounded);
        incomes.sort(function (a, b) { return a - b; });
      }
      curRow = rounded;
    }
    var rows = [];
    for (var i = 0; i < incomes.length; i++) {
      var r = calc({ incomeYen: incomes[i], family: familyId, otherDeductionYen: otherDeductionYen });
      rows.push({ incomeYen: incomes[i], limit: r ? r.limit : 0, isYou: curRow === incomes[i] });
    }
    return rows;
  }

  /* ------------------------------------------------------------------
   * 画面表示用の HTML 生成（サーバー側の初期表示と同じ形にそろえる）
   * ------------------------------------------------------------------ */

  function breakdownRowsHTML(r) {
    var fam = r.family;
    var rows = [];
    function row(label, amount, basis) {
      rows.push(
        '<tr><th scope="row">' + label + '</th><td class="num">' + amount +
        '</td><td class="basis">' + basis + '</td></tr>'
      );
    }
    function esc(s) {
      return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    }
    row('給与収入（額面）', formatYen(r.income), '源泉徴収票の「支払金額」');
    row('給与所得控除', formatYen(r.salaryDeduction), '令和8・9年分：' + esc(salaryDeductionRule(r.income)));
    row('給与所得', formatYen(r.employment), '給与収入 − 給与所得控除');
    row('社会保険料控除', formatYen(r.social), '給与収入 × 15% と仮定');
    row('基礎控除（住民税）', formatYen(r.basicResident), '合計所得2,400万円以下は43万円');
    row('配偶者控除（住民税）', formatYen(r.spouseResident), fam.spouse ? '配偶者控除あり（' + esc(fam.label) + '）' : '配偶者控除なしのため0円');
    row('扶養控除（住民税）', formatYen(r.dependentResident), '高校生' + fam.hs + '人×33万円 ＋ 大学生' + fam.univ + '人×45万円');
    if (r.other > 0) row('その他の所得控除', formatYen(r.other), 'iDeCo・医療費控除などの入力値');
    row('住民税の課税所得', formatYen(r.residentTaxable), '給与所得 − 所得控除（1,000円未満切捨て）');
    row('住民税所得割額', formatYen(r.residentLevy), '課税所得 × 10% − 調整控除 ' + formatYen(r.adjustment));
    row('所得税の課税所得', formatYen(r.incomeTaxable), '給与所得 − 所得税の所得控除（基礎控除 ' + formatYen(r.basicIncome) + ' など）');
    row('所得税の限界税率', r.ratePct + '%', r.rate > 0
      ? '課税所得 ' + esc(r.rateRange) + '（復興特別所得税込み ' + (r.rate * FUKKO * 100).toFixed(2) + '%）'
      : '所得税の課税所得が0円のため0%');
    row('<strong>控除上限額（目安）</strong>', '<strong>' + formatYen(r.limit) + '</strong>',
      '所得割 ' + formatYen(r.residentLevy) + ' × 20% ÷ (90% − ' + r.ratePct + '% × 1.021) + 2,000円 = ' +
      formatYen(Math.round(r.rawLimit)) + ' → 1,000円未満切捨て');
    return rows.join('\n');
  }

  function annualRowsHTML(rows) {
    var base = 0;
    var i;
    for (i = 0; i < rows.length; i++) if (rows[i].isYou) base = rows[i].limit;
    var out = [];
    for (i = 0; i < rows.length; i++) {
      var it = rows[i];
      var diff;
      if (it.isYou) diff = 'あなたの年収';
      else if (!base) diff = '—';
      else if (it.limit === base) diff = '±0円';
      else diff = (it.limit > base ? '+' : '−') + formatYen(Math.abs(it.limit - base));
      out.push(
        '<tr' + (it.isYou ? ' class="is-you"' : '') + '><th scope="row">' + formatNum(it.incomeYen / 10000) +
        '万円' + (it.isYou ? '（あなたの年収）' : '') + '</th><td class="num">' + formatYen(it.limit) +
        '</td><td>' + diff + '</td></tr>'
      );
    }
    return out.join('\n');
  }

  function summaryText(r) {
    var sub = '年収' + formatNum(r.income / 10000) + '万円・' + r.family.label +
      ' · 所得税の限界税率 ' + r.ratePct + '%';
    if (r.rate > 0) sub += '（復興特別所得税込み ' + (r.rate * FUKKO * 100).toFixed(2) + '%）';
    var note;
    if (r.limit <= 2000) {
      note = '所得割額が少ないため、控除の効果はほとんどありません（目安 ' + formatYen(r.limit) + '）。';
    } else {
      note = '年収' + formatNum(r.income / 10000) + '万円・' + r.family.label + 'の場合、控除上限額は' +
        formatYen(r.limit) + '（目安）です。この範囲なら自己負担は2,000円で済みます。';
    }
    return {
      limitText: formatYen(r.limit),
      subText: sub,
      residentLevyText: formatYen(r.residentLevy),
      rateText: r.ratePct + '%',
      netText: formatYen(r.netDonation),
      noteText: note
    };
  }

  var FurusatoCalc = {
    FUKKO: FUKKO,
    BRACKETS: BRACKETS,
    FAMILIES: FAMILIES,
    TABLE_INCOMES: TABLE_INCOMES,
    MIN_INCOME: MIN_INCOME,
    MAX_INCOME: MAX_INCOME,
    familyById: familyById,
    salaryDeduction: salaryDeduction,
    formatNum: formatNum,
    formatYen: formatYen,
    formatManYen: formatManYen,
    calc: calc,
    annualTable: annualTable,
    breakdownRowsHTML: breakdownRowsHTML,
    annualRowsHTML: annualRowsHTML,
    summaryText: summaryText
  };

  global.FurusatoCalc = FurusatoCalc;

  if (typeof document === 'undefined') return;

  /* ------------------------------------------------------------------
   * 画面の操作
   * ------------------------------------------------------------------ */

  var els = {};
  var DEFAULT = { incomeMan: '500', family: 'single', otherMan: '0' };

  /* GA4 — 計算機の使用イベント（ページ表示ごとに1回）とリセットイベント。失敗しても計算はそのまま動きます。 */
  var useTracked = false;
  var lastResetAt = 0;
  function trackCalc(eventName) {
    try {
      if (typeof gtag === 'function') {
        gtag('event', eventName, { calculator_name: 'furusato', site_sub: 'jp' });
      }
    } catch (e) { /* analytics must never break the calculator */ }
  }
  function trackUse() {
    if (useTracked) return;
    useTracked = true;
    trackCalc('calculator_use');
  }
  function trackReset() {
    var now = Date.now();
    if (now - lastResetAt < 1000) return;
    lastResetAt = now;
    trackCalc('calculator_reset');
  }

  function toHalfWidth(s) {
    return String(s == null ? '' : s)
      .replace(/[０-９]/g, function (c) { return String.fromCharCode(c.charCodeAt(0) - 0xFEE0); })
      .replace(/[，、\s]/g, '')
      .replace(/[．]/g, '.');
  }

  function parseMan(value) {
    var t = toHalfWidth(value);
    if (t === '') return NaN;
    if (!/^\d+(\.\d+)?$/.test(t)) return NaN;
    return Math.round(parseFloat(t) * 10000);
  }

  function setText(id, text) {
    if (els[id]) els[id].textContent = text;
  }

  function render() {
    if (!els.form) return;
    var incomeYen = parseMan(els.income.value);
    var otherYen = els.other.value.trim() === '' ? 0 : parseMan(els.other.value);
    var familyId = els.family.value;
    var valid = isFinite(incomeYen) && incomeYen >= MIN_INCOME && incomeYen <= MAX_INCOME;
    if (els.other.value.trim() !== '' && !isFinite(otherYen)) valid = false;

    if (!valid) {
      els.error.hidden = false;
      setText('fs-limit', '—');
      setText('fs-sub', '年収と家族構成を入力してください。');
      setText('fs-fact-shotide', '—');
      setText('fs-fact-rate', '—');
      setText('fs-fact-net', '—');
      if (els.breakdown) els.breakdown.innerHTML = '';
      setText('fs-note', '年収は1万円以上2,500万円以下で入力してください。');
      return false;
    }
    els.error.hidden = true;

    var r = calc({ incomeYen: incomeYen, family: familyId, otherDeductionYen: otherYen || 0 });
    var s = summaryText(r);
    setText('fs-limit', s.limitText);
    setText('fs-sub', s.subText);
    setText('fs-fact-shotide', s.residentLevyText);
    setText('fs-fact-rate', s.rateText);
    setText('fs-fact-net', s.netText);
    if (els.breakdown) els.breakdown.innerHTML = breakdownRowsHTML(r);
    setText('fs-note', s.noteText);

    if (els.annualBody) {
      var rows = annualTable(familyId, otherYen || 0, incomeYen);
      els.annualBody.innerHTML = annualRowsHTML(rows);
      setText('fs-table-cap', '家族構成：' + r.family.label);
    }
    return true;
  }

  function applyChips() {
    if (!els.chips) return;
    var buttons = els.chips.querySelectorAll('button[data-value]');
    for (var i = 0; i < buttons.length; i++) {
      var b = buttons[i];
      b.classList.toggle('is-active', toHalfWidth(els.income.value) === String(b.getAttribute('data-value')));
    }
  }

  function init() {
    els.form = document.getElementById('fs-form');
    if (!els.form) return;
    els.income = document.getElementById('fs-income');
    els.family = document.getElementById('fs-family');
    els.other = document.getElementById('fs-other');
    els.error = document.getElementById('fs-error');
    els.breakdown = document.getElementById('fs-breakdown');
    els.annualBody = document.getElementById('fs-annual-body');
    els.chips = document.getElementById('fs-income-chips');
    els.reset = document.getElementById('fs-reset');

    var ids = ['fs-limit', 'fs-sub', 'fs-fact-shotide', 'fs-fact-rate', 'fs-fact-net', 'fs-note', 'fs-table-cap'];
    for (var i = 0; i < ids.length; i++) els[ids[i]] = document.getElementById(ids[i]);

    els.form.addEventListener('submit', function (e) {
      e.preventDefault();
      if (render()) trackUse();
    });
    els.income.addEventListener('input', function () { applyChips(); if (render()) trackUse(); });
    els.family.addEventListener('change', function () { if (render()) trackUse(); });
    els.other.addEventListener('input', function () { if (render()) trackUse(); });
    if (els.chips) {
      els.chips.addEventListener('click', function (e) {
        var b = e.target.closest ? e.target.closest('button[data-value]') : null;
        if (!b) return;
        els.income.value = b.getAttribute('data-value');
        applyChips();
        if (render()) trackUse();
      });
    }
    if (els.reset) {
      els.reset.addEventListener('click', function () {
        els.income.value = DEFAULT.incomeMan;
        els.family.value = DEFAULT.family;
        els.other.value = DEFAULT.otherMan;
        applyChips();
        render();
        trackReset();
      });
    }

    applyChips();
    render();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})(typeof window !== 'undefined' ? window : this);
