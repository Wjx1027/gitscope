"""Git 仓库克隆、提交历史解析与入库。

提交历史通过 ``git log --numstat`` 一次性批量读取，避免逐条提交计算 diff，
在中型仓库（数千提交）上比 PyDriller 遍历快一个数量级。
"""

import os
import shutil
import stat
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

from flask import current_app
from git import Repo as GitRepo

from app.models import Commit, CommitFile, Contributor, Qwerty, db
from app.services.classifier import classify_commit_message

ProgressCallback = Callable[[int, str], None]

GIT_LOG_FORMAT = "__COMMIT__%x00%H%x00%an%x00%ae%x00%aI%x00%s"


class GitAnalyzeError(RuntimeError):
    """Git 解析失败。"""


def repo_local_path(repo: Qwerty) -> Path:
    """返回仓库的本地克隆目录（位于 data/repos 下）。"""
    return Path(current_app.config["REPO_DIR"]).resolve() / f"{repo.id}_{repo.name}"


def _force_remove(path: Path) -> None:
    """强制删除目录（Windows 下 Git 对象文件为只读，需先去掉只读属性）。"""
    if not path.exists():
        return
    for root, dirs, files in os.walk(path):
        for name in dirs + files:
            item = Path(root) / name
            try:
                os.chmod(item, stat.S_IWRITE)
            except OSError:
                pass
    shutil.rmtree(path, ignore_errors=True)


def clone_repo(repo: Qwerty) -> Path:
    """克隆仓库；若本地副本已存在则增量更新。"""
    path = repo_local_path(repo)
    path.parent.mkdir(parents=True, exist_ok=True)

    is_valid_repo = (path / ".git" / "HEAD").exists() and (path / ".git" / "config").exists()
    if is_valid_repo:
        try:
            git_repo = GitRepo(path)
            git_repo.remotes.origin.fetch(prune=True)
            try:
                git_repo.git.reset("--hard", "origin/HEAD")
            except Exception:
                pass
            git_repo.git.clean("-xdf")
        except Exception as exc:
            raise GitAnalyzeError(f"仓库更新失败：{exc}") from exc
    else:
        _force_remove(path)
        try:
            git_repo = GitRepo.clone_from(repo.url, str(path))
        except Exception as exc:
            raise GitAnalyzeError(f"仓库克隆失败：{exc}") from exc

    repo.local_path = str(path)
    try:
        repo.default_branch = git_repo.active_branch.name
    except TypeError:
        repo.default_branch = "main"
    return path


def count_commits(local_path: Path) -> int:
    """统计 HEAD 可达的提交总数。"""
    try:
        output = GitRepo(local_path).git.rev_list("--count", "HEAD")
        return int(output.strip())
    except Exception:
        return 0


def _parse_iso_datetime(value: str) -> datetime:
    """解析 git 的 ISO 8601 作者时间并转为不带时区的 UTC。"""
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return datetime.now(timezone.utc).replace(tzinfo=None)
    if parsed.tzinfo is not None:
        return parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def _read_git_log(local_path: Path, max_commits: int) -> list:
    """批量读取最近 max_commits 条提交及其文件变更。"""
    command = [
        "git",
        "-C",
        str(local_path),
        "log",
        f"--max-count={max_commits}",
        "--numstat",
        "--no-renames",
        f"--pretty=format:{GIT_LOG_FORMAT}",
    ]
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        )
    except subprocess.CalledProcessError as exc:
        raise GitAnalyzeError(f"读取 Git 历史失败：{exc.stderr or exc}") from exc

    records: list = []
    current: Optional[dict] = None
    for line in result.stdout.splitlines():
        if line.startswith("__COMMIT__\x00"):
            if current is not None:
                records.append(current)
            parts = line.split("\x00")
            if len(parts) < 6:
                current = None
                continue
            current = {
                "hash": parts[1],
                "author_name": parts[2] or "unknown",
                "author_email": (parts[3] or "unknown@unknown").lower(),
                "committed_at": _parse_iso_datetime(parts[4]),
                "message": parts[5],
                "insertions": 0,
                "deletions": 0,
                "files": [],
            }
        elif current is not None and line.strip():
            fields = line.split("\t", 2)
            if len(fields) < 3:
                continue
            added, deleted, file_path = fields
            file_path = file_path.replace("\\", "/")
            if not file_path:
                continue
            insertions = int(added) if added.isdigit() else 0
            deletions = int(deleted) if deleted.isdigit() else 0
            current["files"].append(
                {
                    "path": file_path,
                    "change_type": "M",
                    "insertions": insertions,
                    "deletions": deletions,
                }
            )
            current["insertions"] += insertions
            current["deletions"] += deletions

    if current is not None:
        records.append(current)
    return records


def parse_commits(
    repo: Qwerty,
    local_path: Path,
    progress: Optional[ProgressCallback] = None,
) -> dict:
    """解析提交历史并写入数据库，返回概要统计。"""
    max_commits = int(current_app.config["MAX_COMMITS"])
    total_available = count_commits(local_path)

    # 重新分析前清空旧数据，保证结果可复现
    Commit.query.filter_by(repo_id=repo.id).delete(synchronize_session=False)
    Contributor.query.filter_by(repo_id=repo.id).delete(synchronize_session=False)
    db.session.commit()

    if total_available == 0:
        return {"commits": 0, "contributors": 0, "total_available": 0}

    if progress:
        progress(12, "正在读取 Git 历史")
    records = _read_git_log(local_path, max_commits)
    total = len(records)

    contributors: dict = {}
    try:
        for processed, record in enumerate(records, start=1):
            commit_row = Commit(
                repo_id=repo.id,
                hash=record["hash"],
                author_name=record["author_name"],
                author_email=record["author_email"],
                committed_at=record["committed_at"],
                message=record["message"],
                category=classify_commit_message(record["message"]),
                insertions=record["insertions"],
                deletions=record["deletions"],
                files_changed=len(record["files"]),
            )
            db.session.add(commit_row)
            db.session.flush()

            for file_info in record["files"]:
                db.session.add(
                    CommitFile(
                        commit_id=commit_row.id,
                        file_path=file_info["path"],
                        change_type=file_info["change_type"],
                        insertions=file_info["insertions"],
                        deletions=file_info["deletions"],
                    )
                )

            committed_at = record["committed_at"]
            email = record["author_email"]
            info = contributors.get(email)
            if info is None:
                contributors[email] = {
                    "name": record["author_name"],
                    "count": 1,
                    "first": committed_at,
                    "last": committed_at,
                }
            else:
                info["count"] += 1
                if committed_at < info["first"]:
                    info["first"] = committed_at
                if committed_at > info["last"]:
                    info["last"] = committed_at
                    info["name"] = record["author_name"]

            if processed % 500 == 0:
                db.session.commit()
                if progress:
                    percent = 15 + int(processed / total * 75) if total else 90
                    progress(min(percent, 90), f"已写入 {processed}/{total} 条提交")

        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        raise GitAnalyzeError(f"提交解析失败：{exc}") from exc

    _save_contributors(repo.id, contributors, total)
    return {
        "commits": total,
        "contributors": len(contributors),
        "total_available": total_available,
    }


def _save_contributors(repo_id: int, contributors: dict, total_commits: int) -> None:
    """按提交占比划分贡献者层级并入库。"""
    rows = []
    for email, info in contributors.items():
        share = info["count"] / total_commits if total_commits else 0
        if share >= 0.05:
            tier = "core"
        elif share >= 0.01:
            tier = "active"
        else:
            tier = "edge"
        rows.append(
            Contributor(
                repo_id=repo_id,
                name=info["name"],
                email=email,
                commits_count=info["count"],
                first_commit_at=info["first"],
                last_commit_at=info["last"],
                tier=tier,
            )
        )

    if rows:
        db.session.add_all(rows)
        db.session.commit()


def analyze_repo(repo: Qwerty, progress: Optional[ProgressCallback] = None) -> dict:
    """完整分析流程：克隆仓库 + 解析提交历史。"""
    if progress:
        progress(3, "正在克隆仓库")
    local_path = clone_repo(repo)
    db.session.commit()

    if progress:
        progress(10, "开始解析提交历史")
    summary = parse_commits(repo, local_path, progress)

    if progress:
        progress(98, "正在汇总分析结果")
    return summary