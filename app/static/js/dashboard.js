/* 分析总览 Dashboard：指标卡与概览图表 */
(function () {
    "use strict";

    var repoId = window.GITSCOPE_REPO_ID;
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

    function renderTrend(trend) {
        charts["chart-dash-trend"].setOption({
            tooltip: { trigger: "axis" },
            grid: { left: 48, right: 24, top: 24, bottom: 36 },
            xAxis: Object.assign({ type: "category", data: trend.labels }, axisStyle()),
            yAxis: Object.assign({ type: "value" }, axisStyle()),
            series: [{
                name: "提交数",
                type: "bar",
                data: trend.commits,
                barMaxWidth: 10,
                itemStyle: { color: "#4f46e5", borderRadius: [3, 3, 0, 0] }
            }]
        });
    }

    function renderCategories(categories) {
        var data = categories.labels.map(function (label, index) {
            return { name: label, value: categories.values[index] };
        });
        charts["chart-dash-categories"].setOption({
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
                data: data.filter(function (item) { return item.value > 0; }),
                color: COLORS
            }]
        });
    }

    function renderIssues(issueData) {
        charts["chart-dash-issues"].setOption({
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
                    { name: "开放中", value: issueData.state.open, itemStyle: { color: "#f59e0b" } },
                    { name: "已关闭", value: issueData.state.closed, itemStyle: { color: "#10b981" } }
                ]
            }]
        });
    }

    function renderContributors(contributors) {
        var items = (contributors.items || []).slice(0, 10).reverse();
        charts["chart-dash-contributors"].setOption({
            tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
            grid: { left: 130, right: 40, top: 16, bottom: 28 },
            xAxis: Object.assign({ type: "value" }, axisStyle()),
            yAxis: Object.assign(
                { type: "category", data: items.map(function (item) { return item.name; }) },
                axisStyle()
            ),
            series: [{
                name: "提交数",
                type: "bar",
                data: items.map(function (item) { return item.commits; }),
                barMaxWidth: 14,
                itemStyle: { color: "#6366f1", borderRadius: [0, 4, 4, 0] }
            }]
        });
    }

    function load() {
        Promise.all([
            fetchJson("/api/repos/" + repoId + "/overview"),
            fetchJson("/api/repos/" + repoId + "/commits/trend"),
            fetchJson("/api/repos/" + repoId + "/commits/categories"),
            fetchJson("/api/repos/" + repoId + "/contributors"),
            fetchJson("/api/repos/" + repoId + "/issues/stats")
        ])
            .then(function (results) {
                var overview = results[0];
                setMetric("dash-commits", overview.commit_count.toLocaleString());
                setMetric("dash-contributors", overview.contributor_count.toLocaleString());
                setMetric("dash-issues", overview.issue_count.toLocaleString());
                setMetric("dash-complexity", overview.avg_complexity.toFixed(2));
                renderTrend(results[1]);
                renderCategories(results[2]);
                renderContributors(results[3]);
                renderIssues(results[4]);
            })
            .catch(function (error) {
                console.error("加载总览数据失败", error);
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
        initChart("chart-dash-trend");
        initChart("chart-dash-categories");
        initChart("chart-dash-issues");
        initChart("chart-dash-contributors");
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