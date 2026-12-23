/* 多仓库对比页面 */
(function () {
    "use strict";

    var chart = null;

    function cssVar(name) {
        return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    }

    function escapeHtml(text) {
        var div = document.createElement("div");
        div.textContent = text;
        return div.innerHTML;
    }

    function renderTable(items) {
        var metrics = [
            ["提交总数", "commit_count"],
            ["贡献者", "contributor_count"],
            ["Issue 总数", "issue_count"],
            ["Bug 占比", "bug_ratio", "percent"],
            ["代码文件", "code_files"],
            ["代码总行数", "total_loc"],
            ["平均复杂度", "avg_complexity"],
            ["坏味道", "smell_count"]
        ];
        var html =
            "<thead><tr><th>指标</th>" +
            items.map(function (item) {
                return "<th>" + escapeHtml(item.name) + "</th>";
            }).join("") +
            "</tr></thead><tbody>";
        metrics.forEach(function (metric) {
            html += "<tr><td>" + metric[0] + "</td>";
            items.forEach(function (item) {
                var value = item[metric[1]];
                if (metric[2] === "percent") {
                    value = (value * 100).toFixed(1) + "%";
                } else if (
                    typeof value === "number" &&
                    ["commit_count", "contributor_count", "issue_count", "code_files", "total_loc", "smell_count"].indexOf(metric[1]) >= 0
                ) {
                    value = value.toLocaleString();
                }
                html += "<td>" + value + "</td>";
            });
            html += "</tr>";
        });
        html += "</tbody>";
        document.getElementById("compare-table").innerHTML = html;
    }

    function renderRadar(items) {
        var keys = ["commit_count", "contributor_count", "issue_count", "code_files", "smell_count"];
        var maxValues = {};
        keys.forEach(function (key) {
            maxValues[key] = Math.max.apply(null, items.map(function (item) { return item[key] || 0; })) || 1;
        });
        var indicators = [
            { name: "提交数", max: 100 },
            { name: "贡献者", max: 100 },
            { name: "Issue", max: 100 },
            { name: "代码文件", max: 100 },
            { name: "坏味道", max: 100 }
        ];
        var seriesData = items.map(function (item) {
            return {
                name: item.name,
                value: keys.map(function (key) {
                    return Math.round((item[key] / maxValues[key]) * 100);
                })
            };
        });
        if (!chart) {
            chart = echarts.init(document.getElementById("chart-compare-radar"));
        }
        chart.setOption({
            tooltip: {},
            legend: { bottom: 0, textStyle: { color: cssVar("--text-secondary") } },
            radar: {
                indicator: indicators,
                axisName: { color: cssVar("--text-secondary") },
                splitLine: { lineStyle: { color: cssVar("--border") } },
                splitArea: { show: false }
            },
            series: [{ type: "radar", data: seriesData }]
        });
    }

    function loadCompare() {
        var ids = Array.prototype.slice
            .call(document.querySelectorAll("#compare-selector input:checked"))
            .map(function (checkbox) { return checkbox.value; })
            .slice(0, 4);
        if (!ids.length) {
            alert("请至少选择一个仓库");
            return;
        }
        fetch(window.GITSCOPE_COMPARE_URL + "?ids=" + ids.join(","))
            .then(function (response) { return response.json(); })
            .then(function (payload) {
                if (payload.code !== 0) {
                    throw new Error(payload.message || "接口错误");
                }
                renderTable(payload.data.items);
                renderRadar(payload.data.items);
            })
            .catch(function (error) {
                console.error("对比失败", error);
            });
    }

    function init() {
        document.getElementById("compare-btn").addEventListener("click", loadCompare);
        window.addEventListener("resize", function () {
            if (chart) {
                chart.resize();
            }
        });
        var observer = new MutationObserver(function () {
            if (chart) {
                loadCompare();
            }
        });
        observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
        if (document.querySelectorAll("#compare-selector input:checked").length) {
            loadCompare();
        }
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", init);
    } else {
        init();
    }
})();