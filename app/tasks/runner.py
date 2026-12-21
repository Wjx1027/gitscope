"""后台分析任务调度器。"""

from concurrent.futures import ThreadPoolExecutor

from flask import Flask

from app.models import AnalysisTask, Qwerty, db, utcnow
from app.services.code_analyzer import scan_repo
from app.services.git_analyzer import analyze_repo
from app.services.issue_analyzer import fetch_and_analyze_issues


class TaskRunner:
    """基于线程池的简单任务调度器（单机场景足够）。"""

    def __init__(self, max_workers: int = 2):
        self._executor = ThreadPoolExecutor(
            max_workers=max_workers, thread_name_prefix="gitscope-task"
        )
        self._app: Flask | None = None

    def init_app(self, app: Flask) -> None:
        self._app = app

    def submit(self, repo_id: int, task_type: str = "git_parse") -> int:
        """创建任务记录并提交到线程池，返回任务 ID。"""
        app = self._require_app()
        with app.app_context():
            task = AnalysisTask(repo_id=repo_id, task_type=task_type, status="queued")
            db.session.add(task)
            db.session.commit()
            task_id = task.id

        self._executor.submit(self._run, task_id, repo_id, task_type)
        return task_id

    def _run(self, task_id: int, repo_id: int, task_type: str) -> None:
        app = self._require_app()
        with app.app_context():
            task = db.session.get(AnalysisTask, task_id)
            repo = db.session.get(Qwerty, repo_id)
            if task is None or repo is None:
                return

            task.status = "running"
            task.started_at = utcnow()
            task.progress = 1
            task.message = "任务开始"
            if task_type == "git_parse":
                repo.status = "analyzing"
                repo.error_message = None
            db.session.commit()

            def progress(percent: int, message: str) -> None:
                task.progress = percent
                task.message = message
                db.session.commit()

            try:
                if task_type == "issue_fetch":
                    summary = fetch_and_analyze_issues(repo, progress)
                    task.status = "success"
                    task.progress = 100
                    task.message = f"采集完成：{summary['issues']} 条 Issue"
                    task.finished_at = utcnow()
                    db.session.commit()
                elif task_type == "code_scan":
                    summary = scan_repo(repo, progress)
                    task.status = "success"
                    task.progress = 100
                    task.message = (
                        f"扫描完成：{summary['files']} 个文件，{summary['smells']} 处坏味道"
                    )
                    task.finished_at = utcnow()
                    db.session.commit()
                else:
                    summary = analyze_repo(repo, progress)
                    task.status = "success"
                    task.progress = 100
                    task.message = (
                        f"分析完成：{summary['commits']} 条提交，"
                        f"{summary['contributors']} 位贡献者"
                    )
                    task.finished_at = utcnow()
                    repo.status = "done"
                    repo.analyzed_at = utcnow()
                    db.session.commit()
            except Exception as exc:
                db.session.rollback()
                task = db.session.get(AnalysisTask, task_id)
                repo = db.session.get(Qwerty, repo_id)
                if task is not None:
                    task.status = "failed"
                    task.message = str(exc)
                    task.finished_at = utcnow()
                if repo is not None and task_type == "git_parse":
                    repo.status = "failed"
                    repo.error_message = str(exc)
                db.session.commit()

    def _require_app(self) -> Flask:
        if self._app is None:
            raise RuntimeError("TaskRunner 尚未初始化")
        return self._app


task_runner = TaskRunner()