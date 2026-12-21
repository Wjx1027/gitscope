/* 主题切换：默认跟随系统，手动选择后记忆到 localStorage */
(function () {
    "use strict";

    var root = document.documentElement;
    var STORAGE_KEY = "gitscope-theme";

    var saved = localStorage.getItem(STORAGE_KEY);
    if (saved === "dark" || (!saved && window.matchMedia("(prefers-color-scheme: dark)").matches)) {
        root.setAttribute("data-theme", "dark");
    } else {
        root.setAttribute("data-theme", "light");
    }

    var toggle = document.getElementById("theme-toggle");
    if (toggle) {
        toggle.addEventListener("click", function () {
            var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
            root.setAttribute("data-theme", next);
            localStorage.setItem(STORAGE_KEY, next);
        });
    }
})();