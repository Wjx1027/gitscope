/* 代码健康度页面：统计图表、文件明细表与依赖图 */
(function () {
    "use strict";

    var repoId = window.GITSCOPE_REPO_ID;
    var charts = {};
    var state = { page: 1, perPage: 20, totalPages: 1, sort: "complexity", keyword: "" };

    var SMELL_NAMES = {
        long_function: "长函数",
        too_many_params: "参数过多",
        deep_nesting: "嵌套过深",
        large_file: "文件过大"
    };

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
            element.innerHTML = '<p class="chart-empty">暂无扫描数据，点击右上角「扫描代码」开始。</p>';
        });
    }

    function renderComplexity(data) {
        var chart = charts["chart-code-complexity"];
        chart.setOption({
            tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
            grid: { left: 48, right: 20, top: 24, bottom: 36 },
            xAxis: Object.assign({ type: "category", data: data.labels }, axisStyle()),
            yAxis: Object.assign({ type: "value" }, axisStyle()),
            series: [{
                name: "文件数",
                type: "bar",
                data: data.values,
                barMaxWidth: 42,
                itemStyle: { color: "#4f46e5", borderRadius: [6, 6, 0, 0] }
            }]
        });
    }

    function renderSmells(data) {
        var chart = charts["chart-code-smells"];
        var names = data.labels.map(function (label) {
            return SMELL_NAMES[label] || label;
        });
        chart.setOption({
            tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
            grid: { left: 80, right: 20, top: 16, bottom: 24 },
            xAxis: Object.assign({ type: "value" }, axisStyle()),
            yAxis: Object.assign({ type: "category", data: names }, axisStyle()),
            series: [{
                name: "数量",
                type: "bar",
                data: data.values,
                barMaxWidth: 20,
                itemStyle: { color: "#f59e0b", borderRadius: [0, 4, 4, 0] }
            }]
        });
    }

    function renderTopFiles(items) {
        var chart = charts["chart-code-top"];
        var data = items.slice().reverse();
        chart.setOption({
            tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
            grid: { left: 280, right: 30, top: 16, bottom: 24 },
            xAxis: Object.assign({ type: "value" }, axisStyle()),
            yAxis: Object.assign(
                { type: "category", data: data.map(function (item) { return item.path; }) },
                axisStyle()
            ),
            series: [{
                name: "最大复杂度",
                type: "bar",
                data: data.map(function (item) { return item.max_complexity; }),
                barMaxWidth: 12,
                itemStyle: { color: "#ef4444", borderRadius: [0, 4, 4, 0] }
            }]
        });
    }

    function loadSummary() {
        fetchJson("/api/repos/" + repoId + "/code/summary")
            .then(function (data) {
                var summary = data.summary;
                setMetric("code-files", summary.files.toLocaleString());
                setMetric("code-loc", summary.total_loc.toLocaleString());
                setMetric("code-avg", summary.avg_complexity.toFixed(2));
                setMetric("code-smells", summary.smell_count.toLocaleString());

                if (summary.files === 0) {
                    showEmpty();
                    return;
                }
                renderComplexity(data.complexity);
                renderSmells(data.smells);
                renderTopFiles(data.top_files);
            })
            .catch(function (error) {
                console.error("加载代码统计失败", error);
                showEmpty();
            });
    }

    function escapeHtml(text) {
        var div = document.createElement("div");
        div.textContent = text;
        return div.innerHTML;
    }

    function loadTable() {
        var params = new URLSearchParams({
            page: state.page,
            per_page: state.perPage,
            sort: state.sort,
            keyword: state.keyword
        });
        fetchJson("/api/repos/" + repoId + "/code/health?" + params.toString()).then(function (data) {
            var body = document.getElementById("code-table-body");
            body.innerHTML = "";
            data.items.forEach(function (item) {
                var row = document.createElement("tr");
                row.innerHTML =
                    "<td class='path-cell'>" + escapeHtml(item.path) + "</td>" +
                    "<td>" + item.loc + "</td>" +
                    "<td>" + item.func_count + "</td>" +
                    "<td>" + item.class_count + "</td>" +
                    "<td>" + item.avg_complexity.toFixed(2) + "</td>" +
                    "<td>" + item.max_complexity + "</td>" +
                    "<td>" + item.smell_count + "</td>";
                body.appendChild(row);
            });
            state.totalPages = Math.max(1, Math.ceil(data.total / state.perPage));
            document.getElementById("code-page-info").textContent =
                state.page + " / " + state.totalPages;
        });
    }

    function loadDependencies() {
        fetchJson("/api/repos/" + repoId + "/code/dependencies").then(function (data) {
            var chart = charts["chart-code-deps"];
            if (!data.edges.length) {
                chart.clear();
                chart.setOption({
                    title: {
                        text: "暂无内部模块依赖",
                        left: "center",
                        top: "middle",
                        textStyle: {
                            color: cssVar("--text-tertiary"),
                            fontSize: 13,
                            fontWeight: "normal"
                        }
                    }
                });
                return;
            }
            var nodes = data.nodes.map(function (name) {
                return { name: name, symbolSize: 14, itemStyle: { color: "#6366f1" } };
            });
            var links = data.edges.map(function (edge) {
                return { source: edge.source, target: edge.target };
            });
            chart.setOption({
                tooltip: {},
                series: [{
                    type: "graph",
                    layout: "force",
                    roam: true,
                    draggable: true,
                    data: nodes,
                    links: links,
                    label: {
                        show: true,
                        position: "right",
                        fontSize: 10,
                        color: cssVar("--text-secondary")
                    },
                    lineStyle: { color: cssVar("--border-strong"), curveness: 0.15 },
                    force: { repulsion: 80, edgeLength: 90 }
                }]
            });
        });
    }

    function debounce(fn, wait) {
        var timer = null;
        return function () {
            var args = arguments;
            clearTimeout(timer);
            timer = setTimeout(function () {
                fn.apply(null, args);
            }, wait);
        };
    }

    function bindControls() {
        document.getElementById("code-search").addEventListener(
            "input",
            debounce(function (event) {
                state.keyword = event.target.value.trim();
                state.page = 1;
                loadTable();
            }, 300)
        );
        document.getElementById("code-sort").addEventListener("change", function (event) {
            state.sort = event.target.value;
            state.page = 1;
            loadTable();
        });
        document.getElementById("code-prev").addEventListener("click", function () {
            if (state.page > 1) {
                state.page -= 1;
                loadTable();
            }
        });
        document.getElementById("code-next").addEventListener("click", function () {
            if (state.page < state.totalPages) {
                state.page += 1;
                loadTable();
            }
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
            loadSummary();
            loadDependencies();
        });
        observer.observe(document.documentElement, {
            attributes: true,
            attributeFilter: ["data-theme"]
        });
    }

    function init() {
        initChart("chart-code-complexity");
        initChart("chart-code-smells");
        initChart("chart-code-top");
        initChart("chart-code-deps");
        bindControls();
        bindResize();
        bindTheme();
        loadSummary();
        loadTable();
        loadDependencies();
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", init);
    } else {
        init();
    }
})();