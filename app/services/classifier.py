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
    ("fix", re.compile(r"\b(fix|bug|hotfix)\b|修复", re.IGNORECASE)),
    ("feat", re.compile(r"\b(add|new|support|feature)\b|新增|支持|实现", re.IGNORECASE)),
    ("docs", re.compile(r"\b(doc|docs|readme)\b|文档", re.IGNORECASE)),
    ("refactor", re.compile(r"\brefactor\b|重构", re.IGNORECASE)),
    ("test", re.compile(r"\b(test|tests)\b|测试", re.IGNORECASE)),
    ("chore", re.compile(r"\b(chore|build|release)\b|版本|依赖", re.IGNORECASE)),
]


def classify_commit_message(message: str) -> str:
    """将提交信息归类，返回分类标识。"""
    text = (message or "").strip()
    if not text:
        return "other"

    subject = text.splitlines()[0]
    match = CONVENTIONAL_PATTERN.match(subject)
    if match:
        return TYPE_MAP.get(match.group("type").lower(), "other")

    for category, pattern in KEYWORD_RULES:
        if pattern.search(subject):
            return category
    return "other"