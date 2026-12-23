"""提交信息分类器（规则引擎）。

分类体系：feat / fix / docs / refactor / test / chore / other。
优先匹配 Conventional Commits 前缀，其次按关键词兜底。
"""

import re

CONVENTIONAL_PATTERN = re.compile(
    r"^(?P<type>feat|feature|fix|bugfix|hotfix|docs?|refactor|tests?|chore|build|ci)"
    r"(?:\([^)]*\))?!?:",
    re.IGNORECASE,
)

MERGE_PATTERN = re.compile(r"^Merge\b", re.IGNORECASE)

TYPE_MAP = {
    "feat": "feat",
    "feature": "feat",
    "fix": "fix",
    "bugfix": "fix",
    "hotfix": "fix",
    "doc": "docs",
    "docs": "docs",
    "refactor": "refactor",
    "test": "test",
    "tests": "test",
    "chore": "chore",
    "build": "chore",
    "ci": "chore",
}

KEYWORD_RULES = [
    ("docs", re.compile(r"\b(docs?|readme|docstrings?|documentation|typo|rst)\b|文档", re.IGNORECASE)),
    ("test", re.compile(r"\b(tests?|pytest)\b|测试", re.IGNORECASE)),
    (
        "chore",
        re.compile(
            r"\b(chore|build|release|version|bump|dependencies?|unpin|tox|sphinx|flit|ci|workflow|pre-commit)\b|依赖|版本",
            re.IGNORECASE,
        ),
    ),
    (
        "refactor",
        re.compile(
            r"\b(refactor|rename|move|drop|remove|removed|simplify|unify|restructure|split|repurpose|performance|cleanup|change)\b|重构",
            re.IGNORECASE,
        ),
    ),
    (
        "fix",
        re.compile(
            r"\b(fix|fixed|bug|hotfix|abort|handle|prevent|avoid|correct|resolve|patch)\b|修复",
            re.IGNORECASE,
        ),
    ),
    (
        "feat",
        re.compile(
            r"\b(add(?:ed|ing)?|new|support|allow|implement|(?:re)?introduce|initial|enable)\b|新增|支持|实现",
            re.IGNORECASE,
        ),
    ),
]

SUBJECT_SPLIT_PATTERN = re.compile(r"[\s:：]+")


def classify_commit_message(message: str) -> str:
    """将提交信息归类，返回分类标识。"""
    text = (message or "").strip()
    if not text:
        return "other"

    subject = text.splitlines()[0]
    if MERGE_PATTERN.match(subject):
        return "other"

    match = CONVENTIONAL_PATTERN.match(subject)
    if match:
        return TYPE_MAP.get(match.group("type").lower(), "other")

    for category, pattern in KEYWORD_RULES:
        if pattern.search(subject):
            return category
    return "other"