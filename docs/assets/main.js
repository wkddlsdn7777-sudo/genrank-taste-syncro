/* AI 취향 싱크로율 — game logic (vanilla JS, no dependencies) */
(function () {
  'use strict';

  var POINTS = [100, 86, 71, 57, 43, 29, 14, 0];
  var ROUNDS = 5;
  var OPTIONS = 8;

  var state = { snap: null, list: [], idx: 0, done: false, answers: [] };

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = text;
    return n;
  }
  function shuffle(a) {
    for (var i = a.length - 1; i > 0; i--) {
      var j = Math.floor(Math.random() * (i + 1));
      var t = a[i]; a[i] = a[j]; a[j] = t;
    }
    return a;
  }
  function fmtScore(s) {
    if (typeof s !== 'number') return '–';
    return (Math.round(s * 10) / 10).toFixed(1);
  }
  function weekShort(ws) {
    if (!ws) return '';
    var p = ws.split('-');
    return p[0] + '.' + p[1] + '.' + p[2];
  }
  function weekNo(ws) {
    try {
      var p = ws.split('-').map(Number);
      var d = new Date(Date.UTC(p[0], p[1] - 1, p[2]));
      var jan1 = new Date(Date.UTC(p[0], 0, 1));
      var start = new Date(jan1.getTime() - jan1.getUTCDay() * 86400000);
      var w = Math.floor((d.getTime() - start.getTime()) / 86400000 / 7) + 1;
      return p[0] + '-' + (w < 10 ? '0' + w : '' + w);
    } catch (e) { return ws; }
  }
  function rankDelta(prev, cur) {
    if (prev === null || prev === undefined) return 'NEW';
    var d = prev - cur;
    if (d > 0) return '▲' + d;
    if (d < 0) return '▼' + (-d);
    return '–';
  }
  function ptsFor(rank) { return POINTS[Math.max(0, Math.min(POINTS.length - 1, rank - 1))]; }

  function titleFor(pct) {
    if (pct >= 90) return { t: 'AI와 취향이 똑같아요', d: '당신이 고른 이름이 매번 AI가 가장 많이 말한 이름 근처에 있었어요. 사실상 AI 6곳의 머릿속을 그대로 읽고 있는 수준.' };
    if (pct >= 70) return { t: '꽤 잘 통하는 편이에요', d: '당신의 감각은 AI 답변에서 자주 나오는 이름과 크게 어긋나지 않아요. 남들이 물어보는 것과 비슷한 걸 고르는 타입.' };
    if (pct >= 50) return { t: '반반이에요', d: 'AI가 많이 말한 이름과 당신의 픽이 절반쯤 겹쳤어요. 취향의 절반은 대중과, 절반은 나만의 기준.' };
    return { t: 'AI와는 길이 달라요', d: 'AI가 많이 말한 이름과 당신의 픽이 꽤 멀었어요. 유행을 따라가기보다 내 눈으로 고르는 타입.' };
  }

  function loadSnapshot() {
    return fetch('./data/snapshot.json', { cache: 'force-cache' }).then(function (r) {
      if (!r.ok) throw new Error('snapshot ' + r.status);
      return r.json();
    });
  }

  function eligibleCategories(snap) {
    return (snap.categories || []).filter(function (c) {
      if (!c.rankings || c.rankings.length < OPTIONS) return false;
      // need 8 distinct, reasonably short names
      var names = c.rankings.slice(0, OPTIONS).map(function (x) { return x.name || ''; });
      for (var i = 0; i < names.length; i++) {
        if (!names[i] || names[i].length > 28) return false;
      }
      return true;
    });
  }

  function buildRound(cat) {
    var opts = cat.rankings.slice(0, OPTIONS).map(function (x) {
      return { slug: x.slug, name: x.name, rank: x.rank, score: x.score, previous_rank: x.previous_rank };
    });
    return { cat: cat, options: shuffle(opts.slice()), pick: null };
  }

  function pickCategories(snap, n) {
    var pool = eligibleCategories(snap);
    // group by root so a set of 5 spreads across different areas of life
    var byRoot = {};
    pool.forEach(function (c) {
      var root = c.grand_name || c.parent_name || '기타';
      (byRoot[root] = byRoot[root] || []).push(c);
    });
    var roots = shuffle(Object.keys(byRoot));
    var chosen = [];
    var i = 0;
    while (chosen.length < n && i < 200) {
      var r = roots[(i * 7 + Math.floor(i / roots.length)) % roots.length] || roots[i % roots.length];
      var arr = byRoot[r];
      if (arr && arr.length) {
        var c = arr.splice(Math.floor(Math.random() * arr.length), 1)[0];
        if (chosen.indexOf(c) === -1) chosen.push(c);
      }
      i++;
      if (i % roots.length === 0) shuffle(roots);
    }
    // fallback if roots ran dry
    while (chosen.length < n && pool.length) {
      var c2 = pool[Math.floor(Math.random() * pool.length)];
      if (chosen.indexOf(c2) === -1) chosen.push(c2);
    }
    return chosen.slice(0, n).map(buildRound);
  }

  function show(section) {
    ['hero', 'game', 'result'].forEach(function (id) {
      var n = $(id);
      if (!n) return;
      if (id === section) n.classList.add(id === 'hero' ? 'hero' : (id === 'game' ? 'game' : 'result') + ' on');
    });
    if (section === 'game') $('game').classList.add('on');
    if (section === 'result') $('result').classList.add('on');
    if (section === 'hero') { $('game').classList.remove('on'); $('result').classList.remove('on'); }
  }

  function renderSteps() {
    var steps = $('steps');
    if (!steps) return;
    steps.innerHTML = '';
    for (var i = 0; i < state.list.length; i++) {
      var s = el('i');
      if (i < state.idx) s.className = 'done';
      if (i === state.idx && !state.done) s.className = 'now';
      steps.appendChild(s);
    }
    var cnt = $('gameCount');
    if (cnt) cnt.textContent = state.done ? '완료' : (state.idx + 1) + ' / ' + state.list.length;
  }

  function renderRound() {
    var r = state.list[state.idx];
    var cat = r.cat;
    renderSteps();
    $('quizCat').textContent = (cat.grand_name ? cat.grand_name + ' › ' : '') + (cat.parent_name ? cat.parent_name + ' › ' : '') + cat.name;
    $('quizQ').textContent = '이 중 마음에 드는 이름 하나는?';
    $('quizHelp').textContent = '정답은 AI 6곳이 이번 주 ' + cat.name + ' 답변에서 가장 많이 말한 이름이에요. 가볍게 골라 보세요.';
    var box = $('options');
    box.innerHTML = '';
    var letters = 'ABCDEFGH';
    r.options.forEach(function (o, i) {
      var b = el('button', 'opt');
      b.type = 'button';
      b.setAttribute('data-rank', o.rank);
      b.appendChild(el('span', 'letter', letters[i]));
      b.appendChild(el('span', 'nm', o.name));
      b.addEventListener('click', function () { choose(b, o); });
      box.appendChild(b);
    });
    var rv = $('reveal');
    rv.classList.remove('on');
    rv.innerHTML = '';
    $('game').classList.add('on');
    var hero = $('hero');
    if (hero) hero.style.display = 'none';
    $('result').classList.remove('on');
    var qh = $('quizQ');
    if (qh) qh.focus({ preventScroll: true });
    window.scrollTo({ top: Math.max(0, $('game').offsetTop - 70), behavior: 'smooth' });
  }

  function choose(btn, opt) {
    var r = state.list[state.idx];
    if (r.pick) return;
    r.pick = opt;
    var buttons = $('options').querySelectorAll('.opt');
    for (var i = 0; i < buttons.length; i++) {
      var b = buttons[i];
      b.disabled = true;
      var rank = parseInt(b.getAttribute('data-rank'), 10);
      if (rank === 1) b.classList.add('answer');
      if (b === btn) b.classList.add('picked');
      if (b !== btn && rank !== 1) b.classList.add('dim');
    }
    var answer = r.cat.rankings[0];
    var second = r.cat.rankings[1] || null;
    var pts = ptsFor(opt.rank);
    state.answers.push({ cat: r.cat, pick: opt, pts: pts, answer: answer });

    var rv = $('reveal');
    rv.innerHTML = '';
    var verdict = el('div', 'verdict');
    verdict.appendChild(el('strong', null, opt.rank === 1 ? '정답! AI 1위를 맞혔어요' : (opt.rank <= 3 ? '아깝다, ' + opt.rank + '위예요' : 'AI 1위는 ' + answer.name)));
    verdict.appendChild(el('span', 'pts', '+' + pts + '점'));
    rv.appendChild(verdict);

    var picks = el('div', 'picks');
    picks.appendChild(el('span', null, '내 픽 · ' + opt.name + ' (AI ' + opt.rank + '위)'));
    picks.appendChild(el('span', null, 'AI 1위 · ' + answer.name + ' (' + fmtScore(answer.score) + '점)'));
    rv.appendChild(picks);

    var facts = el('ul', 'facts');
    if (second) {
      var diff = Math.round((answer.score - second.score) * 10) / 10;
      facts.appendChild(el('li', null, 'GenRank 점수 ' + fmtScore(answer.score) + ' — 2위 ' + second.name + '(' + fmtScore(second.score) + ')와 ' + fmtScore(diff) + '점 차'));
    }
    if (answer.previous_rank === null || answer.previous_rank === undefined) {
      facts.appendChild(el('li', null, '이 1위, 이번 주(2026-' + weekNo(r.cat.week_start).split('-')[1] + '주)에 새로 올라왔어요'));
    } else if (answer.previous_rank > 1) {
      facts.appendChild(el('li', null, '지난주 ' + answer.previous_rank + '위 → 이번 주 1위로 올라왔어요'));
    } else {
      facts.appendChild(el('li', null, '지난주에도 1위 — 이번 주에도 자리를 지켰어요'));
    }
    facts.appendChild(el('li', null, '측정 주 ' + r.cat.week_start + ' (' + weekNo(r.cat.week_start) + '주) · 질문 ' + (r.cat.questions || '–') + '개 · 브랜드 ' + (r.cat.brands || '–') + '개 중'));
    rv.appendChild(facts);

    var links = el('div', 'links');
    var g1 = el('a', 'src', 'GenRank.com에서 이 카테고리 순위 보기');
    g1.href = r.cat.genrank_url; g1.target = '_blank'; g1.rel = 'noopener';
    links.appendChild(g1);
    var g2 = el('a', 'src', '우리 페이지로 정리 보기');
    g2.href = './c/' + r.cat.key + '.html';
    links.appendChild(g2);
    var next = el('button', 'btn btn-primary', state.idx === state.list.length - 1 ? '결과 보기' : '다음 문제 →');
    next.type = 'button';
    next.style.marginLeft = 'auto';
    next.addEventListener('click', nextRound);
    links.appendChild(next);
    rv.appendChild(links);
    rv.classList.add('on');
    next.focus({ preventScroll: true });
    setTimeout(function () { try { rv.scrollIntoView({ behavior: 'smooth', block: 'center' }); } catch (e) {} }, 60);
  }

  function nextRound() {
    if (state.idx === state.list.length - 1) {
      state.done = true;
      renderResult();
      return;
    }
    state.idx++;
    renderRound();
  }

  function totalPct(answers) {
    if (!answers.length) return 0;
    var s = 0;
    answers.forEach(function (a) { s += a.pts; });
    return Math.round(s / answers.length);
  }

  var lastResult = null;

  function renderResult() {
    var pct = totalPct(state.answers);
    var tt = titleFor(pct);
    lastResult = { pct: pct, answers: state.answers, title: tt.t, desc: tt.d };
    var result = $('result');
    result.innerHTML = '';
    result.classList.add('on');
    $('game').classList.remove('on');

    var board = el('div', 'score-board');
    board.appendChild(el('div', 'who', 'AI 6곳의 1위와 내 픽이 얼마나 겹쳤나'));
    var gauge = el('div', 'gauge');
    var ns = 'http://www.w3.org/2000/svg';
    var svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', '0 0 200 200');
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', '싱크로율 ' + pct + '%');
    var c1 = document.createElementNS(ns, 'circle');
    c1.setAttribute('cx', '100'); c1.setAttribute('cy', '100'); c1.setAttribute('r', '84');
    c1.setAttribute('fill', 'none'); c1.setAttribute('stroke', 'currentColor'); c1.setAttribute('stroke-opacity', '.16'); c1.setAttribute('stroke-width', '16');
    var c2 = document.createElementNS(ns, 'circle');
    c2.setAttribute('cx', '100'); c2.setAttribute('cy', '100'); c2.setAttribute('r', '84');
    c2.setAttribute('fill', 'none'); c2.setAttribute('stroke', 'var(--accent)'); c2.setAttribute('stroke-width', '16');
    c2.setAttribute('stroke-linecap', 'round');
    var C = 2 * Math.PI * 84;
    c2.setAttribute('stroke-dasharray', C.toFixed(1) + ' ' + C.toFixed(1));
    c2.setAttribute('stroke-dashoffset', C.toFixed(1));
    svg.appendChild(c1); svg.appendChild(c2);
    gauge.appendChild(svg);
    var num = el('div', 'num');
    var nb = el('b', null, pct + '%');
    num.appendChild(nb); num.appendChild(el('span', null, '싱크로율'));
    gauge.appendChild(num);
    board.appendChild(gauge);
    // animate the ring
    setTimeout(function () {
      try { c2.style.transition = 'stroke-dashoffset .9s cubic-bezier(.2,.7,.2,1)'; c2.style.strokeDashoffset = (C * (1 - pct / 100)).toFixed(1); } catch (e) {}
    }, 30);
    board.appendChild(el('div', 'score-title serif', tt.t));
    board.appendChild(el('p', 'score-desc', tt.d));

    var best = 0;
    try {
      var prevBest = parseInt(localStorage.getItem('syncro.best') || '0', 10) || 0;
      var plays = parseInt(localStorage.getItem('syncro.plays') || '0', 10) || 0;
      best = Math.max(prevBest, pct);
      localStorage.setItem('syncro.best', String(best));
      localStorage.setItem('syncro.plays', String(plays + 1));
    } catch (e) { best = pct; }
    board.appendChild(el('p', 'result-note', '이 기기 최고 기록 ' + best + '% · 이번 판은 ' + state.snap.edition.week_start + ' (' + weekNo(state.snap.edition.week_start) + '주) 측정 기준'));
    result.appendChild(board);

    var ol = el('ul', 'recap');
    state.answers.forEach(function (a) {
      var li = el('li');
      li.appendChild(el('span', 'cat', (a.cat.parent_name ? a.cat.parent_name + ' › ' : '') + a.cat.name));
      li.appendChild(el('span', 'sc', '+' + a.pts + '점'));
      var row = el('span', 'row');
      row.appendChild(el('span', 'mine', '내 픽 ' + a.pick.name));
      var ai = el('span', 'ai');
      ai.appendChild(document.createTextNode('AI 1위 '));
      var b = el('b', null, a.answer.name);
      ai.appendChild(b);
      row.appendChild(ai);
      if (a.pick.rank === 1) row.appendChild(el('span', 'badge hit', '적중'));
      li.appendChild(row);
      ol.appendChild(li);
    });
    result.appendChild(ol);

    var actions = el('div', 'result-actions');
    var save = el('button', 'btn btn-primary', '결과 카드 이미지로 저장');
    save.type = 'button';
    save.addEventListener('click', saveCard);
    actions.appendChild(save);
    var chal = el('button', 'btn', '도전장 링크 복사');
    chal.type = 'button';
    chal.addEventListener('click', copyChallenge);
    actions.appendChild(chal);
    var again = el('button', 'btn', '다른 5문제로 한 판 더');
    again.type = 'button';
    again.addEventListener('click', function () { start(pickCategories(state.snap, ROUNDS)); });
    actions.appendChild(again);
    var browse = el('a', 'btn btn-ghost', '카테고리별 1위 구경하기');
    browse.href = './c/index.html';
    actions.appendChild(browse);
    result.appendChild(actions);

    var note = el('p', 'result-note', '결과는 고른 이름이 AI 1위에서 얼마나 떨어져 있는지로 계산해요(1위 100 → 2위 86 → … → 8위 0). GenRank.com의 AI 추천 순위는 품질이나 판매량 순위가 아니라, AI 답변에 그 이름이 얼마나 자주·앞에 나왔는지를 나타내요.');
    result.appendChild(note);

    window.scrollTo({ top: Math.max(0, result.offsetTop - 70), behavior: 'smooth' });
  }

  function encodeAnswers(answers) {
    return '1.' + answers.map(function (a) { return a.cat.key + ':' + a.pick.rank; }).join('.');
  }
  function decodeAnswers(str) {
    try {
      if (!str || str.indexOf('1.') !== 0) return null;
      var parts = str.slice(2).split('.');
      if (parts.length !== ROUNDS) return null;
      var out = [];
      var byKey = {};
      state.snap.categories.forEach(function (c) { byKey[c.key] = c; });
      for (var i = 0; i < parts.length; i++) {
        var kv = parts[i].split(':');
        var cat = byKey[kv[0]];
        var rk = parseInt(kv[1], 10);
        if (!cat || !(rk >= 1 && rk <= OPTIONS)) return null;
        var opt = null;
        for (var j = 0; j < cat.rankings.length; j++) if (cat.rankings[j].rank === rk) { opt = cat.rankings[j]; break; }
        if (!opt) return null;
        out.push({ cat: cat, pick: { slug: opt.slug, name: opt.name, rank: opt.rank, score: opt.score }, answer: cat.rankings[0], pts: ptsFor(rk) });
      }
      return out;
    } catch (e) { return null; }
  }

  function copyChallenge() {
    if (!lastResult) return;
    var base = location.href.split('?')[0].split('#')[0];
    var url = base + '?g=' + encodeAnswers(lastResult.answers);
    var done = function () {
      var btns = document.querySelectorAll('.result-actions .btn');
      for (var i = 0; i < btns.length; i++) if (btns[i].textContent.indexOf('도전장') === 0) { btns[i].textContent = '복사됨! 친구에게 붙여넣기'; }
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(url).then(done, function () { window.prompt('이 링크를 복사해 친구에게 보내세요', url); });
    } else {
      window.prompt('이 링크를 복사해 친구에게 보내세요', url);
    }
  }

  function drawCard() {
    var cv = $('shareCanvas');
    var W = 1080, H = 1350;
    cv.width = W; cv.height = H;
    var x = cv.getContext('2d');
    var paper = '#f2ecdf', ink = '#191510', accent = '#d7431c', muted = '#6a6154';
    x.fillStyle = paper; x.fillRect(0, 0, W, H);
    x.strokeStyle = ink; x.lineWidth = 6; x.strokeRect(30, 30, W - 60, H - 60);

    function fit(text, maxW) {
      if (x.measureText(text).width <= maxW) return text;
      var t = text;
      while (t.length > 1 && x.measureText(t + '…').width > maxW) t = t.slice(0, -1);
      return t + '…';
    }

    // header
    x.fillStyle = accent; x.beginPath(); x.arc(102, 104, 30, 0, Math.PI * 2); x.fill();
    x.fillStyle = '#fff7ec'; x.font = '900 28px "Noto Sans KR", sans-serif'; x.textAlign = 'center'; x.textBaseline = 'middle';
    x.fillText('AI', 102, 106);
    x.textAlign = 'left'; x.textBaseline = 'alphabetic';
    x.fillStyle = ink; x.font = '900 38px "Noto Sans KR", sans-serif';
    x.fillText('AI 취향 싱크로율', 148, 118);
    x.fillStyle = muted; x.font = '700 23px "Noto Sans KR", sans-serif';
    x.textAlign = 'right';
    x.fillText(state.snap.edition.week_start + ' 측정 · ' + weekNo(state.snap.edition.week_start) + '주', W - 70, 116);
    x.strokeStyle = ink; x.lineWidth = 3; x.beginPath(); x.moveTo(70, 158); x.lineTo(W - 70, 158); x.stroke();

    // big number
    x.textAlign = 'center';
    x.fillStyle = accent; x.font = '900 196px "Noto Sans KR", sans-serif';
    x.fillText(lastResult.pct + '%', W / 2, 352);
    x.fillStyle = ink; x.font = '900 46px "Noto Serif KR", "Noto Sans KR", serif';
    x.fillText(lastResult.title, W / 2, 418);
    x.fillStyle = muted; x.font = '500 24px "Noto Sans KR", sans-serif';
    x.fillText(fit(lastResult.desc, W - 150), W / 2, 460);

    // rows: 5 rows between y=494 and y=1130
    var top = 494, rowH = 128;
    lastResult.answers.forEach(function (a, i) {
      var y = top + i * rowH;
      x.strokeStyle = 'rgba(25,21,16,.22)'; x.lineWidth = 2; x.beginPath(); x.moveTo(70, y); x.lineTo(W - 70, y); x.stroke();
      x.textAlign = 'left';
      x.fillStyle = muted; x.font = '700 20px "Noto Sans KR", sans-serif';
      var catName = (a.cat.parent_name ? a.cat.parent_name + ' › ' : '') + a.cat.name;
      x.fillText(fit(catName, 620), 76, y + 34);
      x.fillStyle = ink; x.font = '900 33px "Noto Sans KR", sans-serif';
      x.fillText(fit('내 픽 ' + a.pick.name, 640), 76, y + 72);
      x.fillStyle = muted; x.font = '500 24px "Noto Sans KR", sans-serif';
      x.fillText(fit('AI 1위 ' + a.answer.name, 640), 76, y + 104);
      x.textAlign = 'right';
      x.fillStyle = accent; x.font = '900 52px "Noto Sans KR", sans-serif';
      x.fillText('+' + a.pts, W - 76, y + 82);
    });
    x.strokeStyle = ink; x.lineWidth = 3; x.beginPath(); x.moveTo(70, top + 5 * rowH); x.lineTo(W - 70, top + 5 * rowH); x.stroke();

    // footer
    x.textAlign = 'left';
    x.fillStyle = ink; x.font = '900 30px "Noto Sans KR", sans-serif';
    x.fillText('나는 AI와 몇 % 통할까?', 76, top + 5 * rowH + 56);
    x.fillStyle = muted; x.font = '700 23px "Noto Sans KR", sans-serif';
    x.fillText('출처: GenRank.com · GenRank.com API v2 응답으로 계산', 76, top + 5 * rowH + 96);
    x.fillStyle = ink; x.font = '500 21px "Noto Sans KR", sans-serif';
    x.fillText('AI 답변에 가장 많이 나온 이름 기준 · 품질·판매 순위 아님', 76, top + 5 * rowH + 130);
  }

  function saveCard() {
    if (!lastResult) return;
    var go = function () {
      drawCard();
      var cv = $('shareCanvas');
      try {
        var url = cv.toDataURL('image/png');
        var a = document.createElement('a');
        a.href = url;
        a.download = 'ai-taste-syncro-' + state.snap.edition.week_start + '-' + lastResult.pct + '.png';
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
      } catch (e) {
        alert('이미지 저장이 막혔어요. 카드를 길게 눌러 저장해 주세요.');
      }
    };
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(go, go); else go();
  }

  function start(list) {
    state.list = list;
    state.idx = 0;
    state.done = false;
    state.answers = [];
    var banner = $('challengeBanner');
    if (banner) banner.classList.remove('on');
    var he = $('homeExtra');
    if (he) he.style.display = 'none';
    renderRound();
  }

  function handleChallenge(param) {
    var decoded = decodeAnswers(param);
    var banner = $('challengeBanner');
    if (!decoded || !banner) return false;
    var pct = totalPct(decoded);
    banner.innerHTML = '';
    banner.appendChild(el('div', null, '친구가 보낸 도전장'));
    var b = el('b', null, '싱크로율 ' + pct + '%');
    banner.appendChild(b);
    banner.appendChild(el('div', null, '"당신은 AI와 몇 % 통할까?" — 같은 문제로 나도 도전해 보세요.'));
    var row = el('div', 'cta-row');
    row.style.marginTop = '10px';
    var go = el('button', 'btn', '같은 문제로 나도 도전');
    go.type = 'button';
    go.addEventListener('click', function () {
      start(decoded.map(function (d) {
        var cat = d.cat;
        var opts = cat.rankings.slice(0, OPTIONS).map(function (x) { return { slug: x.slug, name: x.name, rank: x.rank, score: x.score, previous_rank: x.previous_rank }; });
        return { cat: cat, options: shuffle(opts), pick: null };
      }));
    });
    row.appendChild(go);
    var fresh = el('button', 'btn btn-ghost', '새 문제로 시작');
    fresh.type = 'button';
    fresh.addEventListener('click', function () { start(pickCategories(state.snap, ROUNDS)); });
    row.appendChild(fresh);
    banner.appendChild(row);
    banner.classList.add('on');
    banner.style.display = 'block';
    banner.scrollIntoView({ block: 'center' });
    return true;
  }

  function init(snap) {
    state.snap = snap;
    // edition labels from the live snapshot
    document.querySelectorAll('[data-edition-week]').forEach(function (n) { n.textContent = weekNo(snap.edition.week_start) + '주'; });
    document.querySelectorAll('[data-edition-date]').forEach(function (n) { n.textContent = snap.edition.week_start; });

    var startBtn = $('startBtn');
    if (startBtn) startBtn.addEventListener('click', function () { start(pickCategories(state.snap, ROUNDS)); });
    var peekBtn = $('peekStartBtn');
    if (peekBtn) peekBtn.addEventListener('click', function () { start(pickCategories(state.snap, ROUNDS)); });

    var m = location.search.match(/[?&]g=([^&]+)/);
    if (m && !handleChallenge(decodeURIComponent(m[1]))) {
      history.replaceState(null, '', location.pathname);
    }
    // ?cat=key → start the first round with that category, then 4 random
    var cm = location.search.match(/[?&]cat=([a-z0-9-]+)/i);
    if (cm) {
      var cat = (snap.categories || []).filter(function (c) { return c.key === cm[1]; })[0];
      if (cat && cat.rankings && cat.rankings.length >= OPTIONS) {
        var rest = pickCategories(snap, ROUNDS).filter(function (r) { return r.cat.key !== cat.key; });
        if (rest.length > ROUNDS - 1) rest = rest.slice(0, ROUNDS - 1);
        else if (rest.length < ROUNDS - 1) rest = rest.concat(pickCategories(snap, ROUNDS - 1 - rest.length).filter(function (r) { return r.cat.key !== cat.key; }));
        start([buildRound(cat)].concat(rest));
      }
    }
  }

  document.addEventListener('DOMContentLoaded', function () {
    if (!$('game')) return; // not the home page
    loadSnapshot().then(init).catch(function (err) {
      var hero = $('hero');
      if (hero) {
        var w = document.createElement('p');
        w.className = 'sub';
        w.style.color = 'var(--accent)';
        w.textContent = '데이터를 불러오지 못했어요. 잠시 뒤 새로고침해 주세요. (' + err.message + ')';
        hero.appendChild(w);
      }
    });
  });
})();
