"""代码健康度统计查询。"""

import json
from collections import Counter

from app.models import AnalysisSnapshot, CodeMetric


def get_code_summary(repo_id: int) -> dict:
    """汇总代码健康度指标、复杂度分布与最差文件。"""
    metrics = CodeMetric.query.filter_by(repo_id=repo_id).all()
    if not metrics:
        return {
            "summary": {
                "files": 0,
                "total_loc": 0,
                "avg_complexity": 0,
                "max_complexity": 0,
                "smell_count": 0,
            },
            "complexity": {"labels": ["1-5", "6-10", "11-20", ">20"], "values": [0, 0, 0, 0]},
            "smells": {"labels": [], "values": []},
            "top_files": [],
        }

    smell_counts = Counter()
    for metric in metrics:
        try:
            smells = json.loads(metric.smells or "[]")
        except json.JSONDecodeError:
            smells = []
        for smell in smells:
            smell_counts[smell.get("type", "other")] += 1

    histogram_values = [0, 0, 0, 0]
    for metric in metrics:
        value = metric.max_complexity
        if value <= 5:
            histogram_values[0] += 1
        elif value <= 10:
            histogram_values[1] += 1
        elif value <= 20:
            histogram_values[2] += 1
        else:
            histogram_values[3] += 1

    top_files = sorted(
        metrics, key=lambda item: (item.max_complexity, item.loc), reverse=True
    )[:10]

    return {
        "summary": {
            "files": len(metrics),
            "total_loc": sum(metric.loc for metric in metrics),
            "avg_complexity": round(
                sum(metric.avg_complexity for metric in metrics) / len(metrics), 2
            ),
            "max_complexity": max(metric.max_complexity for metric in metrics),
            "smell_count": sum(smell_counts.values()),
        },
        "complexity": {"labels": ["1-5", "6-10", "11-20", ">20"], "values": histogram_values},
        "smells": {
            "labels": list(smell_counts.keys()),
            "values": list(smell_counts.values()),
        },
        "top_files": [
            {
                "path": metric.file_path,
                "max_complexity": metric.max_complexity,
                "loc": metric.loc,
            }
            for metric in top_files
        ],
    }


def get_code_files(
    repo_id: int,
    sort: str = "complexity",
    page: int = 1,
    per_page: int = 50,
    keyword: str = "",
) -> dict:
    """分页查询文件级代码指标。"""
    query = CodeMetric.query.filter_by(repo_id=repo_id)
    if keyword:
        query = query.filter(CodeMetric.file_path.contains(keyword))

    if sort == "loc":
        query = query.order_by(CodeMetric.loc.desc())
    elif sort == "name":
        query = query.order_by(CodeMetric.file_path.asc())
    else:
        query = query.order_by(CodeMetric.max_complexity.desc(), CodeMetric.loc.desc())

    total = query.count()
    page = max(page, 1)
    per_page = min(max(per_page, 1), 200)
    metrics = query.offset((page - 1) * per_page).limit(per_page).all()

    items = []
    for metric in metrics:
        try:
            smell_count = len(json.loads(metric.smells or "[]"))
        except json.JSONDecodeError:
            smell_count = 0
        items.append(
            {
                "path": metric.file_path,
                "loc": metric.loc,
                "logical_loc": metric.logical_loc,
                "func_count": metric.func_count,
                "class_count": metric.class_count,
                "avg_complexity": metric.avg_complexity,
                "max_complexity": metric.max_complexity,
                "smell_count": smell_count,
            }
        )

    return {"total": total, "page": page, "per_page": per_page, "items": items}


def get_code_dependencies(repo_id: int) -> dict:
    """读取最近一次扫描生成的模块依赖图数据。"""
    snapshot = (
        AnalysisSnapshot.query.filter_by(repo_id=repo_id)
        .order_by(AnalysisSnapshot.id.desc())
        .first()
    )
    if snapshot is None:
        return {"nodes": [], "edges": []}
    try:
        metrics = json.loads(snapshot.metrics_json or "{}")
    except json.JSONDecodeError:
        return {"nodes": [], "edges": []}
    edges = metrics.get("code", {}).get("dependencies", [])
    nodes = sorted({edge["source"] for edge in edges} | {edge["target"] for edge in edges})
    return {"nodes": nodes, "edges": edges}