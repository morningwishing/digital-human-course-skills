/* 界面语言：中文 / English / 日本語 / 한국어。语言包 i18n/<语言>.js 由 tools/export_player.py 从 player/i18n/ui.json、content.json 生成，
   页面里用 <script> 直接引入，file:// 下也能用。课程内容（标题、字幕、题目）自带中英两份；日、韩按“中文原文 → 译文”对照表（WM_TR）翻译，
   没有译文时退回英文。pick(zh, en) 返回 [主, 次]：中文界面中主英次，英文界面英主中次，日韩界面本国语为主、英文为次（外贸以英文为通用语）。 */
(function () {
  "use strict";
  var Store = window.WMStore, PACKS = window.WM_I18N || {}, TR = window.WM_TR || {};
  var LANGS = ["zh", "en", "ja", "ko"], NAMES = { zh: "中文", en: "English", ja: "日本語", ko: "한국어" };
  var listeners = [];
  var saved = Store.prefs().lang, cur = LANGS.indexOf(saved) >= 0 ? saved : "zh";   // 默认中文（学员是中文母语的外贸新人）

  function fill(s, vars) {
    return String(s).replace(/\{(\w+)\}/g, function (m, k) { return vars && vars[k] != null ? vars[k] : m; });
  }
  function t(key, vars) {
    var p = PACKS[cur] || {}, s = p[key] != null ? p[key] : ((PACKS.zh || {})[key] != null ? PACKS.zh[key] : key);
    return fill(s, vars);
  }
  /* 把一句中文原文译成当前语言（日、韩、英按对照表；没有译文就原样返回） */
  function tr(zh) { return zh && cur !== "zh" && (TR[cur] || {})[zh] || zh; }
  /* 中英双份内容取主、次：pick(zh, en) → [主, 次] */
  function pick(zh, en) {
    if (cur === "zh") return [zh || en || "", zh ? en || "" : ""];
    if (cur === "en") return [en || zh || "", en ? zh || "" : ""];
    var x = zh && (TR[cur] || {})[zh];
    return x ? [x, en || ""] : [en || zh || "", ""];
  }
  function menu(open) {
    $m().hidden = !open;
    document.getElementById("lang-btn").setAttribute("aria-expanded", open ? "true" : "false");
    if (open) { var c = $m().querySelector('[aria-pressed="true"]'); if (c) c.focus(); }
  }
  function $m() { return document.getElementById("lang-menu"); }
  function applyStatic() {
    document.documentElement.lang = cur;
    document.querySelectorAll("[data-i18n]").forEach(function (el) { el.textContent = t(el.getAttribute("data-i18n")); });
    document.querySelectorAll("[data-i18n-aria]").forEach(function (el) { el.setAttribute("aria-label", t(el.getAttribute("data-i18n-aria"))); });
    document.querySelectorAll("[data-i18n-title]").forEach(function (el) { el.title = t(el.getAttribute("data-i18n-title")); });
    document.querySelectorAll(".lang-menu button").forEach(function (b) { var on = b.dataset.lang === cur; b.setAttribute("aria-pressed", on ? "true" : "false"); b.setAttribute("aria-checked", on ? "true" : "false"); });
    document.getElementById("lang-cur").textContent = NAMES[cur];
  }
  function set(code) {
    cur = LANGS.indexOf(code) >= 0 ? code : "zh";
    var p = Store.prefs(); p.lang = cur; Store.setPrefs(p);
    applyStatic();
    listeners.forEach(function (fn) { try { fn(cur); } catch (e) { /* 单个监听出错不影响其它 */ } });
  }
  document.getElementById("lang-btn").addEventListener("click", function (e) { e.stopPropagation(); menu($m().hidden); });
  document.querySelectorAll(".lang-menu button").forEach(function (b) {
    b.addEventListener("click", function () { menu(false); set(b.dataset.lang); document.getElementById("lang-btn").focus(); });
  });
  $m().addEventListener("keydown", function (e) {
    var its = [].slice.call($m().querySelectorAll("button")), i = its.indexOf(document.activeElement);
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); its[(i + (e.key === "ArrowDown" ? 1 : -1) + its.length) % its.length].focus(); }
    else if (e.key === "Escape") { e.preventDefault(); menu(false); document.getElementById("lang-btn").focus(); }
  });
  document.addEventListener("click", function (e) { if (!$m().hidden && !e.target.closest(".lang")) menu(false); });
  window.WMI18n = { t: t, tr: tr, pick: pick, lang: function () { return cur; }, set: set, langs: LANGS,
    onChange: function (fn) { listeners.push(fn); }, ready: function (cb) { applyStatic(); cb(); } };
})();
