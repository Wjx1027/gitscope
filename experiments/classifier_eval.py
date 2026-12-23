"""提交信息分类准确率抽样评估（60 条人工标注样本）。

样本来源：从 Flask 仓库 5,566 条提交中随机抽取 60 条提交信息；
人工标注按 feat / fix / docs / refactor / test / chore / other 七类进行；
规则分类结果与人工标注对比，计算准确率。

运行方式（项目根目录）：
    .venv/Scripts/python.exe experiments/classifier_eval.py
"""

import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from app.services.classifier import classify_commit_message

SAMPLE_PATH = BASE / "课程大作业报告" / "commit_samples.txt"
RESULT_PATH = BASE / "课程大作业报告" / "classifier_eval_results.txt"

# 60 条样本的人工标注结果（按 commit_samples.txt 中的编号顺序）
HUMAN_LABELS = [
    "refactor", "docs", "docs", "refactor", "other", "test", "refactor", "other",
    "other", "docs", "other", "feat", "feat", "other", "fix", "docs", "docs", "docs",
    "docs", "chore", "other", "refactor", "chore", "other", "refactor", "other",
    "refactor", "other", "docs", "other", "fix", "chore", "docs", "refactor", "chore",
    "refactor", "feat", "other", "refactor", "docs", "feat", "other", "feat", "docs",
    "chore", "feat", "chore", "test", "other", "chore", "other", "docs", "other",
    "other", "docs", "other", "chore", "docs", "docs", "other",
]


def evaluate() -> None:
    lines = [
        line for line in SAMPLE_PATH.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    correct = 0
    errors = []
    for index, line in enumerate(lines):
        parts = line.split("\t")
        message = parts[2] if len(parts) >= 3 else ""
        truth = HUMAN_LABELS[index]
        predicted = classify_commit_message(message)
        if predicted == truth:
            correct += 1
        else:
            errors.append((index + 1, truth, predicted, message))

    total = len(lines)
    accuracy = correct / total if total else 0.0
    result_lines = [
        "提交信息分类准确率抽样评估",
        f"样本数：{total}",
        f"正确数：{correct}",
        f"准确率：{accuracy * 100:.1f}%",
        "",
        "错误明细（编号 / 人工标注 / 规则分类 / 提交信息）：",
    ]
    for number, truth, predicted, message in errors:
        result_lines.append(f"{number:02d}\t{truth}\t{predicted}\t{message}")
    report = "\n".join(result_lines)
    RESULT_PATH.write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    evaluate()