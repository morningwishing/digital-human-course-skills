/* 路由与课程首页：#/ 首页（顶部课程条 + 左侧课程目录 + 右侧选中课的预览），#/u/<课时> 播放。
   数据来自 course.js（window.COURSE）：units 是已制作的课时，outline 是首页大纲（含“即将上线”的课），stages 是阶段分组。 */
(function () {
  "use strict";
  var D = window.COURSE, Store = window.WMStore, esc = window.WMEsc, fmt = window.WMFmt, I = window.WMI18n;
  var T = I.t, $ = function (id) { return document.getElementById(id); };
  var order = [];
  D.lessons.forEach(function (l) { l.units.forEach(function (id) { order.push(id); }); });
  var OL = (D.outline && D.outline.length) ? D.outline : order.map(function (id, i) {
    var u = D.units[id];
    return { n: i + 1, stage: null, unit: id, title: u.title, title_en: u.title_en, scene: "", scene_en: "", gain: "", gain_en: "", quote: "", thumb: "" };
  });
  var STAGES = D.stages || [];
  var FEAT = D.featured || {};     // 首页主推的样例课：{unit, langs}
  var LNAME = { zh: "中文", en: "English", ja: "日本語", ko: "한국어" };
  var sel = null;   // 首页当前选中的大纲课号

  function avail(id) { return !!(id && D.units[id] && D.units[id].available); }
  function nextOf(id) {
    for (var k = order.indexOf(id) + 1; k < order.length; k++) if (avail(order[k])) return D.units[order[k]];
    return null;
  }
  function nQ(u) { return u.anchors.reduce(function (m, a) { return m + a.questions.length; }, 0); }
  function mmss(sec) { return fmt(sec); }

  /* 主按钮：有学到一半的课时 → 继续；否则第一节没学完的；全部学完 → 从第一节再学一遍 */
  function target() {
    var ids = order.filter(avail), half = null, todo = null;
    ids.forEach(function (id) {
      var p = Store.unit(id);
      if (!half && p.t > 5 && !p.completed) half = id;
      if (!todo && !p.completed) todo = id;
    });
    if (half) return { id: half, key: "continue_learning" };
    if (todo) return { id: todo, key: Store.unit(todo).views ? "continue_learning" : "start_learning" };
    return ids.length ? { id: ids[0], key: "review_course" } : null;
  }

  function pill(o) {
    if (!avail(o.unit)) return '<span class="pill soon">' + esc(T("pill_soon")) + "</span>";
    var p = Store.unit(o.unit);
    if (p.completed) {
      var s = p.score || [0, 0];
      return '<span class="pill done">' + esc(T("pill_done", { c: s[0], m: s[1] })) + "</span>";
    }
    if (p.t > 5) return '<span class="pill go">' + esc(T("pill_go", { t: mmss(p.t) })) + "</span>";
    return '<span class="pill new">' + esc(mmss(D.units[o.unit].duration)) + "</span>";
  }

  function pillStatus(o) {
    var p = Store.unit(o.unit);
    return p.completed || p.t > 5 ? pill(o) : "";
  }

  /* 本课加餐（如“动画精讲”）：卡片列表，点开在弹窗里播放 */
  function extraCards(u) {
    if (!u || !u.extras || !u.extras.length) return "";
    return '<div class="xlist"><h4>' + esc(T("extras_h")) + "</h4>" + u.extras.map(function (x, k) {
      var t = I.pick(x.title, x.title_en)[0], d = I.pick(x.desc, x.desc_en)[0];
      return '<button type="button" class="xc" data-u="' + esc(u.id) + '" data-x="' + k + '"><span class="xt"><img src="' + esc(x.poster) + '" alt="" />' +
        '<i aria-hidden="true"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l10.5-6.5z" /></svg></i><em>' + esc(mmss(x.duration)) + "</em></span><span class=\"xb\"><b>" + esc(t) + "</b><small>" + esc(d) + "</small></span></button>";
    }).join("") + "</div>";
  }
  function bindExtras(root) {
    root.querySelectorAll(".xc").forEach(function (b) { b.addEventListener("click", function () { openExtra(b.dataset.u, +b.dataset.x); }); });
  }
  function openExtra(uid, k) {
    var x = D.units[uid].extras[k], v = $("xv-video"), main = $("video");
    if (main && !main.paused) main.pause();
    $("xv-h").textContent = I.pick(x.title, x.title_en)[0];
    $("xv-desc").textContent = I.pick(x.desc, x.desc_en)[0];
    v.poster = x.poster;
    if (v.getAttribute("src") !== x.video) v.src = x.video;
    $("xv").hidden = false;
    $("xv-x").focus();
    var pr = v.play(); if (pr && pr.catch) pr.catch(function () { /* 浏览器不允许自动播放时，学员点播放键即可 */ });
  }
  function closeExtra() { $("xv-video").pause(); $("xv").hidden = true; }

  /* 顶部大封面：选中课的标题、场景、要点和播放入口；右侧大数字人固定不动 */
  /* 首页大卡片：只放核心——一行小标签、标题、一句话场景、开始按钮（2026-10-18 用户：信息太多太杂，只突出核心） */
  function preview(o) {
    var on = avail(o.unit), u = on ? D.units[o.unit] : null, p = on ? Store.unit(o.unit) : null;
    var title = I.pick(o.title, o.title_en)[0], scene = I.pick(o.scene, o.scene_en)[0];
    var st = o.stage != null && STAGES[o.stage] ? I.pick(STAGES[o.stage].zh, STAGES[o.stage].en)[0] : "";
    var feat = on && FEAT.unit === o.unit;
    var h = '<p class="pv-k' + (feat ? " feat" : "") + '">' + (feat ? '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z" /></svg>' : "") +
      esc(T("lesson_n", { n: o.n })) + '<i aria-hidden="true"></i>' + esc(feat ? T("feat_badge") : st) + "</p>";
    h += '<h1 class="pv-t">' + esc(title).replace(/([，：、])/g, "$1<wbr>") + "</h1>";
    if (scene) h += '<p class="pv-sc">' + esc(scene) + "</p>";
    if (on) {
      var half = p.t > 5 && !p.completed, act = p.completed ? "pv_review" : half ? "pv_continue" : "pv_start";
      h += '<div class="pv-act"><button type="button" class="btn btn-hero" id="pv-go" data-go="' + esc(u.id) + '"><i class="pi"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l10.5-6.5z" /></svg></i><span>' + esc(T(act)) + "</span></button>";
      if (half) h += '<span class="pv-bar" title="' + esc(T("watched_at", { t: mmss(p.t), d: mmss(u.duration) })) + '"><i style="width:' + Math.round(100 * p.t / u.duration) + '%"></i></span>';
      h += "</div>" + extraCards(u);
    } else {
      h += '<div class="pv-act"><span class="soon">' + esc(T("pill_soon")) + "</span></div>";
    }
    return h;
  }

  function select(n, scroll) {
    sel = n;
    $("lesson-list").querySelectorAll(".ls").forEach(function (el) { el.classList.toggle("sel", +el.dataset.n === n); el.setAttribute("aria-current", +el.dataset.n === n ? "true" : "false"); });
    var o = OL.filter(function (x) { return x.n === n; })[0], pv = $("pv");
    pv.innerHTML = o ? preview(o) : "";
    pv.classList.remove("swap"); void pv.offsetWidth; pv.classList.add("swap");      // 切换时文字轻淡入，提示“上面换了”
    pv.querySelectorAll("[data-go]").forEach(function (b) {
      b.addEventListener("click", function () { if (b.dataset.lang && b.dataset.lang !== I.lang()) I.set(b.dataset.lang); location.hash = "#/u/" + b.dataset.go; });
    });
    bindExtras(pv);
    var tg = target();                       // 选中的就是“上次学习”那课时，顶部快捷入口和主按钮重复，收起
    $("btn-continue").hidden = !tg || tg.key !== "continue_learning" || (o && o.unit === tg.id);
    if (scroll && $("pv").getBoundingClientRect().top < 64) window.scrollTo({ top: 0, behavior: "smooth" });
    var cur = $("lesson-list").querySelector(".ls.sel"), box = document.querySelector(".cat");   // 侧边栏：把选中的课滚进视野
    if (!scroll && cur && box && box.scrollHeight > box.clientHeight) {
      var r = cur.getBoundingClientRect(), bb = box.getBoundingClientRect();
      if (r.top < bb.top + 140 || r.bottom > bb.bottom - 20) box.scrollTop += r.top - bb.top - 220;
    }
  }

  function renderCatalog() {
    var c = D.course, title = I.pick(c.title, c.title_en), intro = I.pick(c.intro, c.intro_en)[0];
    var done = order.filter(function (id) { return avail(id) && Store.unit(id).completed; }).length;
    var nAvail = OL.filter(function (o) { return avail(o.unit); }).length;
    $("c-k").textContent = title[0];
    $("c-title").textContent = T("catalog_h");
    $("c-prog").innerHTML = esc(T("course_progress", { d: done, n: OL.length, a: nAvail })).replace(/(\d+)/g, "<b>$1</b>");
    $("c-prog-bar").style.width = Math.max(2, Math.round(100 * done / Math.max(1, OL.length))) + "%";
    $("coach-name").textContent = T("coach_name");
    $("coach-role").textContent = T("coach_role");
    $("coach-ai").textContent = T("ai_tag");
    $("coach-name-m").textContent = T("coach_name");
    $("coach-ai-m").textContent = T("ai_tag");
    $("ls-sum").textContent = T("online_n", { a: nAvail, n: OL.length });
    var tg = target(), btn = $("btn-continue");
    if (tg) {
      btn.querySelector("span").textContent = T(tg.key, { t: T("lesson_n", { n: D.units[tg.id].lesson }) });
      btn.onclick = function () { location.hash = "#/u/" + tg.id; };
    }
    /* 课程地图：每个阶段一行，左边阶段名和进度，右边横排本阶段的课；“即将上线”只在阶段这一级写一次 */
    var h = "", groups = STAGES.length ? STAGES.map(function (s, i) { return i; }) : [null];
    groups.forEach(function (g) {
      var ls = OL.filter(function (o) { return g === null || o.stage === g; });
      if (!ls.length) return;
      var ok = ls.filter(function (o) { return avail(o.unit); }).length;
      var open = ok || ls.some(function (o) { return o.n === sel; });
      h += '<section class="stg' + (ok ? " live" : "") + (open ? " open" : "") + '">';
      if (g !== null) {
        var s = I.pick(STAGES[g].zh, STAGES[g].en)[0];
        h += '<button type="button" class="stg-h" aria-expanded="' + (open ? "true" : "false") + '"><span class="no">' + String(g + 1).padStart(2, "0") + "</span><div><b>" + esc(s) + "</b><small>" +
          esc(ok ? T("online_n", { a: ok, n: ls.length }) : T("meta_lessons", { n: ls.length }) + " · " + T("pill_soon")) + '</small></div><svg class="cv" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 10l5 5 5-5" /></svg></button>';
      }
      h += '<div class="stg-row">' + ls.map(function (o) {
        var p = I.pick(o.title, o.title_en), on = avail(o.unit);
        return '<button type="button" class="ls' + (on ? " on" : " up") + '" data-n="' + o.n + '"' + (on ? ' data-id="' + esc(o.unit) + '"' : "") + ">" +
          '<span class="n">' + String(o.n).padStart(2, "0") + '</span><span class="t">' + esc(p[0]) + (FEAT.unit && FEAT.unit === o.unit ? '<i class="ls-tag">' + esc(T("feat_tag")) + "</i>" : "") + "</span>" + (on ? pillStatus(o) : "") + "</button>";
      }).join("") + "</div></section>";
    });
    $("lesson-list").innerHTML = h;
    $("lesson-list").querySelectorAll(".stg-h").forEach(function (b) {      // 点阶段名展开 / 收起
      b.addEventListener("click", function () { var sec = b.parentNode, op = !sec.classList.contains("open"); sec.classList.toggle("open", op); b.setAttribute("aria-expanded", op ? "true" : "false"); });
    });
    $("lesson-list").querySelectorAll(".ls").forEach(function (el) {
      el.addEventListener("click", function () { select(+el.dataset.n, true); });
      el.addEventListener("dblclick", function () { if (avail(el.dataset.id)) location.hash = "#/u/" + el.dataset.id; });
    });
    var pickN = sel;
    if (pickN == null) {
      var hit = OL.filter(function (o) { return FEAT.unit && o.unit === FEAT.unit; })[0] || (tg && OL.filter(function (o) { return o.unit === tg.id; })[0]);   // 默认展示样例课
      pickN = hit ? hit.n : OL[0].n;
    }
    select(pickN);
    $("ft-ai").textContent = T("ai_notice", { b: c.brand || title[0] });
    $("brand-name").textContent = c.brand || title[0];
    $("brand-sub").textContent = title[0];
    $("top-unit").textContent = "";
    document.title = title[0];
  }

  var player = null;
  function route() {
    var m = /^#\/u\/(.+)$/.exec(location.hash), id = m && decodeURIComponent(m[1]);
    var inPlayer = !!(id && avail(id)), fromCatalog = $("view-player").hidden;
    $("view-catalog").hidden = inPlayer;
    $("view-player").hidden = !inPlayer;
    document.body.dataset.view = inPlayer ? "player" : "catalog";
    if (inPlayer) {
      if (!player) player = window.__player = new window.WMPlayer(D, {
        onBack: function () { location.hash = "#/"; },
        onNext: function (nid) { location.hash = "#/u/" + nid; },
        nextOf: nextOf
      });
      if (fromCatalog || !player.u || player.u.id !== id) player.load(id);
      var hit = OL.filter(function (o) { return o.unit === id; })[0];
      if (hit) sel = hit.n;          // 回到首页时选中刚学的那一课
      $("side-extras").innerHTML = extraCards(D.units[id]);
      $("side-extras").hidden = !D.units[id].extras || !D.units[id].extras.length;
      bindExtras($("side-extras"));
      window.scrollTo(0, 0);
    } else {
      if (player) player.stop();
      closeExtra();
      renderCatalog();
    }
  }

  /* 页脚“了解课程定制”：弹出微信二维码；点遮罩、关闭按钮或按 Esc 收起 */
  function qr(open) {
    $("qr").hidden = !open;
    if (open) $("qr-x").focus(); else $("ft-custom").focus();
  }
  $("ft-custom").addEventListener("click", function () { qr(true); });
  $("qr-x").addEventListener("click", function () { qr(false); });
  $("qr").addEventListener("click", function (e) { if (e.target === $("qr")) qr(false); });
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    if (!$("qr").hidden) qr(false);
    if (!$("xv").hidden) closeExtra();
  });
  $("xv-x").addEventListener("click", closeExtra);
  $("xv").addEventListener("click", function (e) { if (e.target === $("xv")) closeExtra(); });
  /* 没有微信二维码（导出时 assets/contact/wechat_qr.png 不存在）就隐藏“了解课程定制”入口 */
  var QR = (D.contact || {}).wechat_qr || "";
  $("ft-custom").hidden = !QR;
  if (QR) $("qr-img").src = QR;

  I.onChange(function () { if (player && !$("view-player").hidden) player.relabel(); else renderCatalog(); });
  I.ready(function () {
    $("brand-name").textContent = D.course.brand || D.course.title;
    $("brand-sub").textContent = D.course.title;
    window.addEventListener("hashchange", route);
    route();
  });
})();
