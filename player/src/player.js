/* 播放页：视频 + 互动点 + 进度条（章节竖线、互动题菱形）+ 字幕 + 侧栏（章节 / 要点）+ 全屏 + 进度保存。
   互动点数据见 course.js（来自 timeline.json）。 */
(function () {
  "use strict";
  var Store = window.WMStore, esc = window.WMEsc, I = window.WMI18n;
  var $ = function (id) { return document.getElementById(id); };
  var IS_IPHONE = /iPhone|iPod/.test(navigator.userAgent);
  var RATES = [2, 1.5, 1.25, 1, 0.75];   // 倍速菜单从上到下：快 → 慢（菜单向上弹出）
  var CAPS = ["both", "zh", "en", "off"];
  var CK = '<svg class="ck" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>';
  function T(k, v) { return I.t(k, v); }
  function rateTxt(r) { return (r % 1 ? String(r) : r.toFixed(1)) + "×"; }
  function capMode(p) { var z = p.zh !== false, e = p.en !== false; return z && e ? "both" : z ? "zh" : e ? "en" : "off"; }

  function fmt(t) {
    t = Math.max(0, Math.floor(t || 0));
    return Math.floor(t / 60) + ":" + String(t % 60).padStart(2, "0");
  }

  function Player(data, hooks) {
    this.data = data;
    this.hooks = hooks;              // { onBack, onNext(unitId), nextOf(unitId) }
    this.v = $("video");
    this.mode = "idle";              // idle | play | quiz | replay | done
    this.bind();
  }

  Player.prototype.bind = function () {
    var self = this, v = this.v;
    this.mq = window.matchMedia("(max-width: 767px)");
    // 手机：题目抽屉排在视频下方（quiz-slot），不遮挡视频；全屏时一律回到画面上
    var place = function () {
      var col = document.querySelector(".stage-col");
      var fs = !!(document.fullscreenElement || document.webkitFullscreenElement) || col.classList.contains("fs");
      (self.mq.matches && !fs ? $("quiz-slot") : $("stage")).appendChild($("quiz"));
      document.body.classList.toggle("is-fs", fs);
      $("btn-fs").setAttribute("aria-label", T(fs ? "exit_fullscreen" : "fullscreen"));
    };
    this.placeQuiz = place;
    if (this.mq.addEventListener) this.mq.addEventListener("change", place); else this.mq.addListener(place);
    document.addEventListener("fullscreenchange", place);
    document.addEventListener("webkitfullscreenchange", place);
    place();

    $("big-play").addEventListener("click", function () { self.play(); });
    $("btn-play").addEventListener("click", function () { v.paused ? self.play() : v.pause(); });
    // 透明遮罩盖住 <video>：浏览器不弹画中画 / 翻译浮条；点画面 = 播放 / 暂停
    $("v-shield").addEventListener("click", function () { if (!$("quiz").hidden || !$("big-play").hidden) return; v.paused ? self.play() : v.pause(); });
    $("v-shield").addEventListener("contextmenu", function (e) { e.preventDefault(); });
    $("btn-fs").addEventListener("click", function () { self.toggleFs(); });
    this.bindMenus();
    this.bindVolume();
    this.bindUi();
    $("tab-chap").addEventListener("click", function () { self.tab("chap"); });
    $("tab-keys").addEventListener("click", function () { self.tab("keys"); });

    v.addEventListener("play", function () {
      document.body.classList.add("is-playing"); $("big-play").hidden = true;
      $("btn-play").setAttribute("aria-label", T("pause")); self.showUi();
      if (!self.counted) { self.counted = true; self.prog.views = (self.prog.views || 0) + 1; self.save(); }
      self.flushPending();
    });
    v.addEventListener("pause", function () { document.body.classList.remove("is-playing"); $("btn-play").setAttribute("aria-label", T("play")); self.showUi(); self.save(); });
    v.addEventListener("progress", function () { self.paintBuf(); });
    v.addEventListener("timeupdate", function () { self.tick(v.currentTime); });
    v.addEventListener("seeking", function () { self.seekingFlag = true; });
    v.addEventListener("seeked", function () { self.onSeeked(); });
    v.addEventListener("ended", function () { self.onEnded(); });
    v.addEventListener("error", function () { self.showError(); });
    v.addEventListener("loadedmetadata", function () { self.onMeta(); });
    // 逐帧回调（Chrome / Safari 15.4+）；不支持时只靠 timeupdate
    var frame = function (now, meta) { self.tick(meta.mediaTime); v.requestVideoFrameCallback(frame); };
    if (v.requestVideoFrameCallback) v.requestVideoFrameCallback(frame);

    this.bindSeek();
    document.addEventListener("keydown", function (e) { self.onKey(e); });
  };

  Player.prototype.tab = function (which) {
    $("tab-chap").setAttribute("aria-selected", which === "chap" ? "true" : "false");
    $("tab-keys").setAttribute("aria-selected", which === "keys" ? "true" : "false");
    $("chapters").hidden = which !== "chap";
    $("keys").hidden = which !== "keys";
  };

  /* ---------------- 载入课时 ---------------- */
  Player.prototype.load = function (id) {
    var u = this.data.units[id], v = this.v;
    this.u = u;
    this.useProg(id);
    this.pending = [];
    this.passDone = {};            // 本次播放中已答过的互动点（只用于“往前拖补弹”去重）
    this.mode = "idle";
    this.lastT = 0;
    this.counted = false;
    this.quiz && this.quiz.close();
    $("stage-msg").hidden = true;
    $("toast").hidden = true;
    $("quiz").hidden = true;
    $("big-play").hidden = false;
    this.caps = new window.WMCaptions(u.captions, $("cap"), this.data.course.cast);
    this.caps.reset();
    $("cap").innerHTML = "";
    var pt = this.prog.t || 0;
    this.resumeT = pt > 5 && !this.prog.completed && pt < u.duration - 5 ? pt : 0;
    this.bpLabel();
    $("seek-buf").style.width = "0";
    var src = this.srcFor(u);
    this.srcLang = src.lang;
    v.poster = src.poster || "";
    v.src = src.video;
    v.load();
    this.relabel();
    this.applyPrefs();
    this.paint(0);
  };

  /* 当前语言有单独成片（如第 6 课英文版）就用它，否则用中文原版 */
  Player.prototype.srcFor = function (u) {
    var L = I.lang(), x = u.videos && u.videos[L];
    return x ? { lang: L, video: x.video, poster: x.poster || u.poster } : { lang: "zh", video: u.video, poster: u.poster };
  };
  /* 切换语言后换片：同一时间轴，接着原位置继续 */
  Player.prototype.swapSource = function () {
    var src = this.srcFor(this.u), v = this.v;
    if (src.lang === this.srcLang) return;
    this.srcLang = src.lang;
    this.swap = { t: v.currentTime, play: !v.paused || !!this.playing };
    v.pause();
    v.poster = src.poster || "";
    v.src = src.video;
    v.load();
  };

  Player.prototype.onMeta = function () {
    if (this.swap) {
      var sw = this.swap; this.swap = null;
      this.v.currentTime = sw.t;
      if (sw.play) { var pr = this.v.play(); if (pr && pr.catch) pr.catch(function () { /* 换片过程中被打断：忽略 */ }); }
      return;
    }
    var t = this.prog.t || 0;
    if (t > 5 && !this.prog.completed && t < this.u.duration - 5) {
      this.v.currentTime = t;
      this.lastT = t;
      var self = this;            // 之前跳过且未答的互动点：开始播放时补弹
      this.pending = this.u.anchors.filter(function (a) { return !self.done[a.code] && a.time <= t; });
      this.toast(T("resumed_at", { t: fmt(t) }), T("start_over"), function () { self.restart(); });
    }
  };

  Player.prototype.restart = function () {
    this.prog = { t: 0, anchors: {}, first: {}, completed: !!this.prog.completed, score: this.prog.score,
                  views: this.prog.views || 0, completions: this.prog.completions || 0 };
    this.done = this.prog.anchors; this.first = this.prog.first; this.pending = []; this.passDone = {};
    this.save();
    this.lastT = 0;
    this.v.currentTime = 0;
    $("toast").hidden = true;
    this.buildSeek(); this.buildChapters();
  };

  /* ---------------- 播放与互动点 ---------------- */
  Player.prototype.play = function () {
    if (this.mode === "quiz") return;
    if (this.mode === "idle" || this.mode === "done") this.mode = "play";
    this.fadeIn();
    var p = this.v.play();
    if (p && p.catch) p.catch(function () { $("big-play").hidden = false; });
    this.v.playbackRate = Store.prefs().rate || 1;
  };

  /* 声音过渡：停点前 0.45 秒渐弱，出题时一声轻提示音，继续播放时 0.35 秒渐强 */
  Player.prototype.nextStop = function (t) {
    var best = Infinity;
    this.u.anchors.forEach(function (a) { if (a.time > t && a.time < best) best = a.time; });
    return best;
  };
  Player.prototype.duck = function (t) {
    if (this.v.muted) return;
    var lead = 0.45 * (this.v.playbackRate || 1), left = this.nextStop(t) - t;
    if (this.fadeTimer && left > lead) return;
    this.v.volume = (left < lead ? Math.max(0, left / lead) : 1) * this.vol();
  };
  Player.prototype.fadeIn = function () {
    var v = this.v, self = this, t0 = performance.now();
    clearInterval(this.fadeTimer);
    var to = this.vol();
    if (v.muted || Math.abs(v.volume - to) < 0.01) { v.volume = to; this.fadeTimer = null; return; }
    var from = v.volume;
    this.fadeTimer = setInterval(function () {
      var k = Math.min(1, (performance.now() - t0) / 350);
      v.volume = from + (to - from) * k;
      if (k >= 1) { clearInterval(self.fadeTimer); self.fadeTimer = null; }
    }, 30);
  };
  Player.prototype.chime = function () {
    if (this.v.muted) return;
    try {
      var ctx = this.actx = this.actx || new (window.AudioContext || window.webkitAudioContext)(), t = ctx.currentTime;
      [[659.3, 0], [987.8, .09]].forEach(function (n) {
        var o = ctx.createOscillator(), g = ctx.createGain();
        o.type = "sine"; o.frequency.value = n[0];
        g.gain.setValueAtTime(0.0001, t + n[1]); g.gain.exponentialRampToValueAtTime(.12, t + n[1] + .03);
        g.gain.exponentialRampToValueAtTime(0.0001, t + n[1] + .45);
        o.connect(g); g.connect(ctx.destination); o.start(t + n[1]); o.stop(t + n[1] + .5);
      });
    } catch (e) { /* 无声也不影响 */ }
  };

  Player.prototype.tick = function (t) {
    if (!this.u) return;
    this.paint(t);
    this.caps && this.caps.update(t);
    if (this.mode === "replay") {
      if (t >= this.replay.end - 0.05) this.endReplay();
      return;
    }
    if (this.mode !== "play" || this.seekingFlag || this.scrubbing) return;
    this.duck(t);
    var last = this.lastT;
    var hit = this.u.anchors.find(function (a) { return last < a.time && t >= a.time; });   // 每次经过互动点都要做
    this.lastT = Math.max(this.lastT, t);
    if (hit) this.trigger(hit, false);
    if (t - (this.savedAt || 0) > 4) this.save();
  };

  Player.prototype.trigger = function (a, fromSkip) {
    var self = this, v = this.v;
    v.pause();
    if (!v.muted) v.volume = 0;
    this.chime();
    this.mode = "quiz";
    this.curAnchor = a;
    this.returnTo = fromSkip ? v.currentTime : a.pause;
    if (!fromSkip) { v.currentTime = a.pause; this.lastT = a.pause; }
    $("big-play").hidden = true;
    var after = function (done) {
      return function () {
        if (done) self.done[a.code] = true;
        self.passDone[a.code] = true;
        self.save(); self.buildSeek(); self.buildChapters();
        self.mode = "play";
        self.lastT = Math.max(self.lastT, v.currentTime);
        if (self.pending.length) return self.flushPending();
        if (v.ended || v.currentTime >= self.u.duration - 0.3) return self.onEnded();
        self.play();
      };
    };
    this.quiz = new window.WMQuiz($("quiz"), {
      questions: a.questions.map(function (id) { return self.data.questions[id]; }), hasReplay: !!a.replay,
      onReplay: function (i) { self.startReplay(a, i); },
      onAnswer: function (qid, firstOk) { if (!(qid in self.first)) self.first[qid] = firstOk; self.save(); },
      onSkip: after(false),        // 跳过：不计分、互动点不记为完成
      onDone: after(true)
    });
    this.quiz.open();
    this.buildChapters();
  };

  Player.prototype.startReplay = function (a, qIndex) {
    this.quiz.close();
    this.mode = "replay";
    this.replay = { start: a.replay[0], end: a.replay[1], q: qIndex };
    this.v.currentTime = a.replay[0];
    this.toast(T("replaying"), T("back_question"), this.endReplay.bind(this));
    this.fadeIn();
    this.v.play();
  };

  Player.prototype.endReplay = function () {
    if (this.mode !== "replay") return;
    var keep = this.quiz;
    this.v.pause();
    $("toast").hidden = true;
    this.v.currentTime = this.returnTo;
    this.mode = "quiz";
    this.quiz = new window.WMQuiz($("quiz"), Object.assign({}, keep.o, { startIndex: this.replay.q }));
    this.quiz.wrongOnce = keep.wrongOnce;
    this.quiz.open();
  };

  Player.prototype.onSeeked = function () {
    var t = this.v.currentTime;
    this.seekingFlag = false;
    this.paint(t);
    this.caps.update(t);
    if (this.mode === "replay" || this.mode === "quiz" || this.scrubbing) return;   // 拖动中不结算，松手时统一处理
    var free = this.freeNav; this.freeNav = false;
    this.settleJump(this.lastT, t, free);
  };

  /* 一次跳转的结算：往回跳清掉之后的待补弹；往前跳把 (from, to] 之间跳过且本轮没答过的互动点记下来补弹 */
  Player.prototype.settleJump = function (from, to, free) {
    var self = this;
    if (to < from) this.pending = this.pending.filter(function (a) { return a.time <= to; });
    if (to > from && !free) {
      this.u.anchors.forEach(function (a) {
        if (!self.passDone[a.code] && a.time > from && a.time <= to && self.pending.indexOf(a) < 0) self.pending.push(a);
      });
    }
    this.lastT = to;
    this.savedAt = Math.min(this.savedAt || 0, to);          // 往回跳后也按 4 秒节奏继续保存进度
    if (!this.v.paused) this.flushPending();
  };

  Player.prototype.flushPending = function () {
    if (this.mode === "quiz" || this.mode === "replay" || !this.pending.length) return;
    this.trigger(this.pending.shift(), true);
  };

  Player.prototype.onEnded = function () {
    var self = this;
    if (this.pending.length) { this.mode = "play"; return this.flushPending(); }
    this.mode = "done";
    var qids = [];
    this.u.anchors.forEach(function (a) { qids = qids.concat(a.questions); });
    var correct = qids.filter(function (q) { return self.first[q] === true; }).length;
    var allDone = this.u.anchors.every(function (a) { return self.done[a.code]; });
    this.prog.completed = this.prog.completed || allDone;
    if (allDone) {
      if (!this.prog.score || correct >= this.prog.score[0]) this.prog.score = [correct, qids.length];
      this.prog.completions = (this.prog.completions || 0) + 1;
    }
    this.prog.t = 0;
    this.save(true);
    var next = this.hooks.nextOf(this.u.id);
    this.resultArgs = {
      n: this.u.lesson, correct: correct, total: qids.length, next: next ? next.id : null,
      onAgain: function () { $("quiz").hidden = true; self.restart(); self.play(); },
      onNext: function () { self.hooks.onNext(next.id); },
      onBack: function () { self.hooks.onBack(); }
    };
    window.WMResult($("quiz"), this.resultArgs);
  };

  /* ---------------- 进度条：章节竖线 + 互动题菱形（实心已答，空心未答） ---------------- */
  Player.prototype.buildSeek = function () {
    var u = this.u, D = u.duration, self = this;
    var marks = u.modules.map(function (m, k) {
      if (k === 0) return "";
      var p = I.pick(m.title, m.title_en)[0];
      return '<span class="cmark" data-k="' + k + '" style="left:' + (100 * m.start / D).toFixed(3) + '%" title="' + esc(p) + '"></span>';
    }).join("");
    $("seek-ticks").innerHTML = marks + u.anchors.map(function (a, k) {
      return '<span class="tick' + (self.done[a.code] ? " done" : "") + '" data-a="' + k + '" style="left:' + (100 * a.time / D).toFixed(3) + '%" title="' +
        esc(T("checkpoint") + " · " + fmt(a.time) + " · " + T("questions_n", { n: a.questions.length })) + '"></span>';
    }).join("");
    $("seek").setAttribute("aria-valuemax", Math.round(D));
  };

  Player.prototype.paint = function (t) {
    var u = this.u;
    if (!u) return;
    var D = u.duration || 1, f = Math.min(1, t / D);
    $("seek-fill").style.width = (f * 100).toFixed(2) + "%";
    $("seek-thumb").style.left = (f * 100).toFixed(3) + "%";
    $("seek").setAttribute("aria-valuenow", Math.round(t));
    $("seek").setAttribute("aria-valuetext", fmt(t) + " / " + fmt(D));
    $("time").textContent = fmt(t) + " / " + fmt(D);
    var cur = u.modules.findIndex(function (m) { return t >= m.start && t < m.end; });
    var self = this, steps = document.querySelectorAll("#chapters .step:not(.goal)");
    steps.forEach(function (li, k) {                         // 进度线：学过的段填满，正在学的段按时间填一部分
      var m = u.modules[k], f = t >= m.end ? 1 : t <= m.start ? 0 : (t - m.start) / (m.end - m.start);
      li.style.setProperty("--p", (f * 100).toFixed(1) + "%");
    });
    if (cur !== this.curMod) {
      this.curMod = cur;
      $("chap-now").textContent = cur >= 0 ? I.pick(u.modules[cur].title, u.modules[cur].title_en)[0] : "";
      steps.forEach(function (li, k) {
        var past = t >= u.modules[k].end - 0.05;
        li.classList.toggle("past", past);
        li.classList.toggle("cur", k === cur);
        li.querySelector(".chap").setAttribute("aria-current", k === cur ? "true" : "false");
      });
      var nd = u.anchors.filter(function (a) { return self.done[a.code]; }).length, ps = $("path-sum");
      if (ps) ps.textContent = T("path_sum", { a: Math.max(0, cur) + (cur >= 0 ? 1 : 0), b: u.modules.length, c: nd, d: u.anchors.length });
    }
  };

  Player.prototype.bindSeek = function () {
    var self = this, s = $("seek");
    function at(e) {
      var r = s.getBoundingClientRect();
      return Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * self.u.duration;
    }
    s.addEventListener("pointerdown", function (e) {
      var tk = e.target.closest(".tick");
      if (tk) { e.preventDefault(); return self.goAnchor(self.u.anchors[+tk.dataset.a]); }   // 点菱形：直接去做这道题
      if (self.mode === "quiz") self.leaveQuiz();
      s.setPointerCapture(e.pointerId);
      self.scrubbing = true;
      self.scrubFrom = self.lastT;           // 拖动起点：松手时一次性结算 (起点, 终点] 之间跳过的互动点
      self.seekTo(at(e));
    });
    s.addEventListener("pointermove", function (e) { if (self.scrubbing) self.seekTo(at(e)); self.seekTip(at(e), e.target.closest(".tick")); });
    s.addEventListener("pointerleave", function () { if (!self.scrubbing) $("seek-tip").hidden = true; });
    var end = function () {
      if (!self.scrubbing) return;
      self.scrubbing = false;
      $("seek-tip").hidden = true;
      self.settleJump(self.scrubFrom, self.v.currentTime, false);
    };
    s.addEventListener("pointerup", end);
    s.addEventListener("pointercancel", end);
    s.addEventListener("keydown", function (e) {
      var d = { ArrowLeft: -5, ArrowRight: 5, PageDown: -30, PageUp: 30 }[e.key];
      if (d) { e.preventDefault(); self.seekTo(self.v.currentTime + d); }
      if (e.key === "Home") { e.preventDefault(); self.seekTo(0); }
      if (e.key === "End") { e.preventDefault(); self.seekTo(self.u.duration - 1); }
    });
  };

  /* 答题中主动跳转（章节、进度条）：关掉题目，这道题不算做过——往回看会再弹，往前跳不强制补弹 */
  Player.prototype.leaveQuiz = function () {
    if (this.mode !== "quiz") return;
    this.quiz && this.quiz.close();
    $("quiz").hidden = true;
    $("big-play").hidden = !this.v.paused;
    this.mode = "play";
    this.buildChapters();
  };

  Player.prototype.seekTo = function (t) {
    if (this.mode === "quiz") this.leaveQuiz();
    if (this.mode === "replay") { this.mode = "play"; $("toast").hidden = true; }
    if (this.mode === "idle" || this.mode === "done") { this.mode = "play"; $("quiz").hidden = true; }
    this.v.currentTime = Math.max(0, Math.min(this.u.duration - 0.2, t));
    this.paint(this.v.currentTime);
  };

  /* ---------------- 侧栏：章节 + 要点 ---------------- */
  Player.prototype.buildChapters = function () {
    var u = this.u, self = this;
    var CK = '<svg class="ck" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>';
    var nq = u.anchors.reduce(function (n, a) { return n + a.questions.length; }, 0);
    var steps = u.modules.map(function (m, k) {
      var as = u.anchors.filter(function (a) { return a.time >= m.start && a.time < m.end; });
      var cps = as.map(function (a) {
        var i = u.anchors.indexOf(a), done = !!self.done[a.code], on = self.mode === "quiz" && self.curAnchor === a;
        return '<button type="button" class="cp' + (done ? " done" : "") + (on ? " on" : "") + '" data-a="' + i + '"><i class="dm" aria-hidden="true"></i><span>' +
          esc(T("checkpoint")) + " · " + esc(T("questions_n", { n: a.questions.length })) + "</span>" + (done ? "<em>" + esc(T("cp_done")) + "</em>" : "") + "</button>";
      }).join("");
      return '<li class="step"><button type="button" class="chap" data-k="' + k + '"><span class="node" aria-hidden="true"><b>' + String(k + 1).padStart(2, "0") + "</b>" + CK + "</span>" +
        '<span class="bd"><b>' + esc(I.pick(m.title, m.title_en)[0]) + "</b></span></button>" + cps + "</li>";
    }).join("");
    $("chapters").innerHTML = steps +
      '<li class="step goal' + (this.mode === "done" ? " past" : "") + '"><div class="chap"><span class="node" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M6 21V4M6 4h11l-2.5 4L17 12H6" /></svg></span>' +
      '<span class="bd"><b>' + esc(T("path_goal")) + "</b></span></div></li>";
    $("chapters").querySelectorAll(".chap[data-k]").forEach(function (b) {
      b.addEventListener("click", function () {
        self.freeNav = true;                               // 点环节是主动跳转：不补弹中间跳过的题
        self.seekTo(u.modules[+b.dataset.k].start + 0.05);
        if (self.v.paused) self.play();
      });
    });
    $("chapters").querySelectorAll(".cp").forEach(function (b) {
      b.addEventListener("click", function () { self.goAnchor(u.anchors[+b.dataset.a]); });   // 点练习关卡：直接去做这道题
    });
    $("keys").querySelector("ul").innerHTML = u.recap.map(function (r) {
      var p = I.pick(r.zh, r.en);
      return "<li>" + esc(p[0]) + (p[1] ? "<small>" + esc(p[1]) + "</small>" : "") + "</li>";
    }).join("");
    this.curMod = null;
    if (this.v) this.paint(this.v.currentTime || 0);
  };

  /* 直接去做某个互动点的题：跳到定格帧并弹题；做完从这里接着播放 */
  Player.prototype.goAnchor = function (a) {
    if (!a) return;
    if (this.mode === "quiz" && this.curAnchor === a && !$("quiz").hidden) return;
    if (this.mode === "quiz") this.leaveQuiz();
    if (this.mode === "replay") $("toast").hidden = true;
    this.mode = "play";
    this.pending = this.pending.filter(function (p) { return p !== a; });
    this.trigger(a, false);
  };

  /* ---------------- 偏好、保存 ---------------- */
  Player.prototype.applyPrefs = function () {
    var p = Store.prefs(), mode = capMode(p), r = p.rate || 1, eff = this.vol();
    ["zh", "en"].forEach(function (k) { document.body.classList.toggle("hide-" + k, p[k] === false); });
    $("btn-cc").classList.toggle("on", mode !== "off");
    $("btn-speed").textContent = r === 1 ? T("speed") : rateTxt(r);
    $("btn-speed").classList.toggle("on", r !== 1);
    this.v.playbackRate = r;
    this.v.muted = eff === 0;
    if (!this.fadeTimer && this.mode !== "quiz") this.v.volume = eff;
    var mb = $("btn-mute"), n = Math.round(eff * 100);
    mb.classList.toggle("muted", eff === 0);
    mb.classList.toggle("low", eff > 0 && eff < 0.5);
    mb.setAttribute("aria-label", T(eff === 0 ? "unmute" : "mute"));
    $("vol-n").textContent = n;
    $("vol-fill").style.height = n + "%";
    $("vol-thumb").style.bottom = "calc((100% - 12px) * " + (n / 100) + ")";
    $("vol-slider").setAttribute("aria-valuenow", n);
    $("vol-slider").setAttribute("aria-valuetext", T("volume_n", { n: n }));
    this.buildMenus();
  };
  Player.prototype.vol = function () { var p = Store.prefs(); return p.muted ? 0 : (p.vol == null ? 1 : p.vol); };
  Player.prototype.setVol = function (x, show) {
    var p = Store.prefs();
    p.vol = Math.max(0, Math.min(1, Math.round(x * 100) / 100));
    p.muted = p.vol === 0;
    Store.setPrefs(p);
    this.applyPrefs();
    if (show) this.osd(T("volume_n", { n: Math.round(p.vol * 100) }));
  };

  /* ---------------- 字幕 / 倍速菜单：点按钮向上弹出，竖排选项、当前项打勾；↑↓ 选择、回车确认、Esc 关闭 ---------------- */
  Player.prototype.buildMenus = function () {
    var p = Store.prefs(), mode = capMode(p), r = p.rate || 1;
    var item = function (attr, val, on, label) {
      return '<button type="button" class="mi" role="menuitemradio" ' + attr + '="' + val + '" aria-checked="' + (on ? "true" : "false") + '" tabindex="-1"><span>' + label + "</span>" + CK + "</button>";
    };
    $("m-cc").innerHTML = '<p class="mh">' + esc(T("cap_h")) + "</p>" + CAPS.map(function (k) { return item("data-cap", k, k === mode, esc(T("cap_" + k))); }).join("");
    $("m-speed").innerHTML = '<p class="mh">' + esc(T("speed_h")) + "</p>" + RATES.map(function (x) {
      return item("data-rate", x, x === r, rateTxt(x) + (x === 1 ? " <small>" + esc(T("speed_normal")) + "</small>" : ""));
    }).join("");
  };
  Player.prototype.bindMenus = function () {
    var self = this;
    document.querySelectorAll(".mw").forEach(function (w) {
      var btn = w.querySelector(".ctl"), m = w.querySelector(".menu");
      btn.addEventListener("click", function (e) { e.stopPropagation(); self.menu(m.hidden ? w.dataset.menu : null); });
      btn.addEventListener("keydown", function (e) {
        if ((e.key === "ArrowUp" || e.key === "ArrowDown") && m.hidden) { e.preventDefault(); e.stopPropagation(); self.menu(w.dataset.menu); }
      });
      m.addEventListener("click", function (e) {
        var it = e.target.closest(".mi"), p = Store.prefs();
        if (!it) return;
        e.stopPropagation();
        if (it.dataset.cap) { var k = it.dataset.cap; p.zh = k === "both" || k === "zh"; p.en = k === "both" || k === "en"; }
        if (it.dataset.rate) p.rate = +it.dataset.rate;
        Store.setPrefs(p);
        self.menu(null);
        self.applyPrefs();
        btn.focus();
        if (it.dataset.rate) self.osd(rateTxt(p.rate));
      });
      m.addEventListener("keydown", function (e) {
        var its = [].slice.call(m.querySelectorAll(".mi")), i = its.indexOf(document.activeElement), n = its.length;
        var go = { ArrowDown: i + 1, ArrowUp: i - 1, Home: 0, End: n - 1 }[e.key];
        if (go != null) { e.preventDefault(); e.stopPropagation(); its[(go + n) % n].focus(); }
        else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); self.menu(null); btn.focus(); }
        else if (e.key === "Tab") { self.menu(null); }
      });
    });
    document.addEventListener("click", function (e) { if (self.openMenu && !e.target.closest(".mw")) self.menu(null); });
  };
  Player.prototype.menu = function (which) {
    this.openMenu = which;
    document.querySelectorAll(".mw").forEach(function (w) {
      var on = w.dataset.menu === which, m = w.querySelector(".menu");
      m.hidden = !on;
      w.querySelector(".ctl").setAttribute("aria-expanded", on ? "true" : "false");
      if (on) { var c = m.querySelector('[aria-checked="true"]') || m.querySelector(".mi"); if (c) c.focus(); }
    });
    this.showUi();
  };

  /* ---------------- 音量：悬停弹出竖向滑杆（拖动、滚轮、↑↓ 键），点喇叭静音 ---------------- */
  Player.prototype.bindVolume = function () {
    var self = this, vs = $("vol-slider"), box = $("vol");
    $("btn-mute").addEventListener("click", function () {
      var p = Store.prefs();
      if (self.vol() === 0) { p.muted = false; if (!p.vol) p.vol = 0.6; } else p.muted = true;
      Store.setPrefs(p);
      self.applyPrefs();
    });
    var at = function (e) { var r = vs.querySelector(".vt").getBoundingClientRect(); return 1 - (e.clientY - r.top) / r.height; };
    vs.addEventListener("pointerdown", function (e) { e.preventDefault(); vs.setPointerCapture(e.pointerId); self.volDrag = true; box.classList.add("open"); self.setVol(at(e)); });
    vs.addEventListener("pointermove", function (e) { if (self.volDrag) self.setVol(at(e)); });
    var end = function () { self.volDrag = false; box.classList.remove("open"); };
    vs.addEventListener("pointerup", end);
    vs.addEventListener("pointercancel", end);
    vs.addEventListener("keydown", function (e) {
      var d = { ArrowUp: 0.05, ArrowRight: 0.05, ArrowDown: -0.05, ArrowLeft: -0.05, PageUp: 0.2, PageDown: -0.2 }[e.key];
      if (d) { e.preventDefault(); e.stopPropagation(); self.setVol(self.vol() + d); }
    });
    box.addEventListener("wheel", function (e) { e.preventDefault(); self.setVol(self.vol() + (e.deltaY < 0 ? 0.05 : -0.05)); self.showUi(); }, { passive: false });
  };

  /* ---------------- 控制层显隐：播放中鼠标静止 2.5 秒隐藏；暂停、菜单打开、拖动、鼠标停在控制层上时常显 ---------------- */
  Player.prototype.bindUi = function () {
    var self = this, st = $("stage"), ui = $("ui");
    ["pointermove", "pointerdown"].forEach(function (k) { st.addEventListener(k, function () { self.showUi(); }); });
    st.addEventListener("mouseleave", function () {
      if (self.v.paused || self.openMenu || self.volDrag || self.scrubbing) return;
      clearTimeout(self.uiTimer);
      st.classList.remove("ui-on");
    });
    ui.addEventListener("mouseenter", function () { self.overUi = true; });
    ui.addEventListener("mouseleave", function () { self.overUi = false; });
    ui.addEventListener("focusin", function () { self.showUi(); });
    st.classList.add("ui-on");
  };
  Player.prototype.showUi = function () {
    var self = this, st = $("stage");
    st.classList.add("ui-on");
    clearTimeout(this.uiTimer);
    this.uiTimer = setTimeout(function () {
      if (self.v.paused || self.openMenu || self.volDrag || self.scrubbing || self.overUi) return self.showUi();
      st.classList.remove("ui-on");
      $("seek-tip").hidden = true;
    }, 2500);
  };
  Player.prototype.osd = function (txt) {
    var o = $("osd");
    o.textContent = txt;
    o.hidden = false;
    o.classList.remove("go"); void o.offsetWidth; o.classList.add("go");
    clearTimeout(this.osdTimer);
    this.osdTimer = setTimeout(function () { o.hidden = true; }, 900);
  };
  Player.prototype.bpLabel = function () {
    if (!this.u) return;
    $("bp-lab").textContent = this.resumeT ? T("bp_resume", { t: fmt(this.resumeT) }) : "";   // 只在“从上次位置继续”时提示
  };
  Player.prototype.paintBuf = function () {
    var b = this.v.buffered, D = (this.u && this.u.duration) || 1;
    if (b && b.length) $("seek-buf").style.width = Math.min(100, 100 * b.end(b.length - 1) / D).toFixed(2) + "%";
  };
  Player.prototype.seekTip = function (t, tick) {
    var u = this.u, tip = $("seek-tip"), s = $("seek");
    if (!u) return;
    var a = tick ? u.anchors[+tick.dataset.a] : null, at = a ? a.time : t;
    var m = u.modules.filter(function (x) { return at >= x.start; }).pop();
    tip.querySelector("b").textContent = fmt(at);
    tip.querySelector("span").textContent = a ? T("checkpoint") + " · " + T("questions_n", { n: a.questions.length }) : (m ? I.pick(m.title, m.title_en)[0] : "");
    tip.hidden = false;
    var w = s.clientWidth, tw = tip.offsetWidth;
    tip.style.left = Math.max(tw / 2, Math.min(w - tw / 2, w * at / u.duration)) + "px";
  };
  Player.prototype.setRate = function (r) { var p = Store.prefs(); p.rate = r; Store.setPrefs(p); this.applyPrefs(); };

  Player.prototype.useProg = function (id) {
    this.prog = Store.unit(id);
    if (this.prog.completed && !(this.prog.t > 5)) { this.prog.anchors = {}; this.prog.first = {}; }   // 学完后重新学：题目全部重做
    this.done = this.prog.anchors || {};
    this.first = this.prog.first || {};
  };
  Player.prototype.save = function (force) {
    if (!this.u) return;
    if (this.mode !== "done" || force) this.prog.t = this.mode === "done" ? 0 : this.v.currentTime;
    this.prog.anchors = this.done;
    this.prog.first = this.first;
    this.savedAt = this.v.currentTime;
    Store.saveUnit(this.u.id, this.prog);
  };

  /* ---------------- 全屏 ---------------- */
  Player.prototype.toggleFs = function () {
    var col = document.querySelector(".stage-col"), self = this;
    if (!IS_IPHONE && col.requestFullscreen) {
      if (document.fullscreenElement) document.exitFullscreen(); else col.requestFullscreen().catch(function () { col.classList.toggle("fs"); self.placeQuiz(); });
    } else {
      col.classList.toggle("fs");   // iPhone 不支持元素全屏：用伪全屏
    }
    this.placeQuiz();
  };

  /* ---------------- 提示与错误 ---------------- */
  Player.prototype.toast = function (msg, action, fn) {
    var t = $("toast"), self = this;
    t.innerHTML = "<span>" + esc(msg) + "</span>" + (action ? '<button type="button">' + esc(action) + "</button>" : "");
    t.hidden = false;
    if (action) t.querySelector("button").onclick = fn;
    clearTimeout(this.toastTimer);
    this.toastTimer = setTimeout(function () { if (self.mode !== "replay") t.hidden = true; }, 7000);
  };

  /* 切换界面语言：只重绘文字，不打断播放和答题 */
  Player.prototype.relabel = function () {
    if (!this.u) return;
    var p = I.pick(this.u.title, this.u.title_en), c = this.data.course;
    $("unit-title").textContent = T("lesson_n", { n: this.u.lesson }) + " · " + p[0];
    $("crumb-course").textContent = I.pick(c.title, c.title_en)[0];
    $("top-unit").textContent = T("lesson_n", { n: this.u.lesson });
    document.title = T("lesson_n", { n: this.u.lesson }) + " · " + p[0];
    this.buildSeek();
    this.buildChapters();
    this.bpLabel();
    this.applyPrefs();
    this.swapSource();
    $("btn-play").setAttribute("aria-label", T(this.v.paused ? "play" : "pause"));
    if (this.caps) { this.caps.reset(); this.caps.update(this.v.currentTime); }
    if (this.mode === "quiz" && this.quiz) this.quiz.relabel();
    if (this.mode === "done") window.WMResultRelabel();
    if (!$("toast").hidden && this.mode === "replay") this.toast(T("replaying"), T("back_question"), this.endReplay.bind(this));
  };

  Player.prototype.stop = function () {
    this.v.pause();
    if (this.mode === "quiz") this.leaveQuiz();
    this.save();
  };

  Player.prototype.showError = function () {
    var m = $("stage-msg"), self = this;
    m.innerHTML = '<div class="box"><h3>' + esc(T("video_error")) + "</h3><p><b>" + esc(this.u.video) + "</b></p><p>" + esc(T("video_error_hint")) + "</p>" +
      '<button type="button" class="btn">' + esc(T("retry")) + "</button></div>";
    m.hidden = false;
    m.querySelector("button").onclick = function () { m.hidden = true; self.v.load(); };
  };

  Player.prototype.onKey = function (e) {
    if ($("view-player").hidden || e.target.closest("input,textarea,.pop") || this.mode === "quiz") return;
    if (this.openMenu && e.key === "Escape") { this.menu(null); return; }
    if (e.target.closest("button,[role=slider]") && (e.key === " " || e.key === "Enter")) return;
    if (e.key === " " || e.key === "k") { e.preventDefault(); this.v.paused ? this.play() : this.v.pause(); }
    else if (e.key === "m" || e.key === "M") { e.preventDefault(); $("btn-mute").click(); }
    else if (e.key === "f") { this.toggleFs(); }
    else if ((e.key === "ArrowUp" || e.key === "ArrowDown") && !e.target.closest("[role=slider]")) { e.preventDefault(); this.setVol(this.vol() + (e.key === "ArrowUp" ? 0.1 : -0.1), true); this.showUi(); }
    else if (e.key === "ArrowRight" && !e.target.closest("[role=slider]")) { this.seekTo(this.v.currentTime + 5); }
    else if (e.key === "ArrowLeft" && !e.target.closest("[role=slider]")) { this.seekTo(this.v.currentTime - 5); }
  };

  /* 源工程的上课模式在这里有钩子；本课程没有上课模式，保留空函数以免调用处报错 */
  Player.prototype.setClass = function () {};
  Player.prototype.paintMode = function () {};

  window.WMPlayer = Player;
  window.WMFmt = fmt;
})();
