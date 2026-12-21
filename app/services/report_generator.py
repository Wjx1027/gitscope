"""仓库分析报告生成器（Markdown）。"""

from datetime import datetime

from app.models import Qwerty
from app.services import code_stats, git_stats, issue_analyzer
from app.services.overview_service import get_repo_overview


def _table(headers: list, rows: list) -> str:
    """生成 Markdown 表格。"""
    header_line = "| " + " | ".join(str(item) for item in headers) + " |"
    separator = "| " + " | ".join("---" for _ in headers) + " |"
    body = ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return "\n".join([header_line, separator] + body)


def _format_int(value) -> str:
    return f"{value:,}"


def generate_markdown(repo: Qwerty) -> str:
    """生成完整的仓库分析报告（Markdown 文本）。"""
    overview = get_repo_overview(repo.id)
    trend = git_stats.get_commit_trend(repo.id)
    categories = git_stats.get_category_distribution(repo.id)
    contributors = git_stats.get_contributors(repo.id)
    hot_files = git_stats.get_hot_files(repo.id)
    issue_data = issue_analyzer.get_issue_stats(repo.id)
    code_data = code_stats.get_code_summary(repo.id)

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [
        f"# {repo.name} 开源仓库分析报告",
        "",
        f"- **仓库地址**：{repo.url}",
        f"- **分析时间**：{now}",
        f"- **数据范围**：{overview['first_commit'] or '—'} 至 {overview['last_commit'] or '—'}",
        "- **分析工具**：GitScope（Flask + libcst / ast / radon）",
        "",
        "## 一、仓库总览",
        "",
        _table(
            ["指标", "数值"],
            [
                ["提交总数", _format_int(overview["commit_count"])],
                ["贡献者数量", _format_int(overview["contributor_count"])],
                ["Issue 总数", _format_int(overview["issue_count"])],
                ["Bug 占比", f"{overview['bug_ratio'] * 100:.1f}%"],
                ["扫描代码文件", _format_int(overview["code_files"])],
                ["平均圈复杂度", f"{overview['avg_complexity']:.2f}"],
            ],
        ),
        "",
        "## 二、演化分析",
        "",
        "### 2.1 提交趋势（最近 12 个月）",
        "",
        _table(
            ["月份", "提交数"],
            list(zip(trend["labels"][-12:], trend["commits"][-12:])),
        ),
        "",
        "### 2.2 提交类型分布",
        "",
        _table(["类型", "数量"], list(zip(categories["labels"], categories["values"]))),
        "",
        "### 2.3 贡献者 TOP 10",
        "",
        _table(
            ["排名", "贡献者", "提交数", "分层"],
            [
                [index + 1, item["name"], item["commits"], item["tier"]]
                for index, item in enumerate(contributors["items"][:10])
            ],
        ),
        "",
        f"贡献者总数 {contributors['contributor_count']} 位，"
        f"TOP5 提交集中度 {contributors['top5_share'] * 100:.1f}%。",
        "",
        "### 2.4 文件热度 TOP 10",
        "",
        _table(
            ["排名", "文件", "变更次数"],
            [
                [index + 1, item["path"], item["changes"]]
                for index, item in enumerate(hot_files["items"][:10])
            ],
        ),
        "",
        "## 三、Issue 规律",
        "",
        _table(
            ["指标", "数值"],
            [
                ["Issue 总数", _format_int(issue_data["summary"]["total"])],
                [
                    "开放 / 关闭",
                    f"{issue_data['summary']['open']} / {issue_data['summary']['closed']}",
                ],
                [
                    "Bug 数量（占比）",
                    f"{issue_data['summary']['bug_count']}"
                    f"（{issue_data['summary']['bug_ratio'] * 100:.1f}%）",
                ],
                ["平均评论数", f"{issue_data['summary']['avg_comments']:.2f}"],
                ["平均修复时长", f"{issue_data['summary']['avg_lifecycle_days']:.1f} 天"],
                [
                    "中位修复时长",
                    f"{issue_data['summary']['median_lifecycle_days']:.1f} 天",
                ],
            ],
        ),
        "",
        "## 四、代码健康度",
        "",
        _table(
            ["指标", "数值"],
            [
                ["扫描文件数", _format_int(code_data["summary"]["files"])],
                ["代码总行数", _format_int(code_data["summary"]["total_loc"])],
                ["平均圈复杂度", f"{code_data['summary']['avg_complexity']:.2f}"],
                ["最大圈复杂度", str(code_data["summary"]["max_complexity"])],
                ["坏味道总数", _format_int(code_data["summary"]["smell_count"])],
            ],
        ),
        "",
        "最差文件 TOP 5（按最大圈复杂度）：",
        "",
        _table(
            ["文件", "最大复杂度", "代码行数"],
            [
                [item["path"], item["max_complexity"], item["loc"]]
                for item in code_data["top_files"][:5]
            ],
        ),
        "",
        "## 五、结论与建议",
        "",
    ]

    conclusions = _build_conclusions(overview, contributors, issue_data, code_data)
    lines.extend([f"- {item}" for item in conclusions])
    lines.extend(
        [
            "",
            "---",
            "",
            "*本报告由 GitScope 自动生成，数据来源于仓库 Git 历史、GitHub Issue 与源码静态扫描。*",
        ]
    )
    return "\n".join(lines)


def _build_conclusions(overview: dict, contributors: dict, issue_data: dict, code_data: dict) -> list:
    """基于统计指标生成规则化结论与建议。"""
    conclusions = []
    if overview["commit_count"] == 0:
        conclusions.append("尚未完成 Git 分析，建议先执行仓库分析。")
    else:
        conclusions.append(
            f"仓库共有 {overview['commit_count']:,} 条提交、"
            f"{overview['contributor_count']:,} 位贡献者，"
            f"时间跨度自 {overview['first_commit']} 至 {overview['last_commit']}。"
        )

    top5_share = contributors.get("top5_share", 0)
    if top5_share >= 0.5:
        conclusions.append(
            f"贡献者集中度较高（TOP5 占 {top5_share * 100:.1f}%），"
            "项目存在一定的巴士因子风险。"
        )
    else:
        conclusions.append("贡献者分布相对分散，社区参与度较好。")

    if issue_data["summary"]["total"] > 0:
        conclusions.append(
            f"Issue 中位修复时长为 {issue_data['summary']['median_lifecycle_days']:.1f} 天，"
            f"Bug 占比 {issue_data['summary']['bug_ratio'] * 100:.1f}%。"
        )
    else:
        conclusions.append("尚未采集 Issue 数据，建议执行 Issue 采集以评估缺陷响应能力。")

    if code_data["summary"]["files"] > 0:
        conclusions.append(
            f"代码扫描覆盖 {code_data['summary']['files']} 个文件，"
            f"平均圈复杂度 {code_data['summary']['avg_complexity']:.2f}，"
            f"共发现 {code_data['summary']['smell_count']} 处坏味道，"
            "建议优先重构复杂度最高的文件。"
        )
    else:
        conclusions.append("尚未执行代码健康度扫描，建议扫描后评估代码质量。")
    return conclusions