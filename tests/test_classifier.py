"""提交信息分类器测试。"""

import pytest

from app.services.classifier import classify_commit_message


@pytest.mark.parametrize(
    "message,expected",
    [
        ("feat: add new API", "feat"),
        ("feat(core): support async mode", "feat"),
        ("feature: something new", "feat"),
        ("fix: handle empty input", "fix"),
        ("fix(parser): correct offset", "fix"),
        ("hotfix: crash on startup", "fix"),
        ("docs: update README", "docs"),
        ("doc: typo fix", "docs"),
        ("refactor: split module", "refactor"),
        ("test: add coverage", "test"),
        ("tests: more cases", "test"),
        ("chore: bump deps", "chore"),
        ("build: update config", "chore"),
        ("ci: add workflow", "chore"),
        ("Fix crash when input empty", "fix"),
        ("新增配置解析功能", "feat"),
        ("修复登录问题", "fix"),
        ("Merge branch 'main'", "other"),
        ("Merge pull request #1 from owner/docs", "other"),
        ("Bump dependency version", "chore"),
        ("Rename old module", "refactor"),
        ("Fixed a typo", "docs"),
        ("allow local packages", "feat"),
        ("", "other"),
        ("random commit message", "other"),
        ("address some concerns", "other"),
    ],
)
def test_classify_commit_message(message, expected):
    """规则分类器对典型提交信息的分类结果。"""
    assert classify_commit_message(message) == expected