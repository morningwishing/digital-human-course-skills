/* 字幕：由播放器渲染（视频不烧字幕）。默认双语、中文在上：中文 + 英文（日、韩界面为中文 + 日、韩文）。
   两行可分别开关（body.hide-zh 关中文行 / hide-en 关第二语言行）。
   对话“只听”阶段的字幕 hidden，不显示（答题前不泄题）。 */
(function () {
  "use strict";
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function Captions(list, target, cast) {
    this.list = list || [];
    this.target = target;
    this.cast = cast || {};
    this.cur = -2;
  }
  Captions.prototype.find = function (t) {
    var L = this.list, lo = 0, hi = L.length - 1;
    while (lo <= hi) {
      var m = (lo + hi) >> 1;
      if (L[m].t1 < t) lo = m + 1; else if (L[m].t0 > t) hi = m - 1; else return m;
    }
    return -1;
  };
  Captions.prototype.update = function (t) {
    var i = this.find(t);
    if (i === this.cur) return;
    this.cur = i;
    var c = i >= 0 ? this.list[i] : null, html = "";
    if (c && !c.hidden) {
      /* 字幕默认双语、中文在上（2026-10-18 用户定）：中文行（c-zh）+ 第二语言行（c-en）。
         中文、英文界面第二行是英文；日、韩界面第二行是日、韩译文（没有译文时退回英文）。两行可分别开关。 */
      var I = window.WMI18n, L = I.lang(), second = L === "ja" || L === "ko" ? I.tr(c.zh) : c.en;
      if (second === c.zh) second = c.en;
      var main = c.zh, sub = second;
      var who = c.who && this.cast[c.who] ? '<span class="c-who">' + esc(I.pick(this.cast[c.who].zh, this.cast[c.who].en)[0]) + "</span>" : "";
      html = '<div class="cap-box" data-lang="zh">' + who +
        (main ? '<span class="c1 c-zh">' + esc(main) + "</span>" : "") +
        (sub ? '<span class="c2 c-en">' + esc(sub) + "</span>" : "") + "</div>";
    }
    this.target.innerHTML = html;
  };
  Captions.prototype.reset = function () { this.cur = -2; };
  window.WMCaptions = Captions;
  window.WMEsc = esc;
})();
