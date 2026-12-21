"""GitScope 数据库模型。

按照课程考核要求，系统核心实体“被分析仓库（Repository）”
命名为 Qwerty，对应数据库表 qwerty。
"""

from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def utcnow() -> datetime:
    """返回不带时区信息的 UTC 时间，统一入库格式。"""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Qwerty(db.Model):
    """被分析的开源仓库实体（课程要求命名）。

    对应数据库表 qwerty，是系统的核心实体，其余业务表
    均通过 repo_id 外键关联本表。
    """

    __tablename__ = "qwerty"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    url = db.Column(db.String(512), nullable=False, unique=True)
    local_path = db.Column(db.String(512))
    default_branch = db.Column(db.String(64), nullable=False, default="main")
    description = db.Column(db.Text)
    stars = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(32), nullable=False, default="pending", index=True)
    error_message = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    analyzed_at = db.Column(db.DateTime)

    commits = db.relationship(
        "Commit", back_populates="repo", cascade="all, delete-orphan", passive_deletes=True
    )
    contributors = db.relationship(
        "Contributor", back_populates="repo", cascade="all, delete-orphan", passive_deletes=True
    )
    issues = db.relationship(
        "Issue", back_populates="repo", cascade="all, delete-orphan", passive_deletes=True
    )
    code_metrics = db.relationship(
        "CodeMetric", back_populates="repo", cascade="all, delete-orphan", passive_deletes=True
    )
    tasks = db.relationship(
        "AnalysisTask", back_populates="repo", cascade="all, delete-orphan", passive_deletes=True
    )
    snapshots = db.relationship(
        "AnalysisSnapshot", back_populates="repo", cascade="all, delete-orphan", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"<Qwerty {self.name} ({self.status})>"


class Commit(db.Model):
    """Git 提交记录。"""

    __tablename__ = "commit"
    __table_args__ = (
        db.UniqueConstraint("repo_id", "hash", name="uq_commit_repo_hash"),
        db.Index("ix_commit_repo_time", "repo_id", "committed_at"),
        db.Index("ix_commit_repo_category", "repo_id", "category"),
        db.Index("ix_commit_repo_author", "repo_id", "author_email"),
    )

    id = db.Column(db.Integer, primary_key=True)
    repo_id = db.Column(db.Integer, db.ForeignKey("qwerty.id", ondelete="CASCADE"), nullable=False)
    hash = db.Column(db.String(64), nullable=False)
    author_name = db.Column(db.String(128), nullable=False)
    author_email = db.Column(db.String(256), nullable=False)
    committed_at = db.Column(db.DateTime, nullable=False)
    message = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(32), nullable=False, default="other")
    insertions = db.Column(db.Integer, nullable=False, default=0)
    deletions = db.Column(db.Integer, nullable=False, default=0)
    files_changed = db.Column(db.Integer, nullable=False, default=0)

    repo = db.relationship("Qwerty", back_populates="commits")
    files = db.relationship(
        "CommitFile", back_populates="commit", cascade="all, delete-orphan", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"<Commit {self.hash[:8]}>"


class CommitFile(db.Model):
    """单次提交中的文件变更明细。"""

    __tablename__ = "commit_file"
    __table_args__ = (
        db.Index("ix_commit_file_commit", "commit_id"),
        db.Index("ix_commit_file_path", "file_path"),
    )

    id = db.Column(db.Integer, primary_key=True)
    commit_id = db.Column(db.Integer, db.ForeignKey("commit.id", ondelete="CASCADE"), nullable=False)
    file_path = db.Column(db.String(1024), nullable=False)
    change_type = db.Column(db.String(8), nullable=False, default="M")
    insertions = db.Column(db.Integer, nullable=False, default=0)
    deletions = db.Column(db.Integer, nullable=False, default=0)

    commit = db.relationship("Commit", back_populates="files")


class Contributor(db.Model):
    """贡献者统计（按邮箱去重）。"""

    __tablename__ = "contributor"
    __table_args__ = (
        db.UniqueConstraint("repo_id", "email", name="uq_contributor_repo_email"),
        db.Index("ix_contributor_repo_count", "repo_id", "commits_count"),
    )

    id = db.Column(db.Integer, primary_key=True)
    repo_id = db.Column(db.Integer, db.ForeignKey("qwerty.id", ondelete="CASCADE"), nullable=False)
    name = db.Column(db.String(128), nullable=False)
    email = db.Column(db.String(256), nullable=False)
    commits_count = db.Column(db.Integer, nullable=False, default=0)
    first_commit_at = db.Column(db.DateTime)
    last_commit_at = db.Column(db.DateTime)
    tier = db.Column(db.String(16), nullable=False, default="edge")

    repo = db.relationship("Qwerty", back_populates="contributors")


class Issue(db.Model):
    """GitHub Issue/缺陷报告。"""

    __tablename__ = "issue"
    __table_args__ = (
        db.UniqueConstraint("repo_id", "number", name="uq_issue_repo_number"),
        db.Index("ix_issue_repo_created", "repo_id", "created_at"),
        db.Index("ix_issue_repo_state", "repo_id", "state"),
    )

    id = db.Column(db.Integer, primary_key=True)
    repo_id = db.Column(db.Integer, db.ForeignKey("qwerty.id", ondelete="CASCADE"), nullable=False)
    number = db.Column(db.Integer, nullable=False)
    title = db.Column(db.Text, nullable=False)
    state = db.Column(db.String(16), nullable=False, default="open")
    labels = db.Column(db.Text, nullable=False, default="[]")
    is_bug = db.Column(db.Boolean, nullable=False, default=False)
    comments_count = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False)
    closed_at = db.Column(db.DateTime)
    lifecycle_hours = db.Column(db.Float)

    repo = db.relationship("Qwerty", back_populates="issues")


class CodeMetric(db.Model):
    """文件级代码健康度指标。"""

    __tablename__ = "code_metric"
    __table_args__ = (
        db.UniqueConstraint("repo_id", "file_path", name="uq_code_metric_repo_file"),
        db.Index("ix_code_metric_repo_complexity", "repo_id", "max_complexity"),
    )

    id = db.Column(db.Integer, primary_key=True)
    repo_id = db.Column(db.Integer, db.ForeignKey("qwerty.id", ondelete="CASCADE"), nullable=False)
    file_path = db.Column(db.String(1024), nullable=False)
    loc = db.Column(db.Integer, nullable=False, default=0)
    logical_loc = db.Column(db.Integer, nullable=False, default=0)
    func_count = db.Column(db.Integer, nullable=False, default=0)
    class_count = db.Column(db.Integer, nullable=False, default=0)
    avg_complexity = db.Column(db.Float, nullable=False, default=0.0)
    max_complexity = db.Column(db.Integer, nullable=False, default=0)
    smells = db.Column(db.Text, nullable=False, default="[]")
    scanned_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    repo = db.relationship("Qwerty", back_populates="code_metrics")


class AnalysisTask(db.Model):
    """后台分析任务状态。"""

    __tablename__ = "analysis_task"
    __table_args__ = (db.Index("ix_analysis_task_repo_status", "repo_id", "status"),)

    id = db.Column(db.Integer, primary_key=True)
    repo_id = db.Column(db.Integer, db.ForeignKey("qwerty.id", ondelete="CASCADE"), nullable=False)
    task_type = db.Column(db.String(32), nullable=False)
    status = db.Column(db.String(16), nullable=False, default="queued")
    progress = db.Column(db.Integer, nullable=False, default=0)
    message = db.Column(db.Text)
    started_at = db.Column(db.DateTime)
    finished_at = db.Column(db.DateTime)

    repo = db.relationship("Qwerty", back_populates="tasks")


class AnalysisSnapshot(db.Model):
    """一次完整分析的汇总指标快照。"""

    __tablename__ = "analysis_snapshot"
    __table_args__ = (db.Index("ix_analysis_snapshot_repo_time", "repo_id", "created_at"),)

    id = db.Column(db.Integer, primary_key=True)
    repo_id = db.Column(db.Integer, db.ForeignKey("qwerty.id", ondelete="CASCADE"), nullable=False)
    metrics_json = db.Column(db.Text, nullable=False)
    params_json = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    repo = db.relationship("Qwerty", back_populates="snapshots")