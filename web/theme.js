/* 全局主题控制：所有页面共用同一份 localStorage 偏好。head 中同步加载，避免主题闪烁。 */
(function () {
  var THEME_KEY = 'gfx_home_theme_v1';
  var MODE_KEY = 'gfx_home_mode_v1';

  function apply() {
    var theme = localStorage.getItem(THEME_KEY) || 'blue-black';
    var light = localStorage.getItem(MODE_KEY) === 'light';
    var root = document.documentElement;
    root.dataset.theme = theme;
    root.classList.toggle('light-mode', light);
    root.classList.toggle('dark-mode', !light);
    if (document.body) {
      document.body.classList.toggle('light-mode', light);
      document.body.classList.toggle('dark-mode', !light);
    }
    return { theme: theme, light: light };
  }
  apply();
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () {
      var light = localStorage.getItem(MODE_KEY) === 'light';
      if (document.body) {
        document.body.classList.toggle('light-mode', light);
        document.body.classList.toggle('dark-mode', !light);
      }
    });
  }

  function dispatch() {
    window.dispatchEvent(new CustomEvent('gfx-themechange', { detail: apply() }));
  }

  window.GFXTheme = {
    keys: { theme: THEME_KEY, mode: MODE_KEY },
    apply: apply,
    getTheme: function () { return localStorage.getItem(THEME_KEY) || 'blue-black'; },
    isLight: function () { return localStorage.getItem(MODE_KEY) === 'light'; },
    setTheme: function (t) { localStorage.setItem(THEME_KEY, t); dispatch(); },
    toggleLight: function () {
      var light = !this.isLight();
      localStorage.setItem(MODE_KEY, light ? 'light' : 'dark');
      dispatch();
      return light;
    }
  };
})();
