/* 进度与偏好：localStorage，键前缀 wm.；任何读写失败都静默降级到内存（不影响播放）。 */
(function () {
  "use strict";
  var mem = {};
  function read(key, fallback) {
    try {
      var raw = window.localStorage.getItem("wm." + key);
      return raw ? JSON.parse(raw) : fallback;
    } catch (e) {
      return mem[key] !== undefined ? mem[key] : fallback;
    }
  }
  function write(key, value) {
    mem[key] = value;
    try { window.localStorage.setItem("wm." + key, JSON.stringify(value)); return true; } catch (e) { return false; }
  }
  window.WMStore = {
    get: read,
    set: write,
    prefs: function () { return read("prefs", { zh: true, en: true, rate: 1 }); },
    setPrefs: function (p) { write("prefs", p); },
    unit: function (id) {
      var all = read("progress", {});
      return all[id] || { t: 0, anchors: {}, first: {}, completed: false, score: null, views: 0, completions: 0 };
    },
    saveUnit: function (id, u) {
      var all = read("progress", {});
      all[id] = u;
      return write("progress", all);
    }
  };
})();
