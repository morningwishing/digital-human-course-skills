/* 答题抽屉：单选 / 连线；即时反馈；首答计分；对话题可“重听对话”。播完一课显示结果卡。 */
(function () {
  "use strict";
  var I = window.WMI18n, esc = window.WMEsc;
  function T(k, v) { return I.t(k, v); }
  var PAIR_COLORS = ["#E8890C", "#12857A", "#3B5BDB", "#C2255C", "#7048E8", "#2B8A3E"];

  function el(html) { var d = document.createElement("div"); d.innerHTML = html.trim(); return d.firstChild; }
  function hash(s) { var h = 0; for (var i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) | 0; return h; }
  /* 让反馈出现在可见范围里：抽屉内部滚动，或（手机上）页面滚动到刚好看到 */
  function reveal(node) {
    var card = node.closest(".q-card"), r = node.getBoundingClientRect();
    if (card && card.scrollHeight > card.clientHeight + 1) {
      var over = r.bottom - card.getBoundingClientRect().bottom;
      if (over > 0) card.scrollTop += over + 8;
    } else {
      var overP = r.bottom - window.innerHeight;
      if (overP > 0) window.scrollBy(0, overP + 8);
    }
  }

  function Quiz(host, opts) {
    this.host = host;
    this.o = opts;           // { questions, hasReplay, onReplay(i), onAnswer(qid, firstOk), onDone, onSkip, startIndex }
    this.i = opts.startIndex || 0;
    this.wrongOnce = {};
    this.keyHandler = this.onKey.bind(this);
  }

  Quiz.prototype.open = function () {
    this.host.hidden = false;
    this.host.classList.remove("is-result");
    document.addEventListener("keydown", this.keyHandler);
    this.render();
  };
  Quiz.prototype.close = function () {
    this.host.hidden = true;
    this.host.innerHTML = "";
    document.removeEventListener("keydown", this.keyHandler);
    if (this.ro) { this.ro.disconnect(); this.ro = null; }
  };

  Quiz.prototype.stem = function (q) {
    var p = I.pick((q.stem || {}).zh, (q.stem || {}).en);
    return '<h3 class="q-stem" id="quiz-q">' + esc(p[0]) + (p[1] ? "<small>" + esc(p[1]) + "</small>" : "") + "</h3>";
  };
  Quiz.prototype.explain = function (q) {
    var e = q.explain || {}, s = I.pick(e.zh, e.en)[0];
    return s ? "<span>" + esc(s) + "</span>" : "";
  };

  Quiz.prototype.render = function () {
    var q = this.o.questions[this.i], n = this.o.questions.length, last = this.i === n - 1;
    this.nextLabel = esc(T(last ? "continue_lesson" : "next_q")) + " →";
    var body = q.kind === "match" ? this.renderMatch(q) : this.renderChoice(q);
    var replay = this.o.hasReplay ? '<button type="button" class="replay" data-act="replay"><span aria-hidden="true">↺</span> <span class="lab">' +
      esc(T("listen_again")) + "</span></button>" : "<span></span>";
    this.host.innerHTML = "";
    var card = el('<div class="q-card" data-qid="' + esc(q.id) + '">' +
      '<div class="hd"><b>' + esc(T("quiz_head", { i: this.i + 1, n: n })) + '</b><span class="hint">' + esc(T("quiz_hint")) + "</span>" +
      '<button type="button" class="q-skip" data-act="skip" title="' + esc(T("skip_hint")) + '">' + esc(T("skip")) + " ›</button></div>" +
      this.stem(q) + body + '<div class="fb" role="status" hidden></div>' +
      '<div class="dr-ft">' + replay + '<button type="button" class="btn" data-act="next"' + (q.kind === "match" ? "" : " hidden") + ">" +
      (q.kind === "match" ? esc(T("check")) : this.nextLabel) + "</button></div></div>");
    this.host.appendChild(card);
    this.card = card;
    var self = this;
    card.addEventListener("click", function (e) {
      var b = e.target.closest("button");
      if (!b || b.disabled) return;
      if (b.dataset.act === "replay") return self.o.onReplay(self.i);
      if (b.dataset.act === "next") return self.onPrimary();
      if (b.dataset.act === "skip") return self.skip();
      if (b.classList.contains("opt")) return self.choose(b);
      if (b.classList.contains("m-item")) return self.tapMatch(b);
    });
    if (q.kind === "match") {
      this.matchState = { sel: null, pairs: {}, locked: {} };
      this.drawn = {};
      var mbox = card.querySelector(".match");
      mbox.addEventListener("pointermove", function (e) { if (self.matchState.sel) self.drawLines({ x: e.clientX, y: e.clientY }); });
      mbox.addEventListener("pointerleave", function () { self.drawLines(); });
      if (window.ResizeObserver) { this.ro && this.ro.disconnect(); this.ro = new ResizeObserver(function () { self.drawLines(); }); this.ro.observe(mbox); }
      this.paintMatch();
    }
    var first = card.querySelector(".opt, .m-item");
    if (first) first.focus({ preventScroll: true });
  };

  /* ---------- 单选 ---------- */
  Quiz.prototype.renderChoice = function (q) {
    return '<div class="opts">' + q.options.map(function (o) {
      return '<button type="button" class="opt" data-key="' + esc(o.key) + '"><i>' + esc(o.key) + "</i><span>" + esc(I.tr(o.text)) + "</span></button>";
    }).join("") + "</div>";
  };
  Quiz.prototype.choose = function (btn) {
    var q = this.o.questions[this.i], ok = btn.dataset.key === q.answer, fb = this.card.querySelector(".fb");
    if (ok) {
      btn.classList.add("ok");
      this.card.querySelectorAll(".opt").forEach(function (b) { b.disabled = true; });
      fb.className = "fb ok";
      fb.innerHTML = "<b>✓ " + esc(T("correct")) + "</b>" + this.explain(q);
      fb.hidden = false;
      this.o.onAnswer(q.id, !this.wrongOnce[q.id]);
      var nx = this.card.querySelector('[data-act="next"]');
      nx.hidden = false;
      nx.focus({ preventScroll: true });
      reveal(nx);
    } else {
      this.wrongOnce[q.id] = true;
      btn.classList.add("bad");
      btn.disabled = true;
      fb.className = "fb no";
      fb.innerHTML = "<b>" + esc(T("try_again")) + "</b>" + (this.o.hasReplay ? "<span>" + esc(T("tip_listen")) + "</span>" : "");
      fb.hidden = false;
      reveal(fb);
    }
  };

  /* ---------- 连线 ---------- */
  Quiz.prototype.renderMatch = function (q) {
    var rights = q.pairs.map(function (p) { return p.right; }).slice().sort(function (a, b) { return hash(a) - hash(b); });
    var L = q.pairs.map(function (p) {
      return '<button type="button" class="m-item" data-side="L" data-v="' + esc(p.left) + '"><span>' + esc(p.left) + '</span><span class="dot"></span></button>';
    }).join("");
    var R = rights.map(function (r) {
      return '<button type="button" class="m-item" data-side="R" data-v="' + esc(r) + '"><span class="dot"></span><span>' + esc(I.tr(r)) + "</span></button>";
    }).join("");
    return '<div class="match"><svg class="m-lines" aria-hidden="true"></svg><div class="m-col" aria-label="' + esc(T("match_left")) + '">' + L +
      '</div><div class="m-col" aria-label="' + esc(T("match_right")) + '">' + R + "</div></div>";
  };
  Quiz.prototype.tapMatch = function (b) {
    var st = this.matchState, side = b.dataset.side, v = b.dataset.v;
    if (st.locked[side + v]) return;
    var existing = side === "L" ? st.pairs[v] : Object.keys(st.pairs).find(function (k) { return st.pairs[k] === v; });
    if (existing !== undefined && existing !== null && !st.sel) {         // 已配对的再点一次：拆开
      delete st.pairs[side === "L" ? v : existing];
      return this.paintMatch();
    }
    if (!st.sel || st.sel.side === side) {
      st.sel = st.sel && st.sel.v === v && st.sel.side === side ? null : { side: side, v: v };
      return this.paintMatch();
    }
    var left = side === "L" ? v : st.sel.v, right = side === "R" ? v : st.sel.v;
    Object.keys(st.pairs).forEach(function (k) { if (st.pairs[k] === right) delete st.pairs[k]; });
    st.pairs[left] = right;
    st.sel = null;
    this.paintMatch();
  };
  Quiz.prototype.paintMatch = function () {
    var st = this.matchState, card = this.card;
    var lefts = Array.prototype.map.call(card.querySelectorAll('.m-item[data-side="L"]'), function (x) { return x.dataset.v; });
    card.querySelectorAll(".m-item").forEach(function (b) {
      var side = b.dataset.side, v = b.dataset.v;
      var left = side === "L" ? (st.pairs[v] !== undefined ? v : null) : Object.keys(st.pairs).find(function (k) { return st.pairs[k] === v; });
      b.classList.toggle("paired", !!left);
      if (left) b.style.setProperty("--pc", PAIR_COLORS[lefts.indexOf(left) % PAIR_COLORS.length]); else b.style.removeProperty("--pc");
      b.setAttribute("aria-pressed", st.sel && st.sel.side === side && st.sel.v === v ? "true" : "false");
    });
    var nx = card.querySelector('[data-act="next"]');
    if (!nx.dataset.done) nx.disabled = Object.keys(st.pairs).length < lefts.length;
    this.drawLines();
  };
  /* SVG 曲线从左列圆点连到右列圆点；对的变绿、错的变红；选中一项还没连时，虚线跟着鼠标走 */
  Quiz.prototype.drawLines = function (pointer) {
    var card = this.card, st = this.matchState, box = card && card.querySelector(".match");
    if (!box || !st) return;
    var svg = box.querySelector(".m-lines"), R0 = box.getBoundingClientRect();
    svg.setAttribute("width", R0.width); svg.setAttribute("height", R0.height);
    svg.setAttribute("viewBox", "0 0 " + R0.width + " " + R0.height);
    function dot(side, v) {
      var b = box.querySelector('.m-item[data-side="' + side + '"][data-v="' + CSS.escape(v) + '"]');
      if (!b) return null;
      var r = b.querySelector(".dot").getBoundingClientRect();
      return { x: r.left + r.width / 2 - R0.left, y: r.top + r.height / 2 - R0.top, b: b };
    }
    function curve(a, b) {
      var dx = Math.max(24, Math.abs(b.x - a.x) * 0.45), s = b.x >= a.x ? 1 : -1;
      return "M" + a.x + "," + a.y + " C" + (a.x + s * dx) + "," + a.y + " " + (b.x - s * dx) + "," + b.y + " " + b.x + "," + b.y;
    }
    var html = "", seen = this.drawn || {}, now = {};
    Object.keys(st.pairs).forEach(function (l) {
      var a = dot("L", l), b = dot("R", st.pairs[l]);
      if (!a || !b) return;
      var cls = a.b.classList.contains("bad") || b.b.classList.contains("bad") ? " bad" : (a.b.classList.contains("ok") && b.b.classList.contains("ok") ? " ok" : "");
      var key = l + "→" + st.pairs[l]; now[key] = 1;
      if (!seen[key]) cls += " new";
      html += '<path class="m-line' + cls + '" d="' + curve(a, b) + '" style="stroke:' + (a.b.style.getPropertyValue("--pc") || "var(--accent)") + '"/>';
    });
    if (st.sel && pointer) {
      var s = dot(st.sel.side, st.sel.v);
      if (s) html += '<path class="m-rubber" d="' + curve(s, { x: pointer.x - R0.left, y: pointer.y - R0.top }) + '"/>';
    }
    svg.innerHTML = html;
    this.drawn = now;
  };
  Quiz.prototype.checkMatch = function () {
    var q = this.o.questions[this.i], st = this.matchState, card = this.card, self = this, allOk = true;
    q.pairs.forEach(function (p) {
      var got = st.pairs[p.left], ok = got === p.right;
      var lb = card.querySelector('.m-item[data-side="L"][data-v="' + CSS.escape(p.left) + '"]');
      var rb = got ? card.querySelector('.m-item[data-side="R"][data-v="' + CSS.escape(got) + '"]') : null;
      if (ok) { st.locked["L" + p.left] = st.locked["R" + got] = true; lb.classList.add("ok"); rb.classList.add("ok"); }
      else { allOk = false; lb.classList.add("bad"); if (rb) rb.classList.add("bad"); }
    });
    this.drawLines();
    var fb = card.querySelector(".fb"), nx = card.querySelector('[data-act="next"]');
    if (allOk) {
      fb.className = "fb ok"; fb.innerHTML = "<b>✓ " + esc(T("all_matched")) + "</b>" + this.explain(q); fb.hidden = false;
      this.o.onAnswer(q.id, !this.wrongOnce[q.id]);
      nx.innerHTML = this.nextLabel; nx.dataset.done = "1"; nx.disabled = false; nx.focus({ preventScroll: true });
      reveal(nx);
    } else {
      this.wrongOnce[q.id] = true;
      fb.className = "fb no"; fb.innerHTML = "<b>" + esc(T("pairs_wrong")) + "</b>"; fb.hidden = false;
      window.setTimeout(function () {
        q.pairs.forEach(function (p) { if (st.pairs[p.left] !== p.right) delete st.pairs[p.left]; });
        card.querySelectorAll(".m-item.bad").forEach(function (b) { b.classList.remove("bad"); });
        self.paintMatch();
      }, 700);
    }
  };

  Quiz.prototype.skip = function () {
    var q = this.o.questions[this.i];
    if (this.wrongOnce[q.id]) this.o.onAnswer(q.id, false);     // 答错后跳过：记为首次答错，之后再答对不算满分
    if (this.i < this.o.questions.length - 1) { this.i++; return this.render(); }
    this.close();
    (this.o.onSkip || this.o.onDone)();
  };
  Quiz.prototype.onPrimary = function () {
    var q = this.o.questions[this.i], nx = this.card.querySelector('[data-act="next"]');
    if (q.kind === "match" && !nx.dataset.done) return this.checkMatch();
    if (this.i < this.o.questions.length - 1) { this.i++; return this.render(); }
    this.close();
    this.o.onDone();
  };
  Quiz.prototype.onKey = function (e) {
    if (this.host.hidden || e.altKey || e.metaKey || e.ctrlKey) return;
    var n = parseInt(e.key, 10);
    if (n >= 1 && n <= 9) {
      var opts = this.card.querySelectorAll(".opt");
      if (opts[n - 1] && !opts[n - 1].disabled) { e.preventDefault(); this.choose(opts[n - 1]); }
    }
  };
  /* 切换界面语言：重画当前这道题（作答状态保留在题目以外的计分里，题卡本身回到未作答）——只在未作答时重画 */
  Quiz.prototype.relabel = function () {
    if (!this.card || this.host.hidden) return;
    var answered = this.card.querySelector(".fb:not([hidden])") || (this.matchState && Object.keys(this.matchState.pairs).length);
    if (!answered) this.render();
  };

  /* ---------- 课时结果卡 ---------- */
  function result(host, r) {
    result.last = [host, r];
    host.hidden = false;
    host.classList.add("is-result");
    host.innerHTML = "";
    var pct = r.total ? r.correct / r.total : 1;
    var card = el('<div class="result" role="dialog" aria-labelledby="res-h"><div class="rc">' +
      '<div class="ring" style="--p:' + (pct * 100).toFixed(1) + '%"><span>' + r.correct + "/" + r.total + "</span></div>" +
      '<h3 id="res-h">' + esc(T("unit_complete", { n: r.n })) + "</h3>" +
      "<p>" + esc(T(r.correct === r.total ? "result_all" : "result_some", { c: r.correct, m: r.total })) + "</p>" +
      '<div class="acts"><button type="button" class="btn ghost" data-act="again">↺ ' + esc(T("watch_again")) + "</button>" +
      (r.next ? '<button type="button" class="btn" data-act="next">' + esc(T("next_unit")) + " →</button>" :
        '<button type="button" class="btn" data-act="back">' + esc(T("back_course")) + "</button>") + "</div></div></div>");
    host.appendChild(card);
    card.addEventListener("click", function (e) {
      var b = e.target.closest("button");
      if (!b) return;
      var fn = ({ again: r.onAgain, next: r.onNext, back: r.onBack })[b.dataset.act]; if (fn) fn();
    });
    var p = card.querySelector(".btn:not(.ghost)");
    if (p) p.focus({ preventScroll: true });
  }

  window.WMQuiz = Quiz;
  window.WMResult = result;
  window.WMResultRelabel = function () { if (result.last && !result.last[0].hidden && result.last[0].querySelector(".result")) result.apply(null, result.last); };
})();
