/* 演化分析页面：数据加载与 ECharts 图表渲染 */
(function () {
    "use strict";

    var repoId = window.GITSCOPE_REPO_ID;
    var state = {
        granularity: "month",
        trend: null,
        categories: null,
        contributors: null,
        hotfiles: null
    };
    var charts = {};

    var COLORS = ["#4f46e5", "#10b981", "#f59e0b", "#ef4444", "#06b6d4", "#8b5cf6", "#94a3b8"];

    function cssVar(name) {
        return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    }

    function textStyle() {
        return {
            color: cssVar("--text-secondary"),
            fontFamily: 'Inter, "PingFang SC", "Microsoft YaHei", sans-serif'
        };
    }

    function axisStyle() {
        var border = cssVar("--border");
        return {
            axisLine: { lineStyle: { color: border } },
            axisTick: { show: false },
            axisLabel: { color: cssVar("--text-secondary"), fontSize: 11 },
            splitLine: { lineStyle: { color: border, type: "dashed" } }
        };
    }

    function initChart(id) {
        var element = document.getElementById(id);
        if (!element) {
            return null;
        }
        var chart = echarts.init(element);
        charts[id] = chart;
        return chart;
    }

    function fetchJson(url) {
        return fetch(url)
            .then(function (response) {
                return response.json();
            })
            .then(function (payload) {
                if (payload.code !== 0) {
                    throw new Error(payload.message || "接口错误");
                }
                return payload.data;
            });
    }

    function setMetric(id, value) {
        var element = document.getElementById(id);
        if (element) {
            element.textContent = value;
        }
    }

    function renderMetrics() {
        var trend = state.trend || { commits: [] };
        var contributors = state.contributors || { contributor_count: 0, top5_share: 0 };
        var hotfiles = state.hotfiles || { total_files: 0 };
        var totalCommits = trend.commits.reduce(function (a, b) {
            return a + b;
        }, 0);

        setMetric("metric-commits", totalCommits.toLocaleString());
        setMetric("metric-contributors", contributors.contributor_count.toLocaleString());
        setMetric("metric-files", hotfiles.total_files.toLocaleString());
        setMetric("metric-top-share", (contributors.top5_share * 100).toFixed(1) + "%");
    }

    function renderTrend() {
        var chart = charts["chart-trend"];
        if (!chart || !state.trend) {
            return;
        }
        chart.setOption({
            tooltip: { trigger: "axis" },
            grid: { left: 48, right: 24, top: 24, bottom: 36 },
            xAxis: Object.assign({ type: "category", data: state.trend.labels }, axisStyle()),
            yAxis: Object.assign({ type: "value" }, axisStyle()),
            series: [{
                name: "提交数",
                type: "bar",
                data: state.trend.commits,
                barMaxWidth: 14,
                itemStyle: { color: "#4f46e5", borderRadius: [4, 4, 0, 0] }
            }]
        });
    }

    function renderCumulative() {
        var chart = charts["chart-cumulative"];
        if (!chart || !state.trend) {
            return;
        }
        chart.setOption({
            tooltip: { trigger: "axis" },
            grid: { left: 56, right: 24, top: 24, bottom: 36 },
            xAxis: Object.assign(
                { type: "category", boundaryGap: false, data: state.trend.labels },
                axisStyle()
            ),
            yAxis: Object.assign({ type: "value" }, axisStyle()),
            series: [{
                name: "累计代码行",
                type: "line",
                data: state.trend.cumulative,
                smooth: true,
                showSymbol: false,
                lineStyle: { color: "#10b981", width: 2 },
                areaStyle: { color: "rgba(16, 185, 129, 0.14)" }
            }]
        });
    }

    function renderCategories() {
        var chart = charts["chart-categories"];
        if (!chart || !state.categories) {
            return;
        }
        var labels = state.categories.labels;
        var values = state.categories.values.map(function (value, index) {
            return { name: labels[index], value: value };
        });
        chart.setOption({
            tooltip: { trigger: "item" },
            legend: { bottom: 0, textStyle: textStyle(), itemWidth: 10, itemHeight: 10 },
            series: [{
                type: "pie",
                radius: ["48%", "72%"],
                center: ["50%", "44%"],
                itemStyle: {
                    borderColor: cssVar("--surface"),
                    borderWidth: 2,
                    borderRadius: 6
                },
                label: { color: cssVar("--text-secondary"), fontSize: 11 },
                data: values.filter(function (item) {
                    return item.value > 0;
                }),
                color: COLORS
            }]
        });
    }

    function renderTiers() {
        var chart = charts["chart-tiers"];
        if (!chart || !state.contributors) {
            return;
        }
        var tiers = state.contributors.tiers || {};
        chart.setOption({
            tooltip: { trigger: "item" },
            legend: { bottom: 0, textStyle: textStyle(), itemWidth: 10, itemHeight: 10 },
            series: [{
                type: "pie",
                radius: ["50%", "74%"],
                center: ["50%", "44%"],
                itemStyle: {
                    borderColor: cssVar("--surface"),
                    borderWidth: 2,
                    borderRadius: 6
                },
                label: { color: cssVar("--text-secondary"), fontSize: 11 },
                data: [
                    { name: "核心贡献者", value: tiers.core || 0, itemStyle: { color: "#4f46e5" } },
                    { name: "活跃贡献者", value: tiers.active || 0, itemStyle: { color: "#10b981" } },
                    { name: "边缘贡献者", value: tiers.edge || 0, itemStyle: { color: "#94a3b8" } }
                ]
            }]
        });
    }

    function renderContributors() {
        var chart = charts["chart-contributors"];
        if (!chart || !state.contributors) {
            return;
        }
        var items = (state.contributors.items || []).slice().reverse();
        chart.setOption({
            tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
            grid: { left: 110, right: 30, top: 16, bottom: 24 },
            xAxis: Object.assign({ type: "value" }, axisStyle()),
            yAxis: Object.assign(
                { type: "category", data: items.map(function (item) { return item.name; }) },
                axisStyle()
            ),
            series: [{
                name: "提交数",
                type: "bar",
                data: items.map(function (item) { return item.commits; }),
                barMaxWidth: 12,
                itemStyle: { color: "#6366f1", borderRadius: [0, 4, 4, 0] }
            }]
        });
    }

    function renderHotfiles() {
        var chart = charts["chart-hotfiles"];
        if (!chart || !state.hotfiles) {
            return;
        }
        var items = (state.hotfiles.items || []).slice(0, 15).reverse();
        chart.setOption({
            tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
            grid: { left: 190, right: 30, top: 16, bottom: 24 },
            xAxis: Object.assign({ type: "value" }, axisStyle()),
            yAxis: Object.assign(
                { type: "category", data: items.map(function (item) { return item.path; }) },
                axisStyle()
            ),
            series: [{
                name: "变更次数",
                type: "bar",
                data: items.map(function (item) { return item.changes; }),
                barMaxWidth: 12,
                itemStyle: { color: "#f59e0b", borderRadius: [0, 4, 4, 0] }
            }]
        });
    }

    function renderAll() {
        renderMetrics();
        renderTrend();
        renderCumulative();
        renderCategories();
        renderTiers();
        renderContributors();
        renderHotfiles();
    }

    function loadAll() {
        var trendUrl = "/api/repos/" + repoId + "/commits/trend?granularity=" + state.granularity;
        Promise.all([
            fetchJson(trendUrl),
            fetchJson("/api/repos/" + repoId + "/commits/categories"),
            fetchJson("/api/repos/" + repoId + "/contributors"),
            fetchJson("/api/repos/" + repoId + "/files/hot")
        ])
            .then(function (results) {
                state.trend = results[0];
                state.categories = results[1];
                state.contributors = results[2];
                state.hotfiles = results[3];
                renderAll();
            })
            .catch(function (error) {
                console.error("加载分析数据失败", error);
                document.querySelectorAll(".chart").forEach(function (element) {
                    element.innerHTML =
                        '<p class="chart-empty">数据加载失败：' + error.message + "</p>";
                });
            });
    }

    function bindGranularity() {
        document.querySelectorAll("#granularity-switch .chip").forEach(function (button) {
            button.addEventListener("click", function () {
                var value = button.getAttribute("data-granularity");
                if (!value || value === state.granularity) {
                    return;
                }
                state.granularity = value;
                document.querySelectorAll("#granularity-switch .chip").forEach(function (item) {
                    item.classList.toggle("active", item === button);
                });
                fetchJson("/api/repos/" + repoId + "/commits/trend?granularity=" + value).then(
                    function (data) {
                        state.trend = data;
                        renderTrend();
                        renderCumulative();
                        renderMetrics();
                    }
                );
            });
        });
    }

    function bindResize() {
        window.addEventListener("resize", function () {
            Object.keys(charts).forEach(function (key) {
                charts[key].resize();
            });
        });
    }

    function bindTheme() {
        var observer = new MutationObserver(function () {
            renderAll();
        });
        observer.observe(document.documentElement, {
            attributes: true,
            attributeFilter: ["data-theme"]
        });
    }

    function init() {
        initChart("chart-trend");
        initChart("chart-categories");
        initChart("chart-cumulative");
        initChart("chart-tiers");
        initChart("chart-contributors");
        initChart("chart-hotfiles");
        bindGranularity();
        bindResize();
        bindTheme();
        loadAll();
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", init);
    } else {
        init();
    }
})();