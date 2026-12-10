/*
 * クイズ埋め込み機構 + 学習進捗（localStorage）
 * ---------------------------------------------------------------
 * 本文HTMLに次の素のマークアップがあれば、自動で対話式クイズになります。
 * （ビルド時の <quiz>/<ask>/<opt>/<why> 記法も、最終的にこの形に変換されます）
 *
 *   <section class="quiz" data-quiz>
 *     <p class="q">問題文</p>
 *     <ul class="choices">
 *       <li>誤りの選択肢</li>
 *       <li data-correct>正しい選択肢</li>      ← data-correct が2つ以上 = 複数選択式
 *     </ul>
 *     <div class="explain">解説（回答後に表示）</div>
 *   </section>
 *
 * JavaScript が無効なら、答えと解説がそのまま表示される静的ページとして読めます。
 * 結果はこのブラウザの localStorage にだけ保存され、外部には送信されません。
 */
(function () {
  'use strict';

  var PREFIX = 'ykg:v1:';
  var store = {
    get: function (k) { try { return JSON.parse(localStorage.getItem(PREFIX + k)); } catch (e) { return null; } },
    set: function (k, v) { try { localStorage.setItem(PREFIX + k, JSON.stringify(v)); } catch (e) { /* 保存できなくても動作は続ける */ } },
    del: function (k) { try { localStorage.removeItem(PREFIX + k); } catch (e) {} },
    keys: function () {
      var r = [];
      try { for (var i = 0; i < localStorage.length; i++) { var k = localStorage.key(i); if (k && k.indexOf(PREFIX) === 0) r.push(k); } } catch (e) {}
      return r;
    }
  };

  var page = document.body.getAttribute('data-page') || 'page';
  var LABELS = 'ABCDEFGH';

  // ---------- クイズ ----------
  function initQuiz(root, index) {
    var id = 'q:' + page + ':' + index;
    var items = Array.prototype.slice.call(root.querySelectorAll('.choices > li'));
    var explain = root.querySelector('.explain');
    var correct = items.map(function (li) { return li.hasAttribute('data-correct'); });
    var needed = correct.filter(Boolean).length;
    var multi = needed > 1;

    var list = root.querySelector('.choices');
    var buttons = items.map(function (li, i) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'choice';
      b.setAttribute('aria-pressed', 'false');
      var mark = document.createElement('span');
      mark.className = 'mark';
      mark.textContent = LABELS.charAt(i);
      var text = document.createElement('span');
      text.innerHTML = li.innerHTML;
      b.appendChild(mark); b.appendChild(text);
      li.innerHTML = '';
      li.appendChild(b);
      return b;
    });

    var hint = document.createElement('p');
    hint.className = 'hint';
    hint.textContent = multi ? '正しいものを' + needed + 'つ選んで、「答え合わせ」を押してください。' : '正しいものを1つ選んでください。';
    root.insertBefore(hint, list);

    var actions = document.createElement('div');
    actions.className = 'actions';
    var check = document.createElement('button');
    check.type = 'button'; check.className = 'btn'; check.textContent = '答え合わせ'; check.disabled = true;
    var again = document.createElement('button');
    again.type = 'button'; again.className = 'btn ghost'; again.textContent = 'もう一度'; again.hidden = true;
    if (multi) actions.appendChild(check);
    actions.appendChild(again);
    root.appendChild(actions);

    var result = document.createElement('p');
    result.className = 'result'; result.setAttribute('role', 'status'); result.setAttribute('aria-live', 'polite');
    root.insertBefore(result, explain);
    explain.hidden = true;

    function selected() {
      return buttons.map(function (b, i) { return b.getAttribute('aria-pressed') === 'true' ? i : -1; })
        .filter(function (i) { return i >= 0; });
    }
    function reveal(sel, save) {
      var ok = sel.length === needed && sel.every(function (i) { return correct[i]; });
      buttons.forEach(function (b, i) {
        b.disabled = true;
        b.setAttribute('aria-pressed', sel.indexOf(i) >= 0 ? 'true' : 'false');
        b.classList.remove('correct', 'wrong');
        if (correct[i]) b.classList.add('correct');
        else if (sel.indexOf(i) >= 0) b.classList.add('wrong');
      });
      result.className = 'result ' + (ok ? 'ok' : 'ng');
      result.textContent = ok ? '正解！' : '残念… 正解は ' + correct.map(function (c, i) { return c ? LABELS.charAt(i) : ''; }).join('') + ' です。';
      explain.hidden = false;
      check.disabled = true; again.hidden = false;
      if (save) store.set(id, { r: ok ? 'ok' : 'ng', s: sel });
      refresh();
    }
    function reset() {
      buttons.forEach(function (b) { b.disabled = false; b.setAttribute('aria-pressed', 'false'); b.classList.remove('correct', 'wrong'); });
      result.textContent = ''; result.className = 'result';
      explain.hidden = true; again.hidden = true; check.disabled = true;
      store.del(id);
      refresh();
    }

    buttons.forEach(function (b, i) {
      b.addEventListener('click', function () {
        if (multi) {
          b.setAttribute('aria-pressed', b.getAttribute('aria-pressed') === 'true' ? 'false' : 'true');
          check.disabled = selected().length === 0;
        } else {
          b.setAttribute('aria-pressed', 'true');
          reveal([i], true);
        }
      });
    });
    check.addEventListener('click', function () { reveal(selected(), true); });
    again.addEventListener('click', reset);

    var saved = store.get(id);
    if (saved && saved.s) { saved.s.forEach(function (i) { if (buttons[i]) buttons[i].setAttribute('aria-pressed', 'true'); }); reveal(saved.s, false); }
  }

  // ---------- 進捗 ----------
  function pageStats(slug, total) {
    var ok = 0, answered = 0;
    for (var i = 0; i < total; i++) {
      var v = store.get('q:' + slug + ':' + i);
      if (v) { answered++; if (v.r === 'ok') ok++; }
    }
    return { total: total, answered: answered, ok: ok, read: !!store.get('read:' + slug) };
  }

  function refresh() {
    var links = document.querySelectorAll('.sitenav a[data-slug]');
    Array.prototype.forEach.call(links, function (a) {
      var slug = a.getAttribute('data-slug');
      var total = parseInt(a.getAttribute('data-quizzes'), 10) || 0;
      var s = pageStats(slug, total);
      var badge = a.querySelector('[data-badge]');
      if (!badge) return;
      var parts = [];
      if (s.read) parts.push('✓');
      if (total) parts.push(s.ok + '/' + total);
      badge.textContent = parts.join(' ');
      badge.classList.toggle('done', s.read || (total > 0 && s.ok === total));
    });

    var self = document.querySelector('.sitenav a[data-slug="' + page + '"]');
    var total = self ? (parseInt(self.getAttribute('data-quizzes'), 10) || 0) : 0;
    var pp = document.querySelector('[data-page-progress]');
    if (pp && total) {
      var s2 = pageStats(page, total);
      pp.hidden = false;
      pp.textContent = 'このページのクイズ：' + s2.ok + ' / ' + total + ' 問 正解' + (s2.answered < total ? '（未回答 ' + (total - s2.answered) + '問）' : '');
    }

    var doneBtn = document.querySelector('[data-done]');
    if (doneBtn) {
      doneBtn.hidden = false;
      var read = !!store.get('read:' + page);
      doneBtn.classList.toggle('done', read);
      doneBtn.textContent = read ? '✓ 読み終えました（クリックで取り消し）' : 'このページを読み終えた';
    }
    renderOverall();
  }

  function renderOverall() {
    var box = document.querySelector('[data-overall]');
    var rows = document.querySelectorAll('[data-course-slug]');
    if (!box && !rows.length) return;
    var readCount = 0, readTotal = 0, qOk = 0, qTotal = 0;
    Array.prototype.forEach.call(document.querySelectorAll('.sitenav a[data-slug]'), function (a) {
      var slug = a.getAttribute('data-slug');
      var total = parseInt(a.getAttribute('data-quizzes'), 10) || 0;
      var s = pageStats(slug, total);
      qOk += s.ok; qTotal += total;
      var row = document.querySelector('[data-course-slug="' + slug + '"] .st');
      if (row) {
        var bits = [];
        if (s.read) bits.push('読了');
        if (total) bits.push('クイズ ' + s.ok + '/' + total);
        row.textContent = bits.join('・');
        row.classList.toggle('done', s.read);
      }
      if (document.querySelector('[data-course-slug="' + slug + '"]') && slug !== 'review') { readTotal++; if (s.read) readCount++; }
    });
    if (box) {
      var pct = readTotal ? Math.round(readCount / readTotal * 100) : 0;
      box.querySelector('[data-overall-text]').textContent =
        '読了 ' + readCount + ' / ' + readTotal + ' ページ・クイズ正解 ' + qOk + ' / ' + qTotal + ' 問';
      box.querySelector('.meter span').style.width = pct + '%';
    }
  }

  function init() {
    var quizzes = document.querySelectorAll('.quiz[data-quiz]');
    Array.prototype.forEach.call(quizzes, function (q, i) { initQuiz(q, i); });

    var doneBtn = document.querySelector('[data-done]');
    if (doneBtn) doneBtn.addEventListener('click', function () {
      if (store.get('read:' + page)) store.del('read:' + page); else store.set('read:' + page, 1);
      refresh();
    });

    var reset = document.querySelector('[data-reset-all]');
    if (reset) reset.addEventListener('click', function () {
      if (window.confirm('このブラウザに保存した進捗（読了・クイズ結果）をすべて消します。よろしいですか？')) {
        store.keys().forEach(function (k) { try { localStorage.removeItem(k); } catch (e) {} });
        location.reload();
      }
    });

    // 狭い画面では目次を閉じておく
    var nav = document.querySelector('.sitenav');
    if (nav && window.matchMedia && !window.matchMedia('(min-width: 960px)').matches) nav.removeAttribute('open');

    refresh();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
