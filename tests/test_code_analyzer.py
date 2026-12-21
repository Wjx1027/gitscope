"""代码健康度扫描测试。"""

import json

import pytest

from app import create_app
from app.config import Config
from app.models import CodeMetric, Qwerty, db
from app.services.code_analyzer import CodeAnalyzeError, scan_repo


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


@pytest.fixture()
def app(tmp_path):
    class DynamicConfig(TestConfig):
        DATA_DIR = tmp_path
        REPO_DIR = tmp_path / "repos"

    application = create_app(DynamicConfig)
    yield application
    with application.app_context():
        db.drop_all()


@pytest.fixture()
def sample_repo(tmp_path):
    root = tmp_path / "sample"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "__init__.py").write_text("", encoding="utf-8")

    long_function = "def big(a, b, c, d, e, f):\n"
    long_function += "".join(f"    x{i} = {i}\n" for i in range(55))
    long_function += "    return a\n"

    nested = (
        "def nested(x):\n"
        "    if x:\n"
        "        if x:\n"
        "            if x:\n"
        "                if x:\n"
        "                    if x:\n"
        "                        return 1\n"
        "    return 0\n"
    )
    (root / "pkg" / "core.py").write_text(long_function + "\n" + nested, encoding="utf-8")
    (root / "pkg" / "util.py").write_text(
        "from pkg.core import big\n\n\ndef helper():\n    return 1\n",
        encoding="utf-8",
    )
    (root / "tests").mkdir()
    (root / "tests" / "test_x.py").write_text("def test(): pass\n", encoding="utf-8")
    (root / "broken.py").write_text("def broken(:\n", encoding="utf-8")
    return root


def test_scan_repo_metrics_and_smells(app, sample_repo):
    """扫描应排除测试目录与语法错误文件，并识别三类坏味道。"""
    with app.app_context():
        repo = Qwerty(name="sample", url="https://github.com/test/sample", status="done")
        repo.local_path = str(sample_repo)
        db.session.add(repo)
        db.session.commit()

        summary = scan_repo(repo)

        assert summary["files"] == 3
        metrics = {
            metric.file_path: metric
            for metric in CodeMetric.query.filter_by(repo_id=repo.id).all()
        }
        assert set(metrics) == {"pkg/__init__.py", "pkg/core.py", "pkg/util.py"}

        core = metrics["pkg/core.py"]
        smell_types = {smell["type"] for smell in json.loads(core.smells)}
        assert "long_function" in smell_types
        assert "too_many_params" in smell_types
        assert "deep_nesting" in smell_types
        assert core.max_complexity >= 1


def test_scan_requires_local_clone(app):
    """未克隆仓库时扫描应报错。"""
    with app.app_context():
        repo = Qwerty(name="x", url="https://github.com/x/x", status="pending")
        db.session.add(repo)
        db.session.commit()

        with pytest.raises(CodeAnalyzeError):
            scan_repo(repo)