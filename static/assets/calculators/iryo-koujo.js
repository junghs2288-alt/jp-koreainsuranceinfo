/* 暮らしメモ — 医療費控除・セルフメディケーション税制 還付額シミュレーター（令和8年分・2026年分）
   - 医療費控除額 = (支払った医療費 − 保険金などで補てんされる金額) − min(10万円, 総所得金額等×5%)
     上限200万円（国税庁 No.1120）
   - セルフメディケーション税制 = 特定一般用医薬品等購入費 − 12,000円（上限88,000円）。
     一定の取組（健康診断・予防接種など）を行った年のみ適用（国税庁 No.1129）
   - 医療費控除とセルフメディケーション税制は選択適用（どちらか一方）
   - 所得税：令和8年分の速算表（国税庁 No.2260）＋復興特別所得税2.1%
   - 住民税：所得割の軽減は控除額×10%で計算（翌年度分・目安）
   すべてブラウザ内で計算し、入力した値は送信・保存しません。 */
(function (root) {
  'use strict';

  var RULES = {
    asOf: '2027-01-01',
    basicThreshold: 100000,      /* 10万円 */
    lowIncomeRate: 0.05,         /* 総所得金額等が200万円未満は5% */
    medicalCap: 2000000,         /* 医療費控除の上限 200万円 */
    selfThreshold: 12000,        /* セルフメディケーション 12,000円 */
    selfCap: 88000,              /* 上限 88,000円 */
    reconstructionRate: 0.021,   /* 復興特別所得税 2.1% */
    residentRate: 0.10           /* 住民税所得割 10% */
  };

  /* 令和8年分 所得税の速算表（国税庁 No.2260） */
  var BRACKETS = [
    { max: 1949000, rate: 0.05, sub: 0 },
    { max: 3299000, rate: 0.10, sub: 97500 },
    { max: 6949000, rate: 0.20, sub: 427500 },
    { max: 8999000, rate: 0.23, sub: 636000 },
    { max: 17999000, rate: 0.33, sub: 1536000 },
    { max: 39999000, rate: 0.40, sub: 2796000 },
    { max: Infinity, rate: 0.45, sub: 4796000 }
  ];

  function toNumber(v) {
    if (typeof v === 'number') return isFinite(v) ? v : 0;
    var n = Number(String(v == null ? '' : v).replace(/[^0-9.\-]/g, ''));
    return isFinite(n) ? n : 0;
  }

  function floor1000(x) { return Math.floor(Math.max(0, x) / 1000) * 1000; }

  function taxOf(taxableIncome) {
    var t = floor1000(taxableIncome);
    if (t < 1000) {
      return { taxable: 0, rate: 0, incomeTax: 0, reconstruction: 0, total: 0 };
    }
    var b = BRACKETS[BRACKETS.length - 1];
    for (var i = 0; i < BRACKETS.length; i++) {
      if (t <= BRACKETS[i].max) { b = BRACKETS[i]; break; }
    }
    var base = Math.max(0, Math.floor(t * b.rate - b.sub));
    var recon = Math.floor(base * RULES.reconstructionRate);
    return { taxable: t, rate: b.rate, incomeTax: base, reconstruction: recon, total: base + recon };
  }

  function savingsFor(deduction, taxableIncome) {
    var before = taxOf(taxableIncome);
    var after = taxOf(Math.max(0, taxableIncome - deduction));
    var incomeTaxSaved = before.total - after.total;
    var residentSaved = taxableIncome > 0 ? Math.floor(deduction * RULES.residentRate) : 0;
    return {
      deduction: deduction,
      incomeTaxBefore: before.total, incomeTaxAfter: after.total,
      incomeTaxSaved: incomeTaxSaved,
      residentSaved: residentSaved,
      totalSaved: incomeTaxSaved + residentSaved,
      marginalRate: before.rate
    };
  }

  function calcIryo(input) {
    input = input || {};
    var taxableIncome = Math.max(0, toNumber(input.taxableIncome));
    var lowIncome = !!input.lowIncome;
    var totalIncome = Math.max(0, toNumber(input.totalIncome));
    var medical = Math.max(0, toNumber(input.medical));
    var reimburse = Math.max(0, toNumber(input.reimburse));
    var otc = Math.max(0, toNumber(input.otc));
    var tookAction = !!input.tookAction;

    var threshold = lowIncome ? Math.min(RULES.basicThreshold, Math.floor(totalIncome * RULES.lowIncomeRate)) : RULES.basicThreshold;
    var netMedical = Math.max(0, medical - reimburse);
    var iryoDeduction = Math.min(RULES.medicalCap, Math.max(0, netMedical - threshold));
    var selfDeduction = tookAction ? Math.min(RULES.selfCap, Math.max(0, otc - RULES.selfThreshold)) : 0;

    var iryo = savingsFor(iryoDeduction, taxableIncome);
    var self = savingsFor(selfDeduction, taxableIncome);
    var choice = iryoDeduction >= selfDeduction ? 'iryo' : 'self';
    var chosen = choice === 'iryo' ? iryo : self;
    var other = choice === 'iryo' ? self : iryo;

    return {
      taxableIncome: taxableIncome, lowIncome: lowIncome, totalIncome: totalIncome,
      medical: medical, reimburse: reimburse, otc: otc, tookAction: tookAction,
      threshold: threshold, netMedical: netMedical,
      iryoDeduction: iryoDeduction, selfDeduction: selfDeduction,
      choice: choice, chosen: chosen, other: other,
      iryo: iryo, self: self,
      incomeTaxSaved: chosen.incomeTaxSaved, residentSaved: chosen.residentSaved,
      totalSaved: chosen.totalSaved
    };
  }

  /* ---------------- DOM ---------------- */
  function yen(n) {
    return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ',') + '円';
  }
  function escHtml(s) {
    return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function initDom() {
    var form = document.getElementById('ik-form');
    if (!form) return;
    var taxableEl = document.getElementById('ik-taxable');
    var lowEl = document.getElementById('ik-low');
    var totalEl = document.getElementById('ik-total');
    var totalField = document.getElementById('ik-total-field');
    var medicalEl = document.getElementById('ik-medical');
    var reimburseEl = document.getElementById('ik-reimburse');
    var otcEl = document.getElementById('ik-otc');
    var actionEl = document.getElementById('ik-action');
    var errEl = document.getElementById('ik-error');

    var outBig = document.getElementById('ik-big');
    var outSub = document.getElementById('ik-sub');
    var outDed = document.getElementById('ik-ded');
    var outDedSub = document.getElementById('ik-ded-sub');
    var outIncome = document.getElementById('ik-income');
    var outIncomeSub = document.getElementById('ik-income-sub');
    var outResident = document.getElementById('ik-resident');
    var outResidentSub = document.getElementById('ik-resident-sub');
    var outCompare = document.getElementById('ik-compare');
    var outNote = document.getElementById('ik-note');
    var outRows = document.getElementById('ik-rows');

    var useTracked = false;
    var lastResetAt = 0;
    function trackCalc(eventName) {
      try {
        if (typeof gtag === 'function') {
          gtag('event', eventName, { calculator_name: 'iryo-koujo', site_sub: 'jp' });
        }
      } catch (e) { /* analytics must never break the calculator */ }
    }
    function trackUse() { if (useTracked) return; useTracked = true; trackCalc('calculator_use'); }
    function trackReset() {
      var now = Date.now();
      if (now - lastResetAt < 1000) return;
      lastResetAt = now;
      trackCalc('calculator_reset');
    }

    try {
      var params = new URLSearchParams(root.location ? root.location.search : '');
      if (params.get('taxable')) taxableEl.value = params.get('taxable');
      if (params.get('medical')) medicalEl.value = params.get('medical');
      if (params.get('reimburse')) reimburseEl.value = params.get('reimburse');
      if (params.get('otc')) otcEl.value = params.get('otc');
      if (params.get('low') === '1') lowEl.value = 'yes';
      if (params.get('action') === '1') actionEl.value = 'yes';
      if (params.get('total')) totalEl.value = params.get('total');
    } catch (e) { /* ignore */ }

    function readInput() {
      return {
        taxableIncome: toNumber(taxableEl.value),
        lowIncome: lowEl.value === 'yes',
        totalIncome: toNumber(totalEl ? totalEl.value : 0),
        medical: toNumber(medicalEl.value),
        reimburse: toNumber(reimburseEl.value),
        otc: toNumber(otcEl.value),
        tookAction: actionEl.value === 'yes'
      };
    }

    function render() {
      var inp = readInput();
      if (totalField) totalField.hidden = !inp.lowIncome;
      if (inp.taxableIncome < 0 || inp.medical < 0 || inp.reimburse < 0 || inp.otc < 0) {
        errEl.hidden = false; errEl.textContent = '金額は0円以上の数字で入力してください。';
        return null;
      }
      errEl.hidden = true;
      var r = calcIryo(inp);

      outBig.textContent = yen(r.totalSaved) + '（目安）';
      outSub.textContent = (r.choice === 'iryo' ? '医療費控除' : 'セルフメディケーション税制') +
        'を選択 · 控除額 ' + yen(r.chosen.deduction) + ' · 所得税率 ' + Math.round(r.chosen.marginalRate * 100) + '%';

      outDed.textContent = yen(r.chosen.deduction);
      outDedSub.textContent = r.choice === 'iryo' ? '控除額（上限200万円）' : '控除額（上限88,000円）';
      outIncome.textContent = yen(r.incomeTaxSaved);
      outIncomeSub.textContent = '所得税＋復興特別所得税2.1%の軽減目安';
      outResident.textContent = yen(r.residentSaved);
      outResidentSub.textContent = '住民税所得割10%の軽減目安（翌年度）';
      if (outCompare) {
        outCompare.textContent = '医療費控除：控除額 ' + yen(r.iryoDeduction) + ' ／ 還付・軽減の合計目安 ' + yen(r.iryo.totalSaved) +
          '　｜　セルフメディケーション税制：' + (r.tookAction ? '控除額 ' + yen(r.selfDeduction) + ' ／ 合計目安 ' + yen(r.self.totalSaved) : '「一定の取組」をしていないため対象外');
      }

      outNote.textContent = (r.choice === 'iryo'
        ? '医療費控除の方が有利です（セルフメディケーション税制との差 ' + yen(r.iryo.totalSaved - r.self.totalSaved) + '）。'
        : (r.selfDeduction > r.iryoDeduction
          ? 'セルフメディケーション税制の方が有利です（医療費控除との差 ' + yen(r.self.totalSaved - r.iryo.totalSaved) + '）。'
          : 'どちらも控除額は0円です。医療費が10万円（所得200万円未満は5%）を超えるか、対象医薬品が12,000円を超えるか確認してください。')) +
        ' 医療費控除は控除額そのものが戻るのではなく、控除額に税率を掛けた分だけ所得税・住民税が軽くなります。';

      /* 内訳 */
      var rows = '';
      function row(label, value, basis) {
        rows += '<tr><th scope="row">' + escHtml(label) + '</th><td class="num">' + escHtml(value) + '</td><td class="basis">' + escHtml(basis) + '</td></tr>';
      }
      row('支払った医療費', yen(r.medical), '1年間（1/1〜12/31）に支払った対象医療費');
      row('保険金などで補てんされる金額', yen(r.reimburse), '高額療養費・入院給付金など');
      row('差引金額', yen(r.netMedical), '医療費 − 補てん');
      row('差し引く金額', yen(r.threshold), r.lowIncome ? '総所得金額等の5%（10万円未満）' : '10万円（総所得200万円以上）');
      row('医療費控除額', yen(r.iryoDeduction), '差引金額 − 差し引く金額（上限200万円）');
      row('セルフメディケーション控除額', yen(r.selfDeduction), r.tookAction ? '対象医薬品 − 12,000円（上限88,000円）' : '一定の取組なしのため0円');
      row('採用する控除', r.choice === 'iryo' ? '医療費控除' : 'セルフメディケーション税制', '選択適用のため有利な方を採用');
      row('所得税の軽減（復興特別所得税込み）', yen(r.incomeTaxSaved), '控除前 ' + yen(r.chosen.incomeTaxBefore) + ' → 控除後 ' + yen(r.chosen.incomeTaxAfter));
      row('住民税の軽減（翌年度・目安）', yen(r.residentSaved), '控除額 × 10%');
      row('還付・軽減の合計（目安）', yen(r.totalSaved), '所得税＋住民税');
      outRows.innerHTML = rows;
      return r;
    }

    form.addEventListener('submit', function (e) { e.preventDefault(); if (render()) trackUse(); });
    form.addEventListener('input', function () { render(); });
    form.addEventListener('change', function () { if (render()) trackUse(); });

    var resetEl = document.getElementById('ik-reset');
    if (resetEl) {
      resetEl.addEventListener('click', function () {
        taxableEl.value = '3000000';
        lowEl.value = 'no';
        totalEl.value = '1500000';
        medicalEl.value = '300000';
        reimburseEl.value = '0';
        otcEl.value = '0';
        actionEl.value = 'no';
        render();
        trackReset();
      });
    }

    render();
  }

  var api = {
    RULES: RULES, BRACKETS: BRACKETS,
    taxOf: taxOf, savingsFor: savingsFor, calcIryo: calcIryo, toNumber: toNumber
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.IryoKoujo = api;

  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', initDom);
    else initDom();
  }
})(typeof window !== 'undefined' ? window : this);
