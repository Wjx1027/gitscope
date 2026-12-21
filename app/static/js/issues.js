/* Issue 规律页面：数据加载与 ECharts 图表渲染 */
(function () {
    "use strict";

    var repoId = window.GITSCOPE_REPO_ID;
    var charts = {};
    var COLORS = ["#4f46e5", "#10b981", "#f59e0b", "#ef4444", "#06b6d4", "#8b5cf6"];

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

    function showEmpty() {
        document.querySelectorAll(".chart").forEach(function (element) {
            element.innerHTML = '<p class="chart-empty">暂无 Issue 数据，点击右上角「采集 Issue 数据」开始。</p>';
        });
    }

    function renderMonthly(monthly) {
        var chart = charts["chart-issue-monthly"];
        chart.setOption({
            tooltip: { trigger: "axis" },
            legend: { top: 0, textStyle: textStyle(), itemWidth: 12, itemHeight: 8 },
            grid: { left: 48, right: 24, top: 38, bottom: 36 },
            xAxis: Object.assign({ type: "category", data: monthly.labels }, axisStyle()),
            yAxis: Object.assign({ type: "value" }, axisStyle()),
            series: [
                {
                    name: "新增",
                    type: "line",
                    smooth: true,
                    showSymbol: false,
                    data: monthly.created,
                    lineStyle: { color: "#4f46e5", width: 2 },
                    itemStyle: { color: "#4f46e5" }
                },
                {
                    name: "关闭",
                    type: "line",
                    smooth: true,
                    showSymbol: false,
                    data: monthly.closed,
                    lineStyle: { color: "#10b981", width: 2 },
                    itemStyle: { color: "#10b981" }
                }
            ]
        });
    }

    function renderLifecycle(lifecycle) {
        var chart = charts["chart-issue-lifecycle"];
        chart.setOption({
            tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
            grid: { left: 48, right: 20, top: 24, bottom: 36 },
            xAxis: Object.assign({ type: "category", data: lifecycle.labels }, axisStyle()),
            yAxis: Object.assign({ type: "value" }, axisStyle()),
            series: [{
                name: "Issue 数",
                type: "bar",
                data: lifecycle.values,
                barMaxWidth: 36,
                itemStyle: { color: "#f59e0b", borderRadius: [6, 6, 0, 0] }
            }]
        });
    }

    function renderState(state) {
        var chart = charts["chart-issue-state"];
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
                    { name: "开放中", value: state.open, itemStyle: { color: "#f59e0b" } },
                    { name: "已关闭", value: state.closed, itemStyle: { color: "#10b981" } }
                ]
            }]
        });
    }

    function renderLabels(labels) {
        var chart = charts["chart-issue-labels"];
        var names = labels.labels.slice().reverse();
        var values = labels.values.slice().reverse();
        chart.setOption({
            tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
            grid: { left: 150, right: 36, top: 16, bottom: 24 },
            xAxis: Object.assign({ type: "value" }, axisStyle()),
            yAxis: Object.assign({ type: "category", data: names }, axisStyle()),
            series: [{
                name: "使用次数",
                type: "bar",
                data: values,
                barMaxWidth: 14,
                itemStyle: { color: "#6366f1", borderRadius: [0, 4, 4, 0] }
            }]
        });
    }

    function load() {
        fetchJson("/api/repos/" + repoId + "/issues/stats")
            .then(function (data) {
                var summary = data.summary;
                setMetric("issue-total", summary.total.toLocaleString());
                setMetric("issue-open", summary.open.toLocaleString());
                setMetric("issue-bug-ratio", (summary.bug_ratio * 100).toFixed(1) + "%");
                setMetric("issue-median-days", summary.median_lifecycle_days.toFixed(1) + " 天");

                if (summary.total === 0) {
                    showEmpty();
                    return;
                }
                renderMonthly(data.monthly);
                renderLifecycle(data.lifecycle);
                renderState(data.state);
                renderLabels(data.labels);
            })
            .catch(function (error) {
                console.error("加载 Issue 数据失败", error);
                showEmpty();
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
            load();
        });
        observer.observe(document.documentElement, {
            attributes: true,
            attributeFilter: ["data-theme"]
        });
    }

    function init() {
        initChart("chart-issue-monthly");
        initChart("chart-issue-lifecycle");
        initChart("chart-issue-state");
        initChart("chart-issue-labels");
        bindResize();
        bindTheme();
        load();
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", init);
    } else {
        init();
    }
})();