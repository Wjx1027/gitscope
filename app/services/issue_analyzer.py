"""GitHub Issue 采集与规律统计。"""

import json
import re
import subprocess
import time
import urllib.parse
from collections import defaultdict
from datetime import datetime, timezone
from typing import Callable, Optional

from flask import current_app

from app.models import Issue, Qwerty, db

ProgressCallback = Callable[[int, str], None]

GITHUB_API_BASE = "https://api.github.com"
PER_PAGE = 100
MAX_PAGES = 100


class IssueAnalyzeError(RuntimeError):
    """Issue 采集或分析失败。"""


def _repo_slug(url: str) -> tuple:
    """从仓库 URL 中解析 owner 与 repo 名称。"""
    parts = url.rstrip("/").split("/")
    if len(parts) < 2:
        raise IssueAnalyzeError(f"无法从 URL 解析仓库标识：{url}")
    return parts[-2], parts[-1]


def _parse_datetime(value: Optional[str]) -> Optional[datetime]:
    """解析 GitHub 的时间字段（ISO 8601，带 Z 后缀）。"""
    if not value:
        return None
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed.astimezone(timezone.utc).replace(tzinfo=None)


def _github_headers() -> dict:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "GitScope-CourseProject",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = current_app.config.get("GITHUB_TOKEN", "")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


class _CurlResponse:
    """封装 curl 子进程返回的 HTTP 响应。"""

    def __init__(self, status_code: int, text: str, headers: Optional[dict] = None):
        self.status_code = status_code
        self.text = text
        self.headers = headers or {}

    def json(self):
        return json.loads(self.text)


def _parse_headers(raw_headers: str) -> dict:
    """解析 HTTP 响应头为小写键字典。"""
    headers = {}
    for line in raw_headers.replace("\r\n", "\n").split("\n"):
        if ":" in line:
            key, value = line.split(":", 1)
            headers[key.strip().lower()] = value.strip()
    return headers


def _next_link(headers: dict) -> Optional[str]:
    """提取 Link 头中的下一页 URL（支持 cursor 分页）。"""
    link_value = headers.get("link", "")
    match = re.search(r'<([^>]+)>;\s*rel="next"', link_value)
    return match.group(1) if match else None


def _get_page(
    api_url: str,
    headers: dict,
    params: Optional[dict],
    timeout: int,
    retries: int = 3,
):
    """请求一页 Issue。

    使用 curl 子进程发送请求：部分网络环境下 Python TLS 连接会被远端重置，
    而系统 curl 可正常访问 GitHub API。
    """
    url = api_url
    if params:
        url = f"{api_url}?{urllib.parse.urlencode(params)}"
    command = ["curl", "-sS", "-D", "-", "--max-time", str(timeout), "-w", "\n%{http_code}"]
    for key, value in headers.items():
        command.extend(["-H", f"{key}: {value}"])
    command.append(url)

    last_error = None
    for attempt in range(retries):
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if result.returncode != 0:
                last_error = (result.stderr or "").strip() or f"curl exit {result.returncode}"
            else:
                body_and_status = result.stdout.rpartition("\n")
                body_and_headers = body_and_status[0]
                status_code = int(body_and_status[2].strip() or "0")
                raw_headers, _, body = body_and_headers.replace("\r\n", "\n").partition("\n\n")
                response = _CurlResponse(status_code, body, _parse_headers(raw_headers))
                if status_code < 500:
                    return response
                last_error = f"HTTP {status_code}"
        except (OSError, ValueError) as exc:
            last_error = str(exc)
        time.sleep(1.5 * (attempt + 1))
    raise IssueAnalyzeError(f"GitHub API 请求失败（已重试 {retries} 次）：{last_error}")


def fetch_issues(repo: Qwerty, progress: Optional[ProgressCallback] = None) -> dict:
    """从 GitHub API 全量拉取 Issue（排除 PR）并写入数据库。"""
    owner, name = _repo_slug(repo.url)
    api_url = f"{GITHUB_API_BASE}/repos/{owner}/{name}/issues"
    headers = _github_headers()
    timeout = current_app.config.get("GITHUB_API_TIMEOUT", 20)

    # 全量重建，保证 open/closed 状态与远端一致
    Issue.query.filter_by(repo_id=repo.id).delete(synchronize_session=False)
    db.session.commit()

    saved = 0
    page = 0
    next_url = api_url
    params = {
        "state": "all",
        "per_page": PER_PAGE,
        "sort": "created",
        "direction": "asc",
    }
    while next_url and page < MAX_PAGES:
        page += 1
        response = _get_page(next_url, headers, params, timeout)

        if response.status_code == 403:
            raise IssueAnalyzeError(
                "GitHub API 限速或无权访问，请稍后重试，或在 .env 中配置 GITHUB_TOKEN"
            )
        if response.status_code != 200:
            raise IssueAnalyzeError(
                f"GitHub API 返回 {response.status_code}：{response.text[:200]}"
            )

        items = response.json()
        if not items:
            break

        for item in items:
            if "pull_request" in item:
                continue
            label_names = [label.get("name", "") for label in item.get("labels", [])]
            created_at = _parse_datetime(item.get("created_at"))
            closed_at = _parse_datetime(item.get("closed_at"))
            lifecycle_hours = None
            if created_at and closed_at:
                lifecycle_hours = round((closed_at - created_at).total_seconds() / 3600, 2)
            db.session.add(
                Issue(
                    repo_id=repo.id,
                    number=item["number"],
                    title=item.get("title") or "",
                    state=item.get("state") or "open",
                    labels=json.dumps(label_names, ensure_ascii=False),
                    is_bug=any("bug" in label.lower() for label in label_names),
                    comments_count=item.get("comments") or 0,
                    created_at=created_at,
                    closed_at=closed_at,
                    lifecycle_hours=lifecycle_hours,
                )
            )
            saved += 1

        db.session.commit()
        if progress:
            progress(min(90, 15 + page * 3), f"已采集 {saved} 条 Issue")
        next_url = _next_link(response.headers)
        params = None

    return {"issues": saved, "pages": page}


def _percentile(values: list, percent: float) -> float:
    """简单百分位计算（线性插值）。"""
    if not values:
        return 0.0
    ordered = sorted(values)
    position = (len(ordered) - 1) * percent / 100
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def get_issue_stats(repo_id: int) -> dict:
    """汇总 Issue 规律指标，供页面与报告使用。"""
    issues = Issue.query.filter_by(repo_id=repo_id).all()
    if not issues:
        return {
            "summary": {
                "total": 0,
                "open": 0,
                "closed": 0,
                "bug_count": 0,
                "bug_ratio": 0,
                "avg_comments": 0,
                "avg_lifecycle_days": 0,
                "median_lifecycle_days": 0,
                "p90_lifecycle_days": 0,
            },
            "monthly": {"labels": [], "created": [], "closed": []},
            "labels": {"labels": [], "values": []},
            "lifecycle": {"labels": ["<1天", "1-7天", "7-30天", "30-90天", ">90天"], "values": [0] * 5},
            "state": {"open": 0, "closed": 0},
        }

    total = len(issues)
    open_count = sum(1 for issue in issues if issue.state == "open")
    closed_count = total - open_count
    bug_count = sum(1 for issue in issues if issue.is_bug)
    total_comments = sum(issue.comments_count for issue in issues)
    lifecycles = [issue.lifecycle_hours for issue in issues if issue.lifecycle_hours is not None]

    summary = {
        "total": total,
        "open": open_count,
        "closed": closed_count,
        "bug_count": bug_count,
        "bug_ratio": round(bug_count / total, 4) if total else 0,
        "avg_comments": round(total_comments / total, 2) if total else 0,
        "avg_lifecycle_days": round(sum(lifecycles) / len(lifecycles) / 24, 2) if lifecycles else 0,
        "median_lifecycle_days": round(_percentile(lifecycles, 50) / 24, 2) if lifecycles else 0,
        "p90_lifecycle_days": round(_percentile(lifecycles, 90) / 24, 2) if lifecycles else 0,
    }

    monthly_created = defaultdict(int)
    monthly_closed = defaultdict(int)
    for issue in issues:
        if issue.created_at:
            monthly_created[issue.created_at.strftime("%Y-%m")] += 1
        if issue.closed_at:
            monthly_closed[issue.closed_at.strftime("%Y-%m")] += 1
    months = sorted(set(monthly_created) | set(monthly_closed))

    label_counts = defaultdict(int)
    for issue in issues:
        try:
            label_names = json.loads(issue.labels or "[]")
        except json.JSONDecodeError:
            label_names = []
        for label in label_names:
            label_counts[label] += 1
    top_labels = sorted(label_counts.items(), key=lambda item: item[1], reverse=True)[:15]

    buckets = [0, 0, 0, 0, 0]
    for hours in lifecycles:
        days = hours / 24
        if days < 1:
            buckets[0] += 1
        elif days < 7:
            buckets[1] += 1
        elif days < 30:
            buckets[2] += 1
        elif days < 90:
            buckets[3] += 1
        else:
            buckets[4] += 1

    return {
        "summary": summary,
        "monthly": {
            "labels": months,
            "created": [monthly_created.get(month, 0) for month in months],
            "closed": [monthly_closed.get(month, 0) for month in months],
        },
        "labels": {
            "labels": [item[0] for item in top_labels],
            "values": [item[1] for item in top_labels],
        },
        "lifecycle": {
            "labels": ["<1天", "1-7天", "7-30天", "30-90天", ">90天"],
            "values": buckets,
        },
        "state": {"open": open_count, "closed": closed_count},
    }


def fetch_and_analyze_issues(repo: Qwerty, progress: Optional[ProgressCallback] = None) -> dict:
    """完整 Issue 采集流程。"""
    if progress:
        progress(5, "正在连接 GitHub API")
    summary = fetch_issues(repo, progress)
    if progress:
        progress(95, "正在汇总 Issue 统计")
    return summary