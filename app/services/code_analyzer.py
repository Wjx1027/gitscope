"""Python 代码健康度静态扫描（libcst + ast + radon）。"""

import ast
import json
from pathlib import Path
from typing import Callable, Optional

import libcst as cst
from radon.complexity import cc_visit

from app.models import AnalysisSnapshot, CodeMetric, Qwerty, db

ProgressCallback = Callable[[int, str], None]

EXCLUDED_DIRS = {
    "tests",
    "test",
    "docs",
    "doc",
    "examples",
    "example",
    "build",
    "dist",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    ".tox",
}


class CodeAnalyzeError(RuntimeError):
    """代码扫描失败。"""


def _iter_python_files(root: Path):
    """遍历仓库内待扫描的 Python 文件（排除测试、文档、构建目录）。"""
    for path in sorted(root.rglob("*.py")):
        relative = path.relative_to(root)
        directory_parts = {part.lower() for part in relative.parts[:-1]}
        if directory_parts & EXCLUDED_DIRS:
            continue
        if any(part.startswith(".") for part in relative.parts):
            continue
        yield path, relative


def _module_name(relative: Path) -> str:
    parts = list(relative.with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _max_nesting_depth(node, current: int = 0) -> int:
    """计算控制流嵌套深度（if/for/while/with/try）。"""
    depth = current
    for child in ast.iter_child_nodes(node):
        if isinstance(
            child,
            (ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith, ast.Try),
        ):
            depth = max(depth, _max_nesting_depth(child, current + 1))
        elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        else:
            depth = max(depth, _max_nesting_depth(child, current))
    return depth


def _detect_smells(source: str, tree: ast.AST, loc: int) -> list:
    """检测可量化的代码坏味道。"""
    smells = []
    if loc > 500:
        smells.append(
            {"type": "large_file", "line": 1, "detail": f"文件 {loc} 行（>500）"}
        )

    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        end_line = node.end_lineno or node.lineno
        length = end_line - node.lineno + 1
        if length > 50:
            smells.append(
                {
                    "type": "long_function",
                    "line": node.lineno,
                    "detail": f"函数 {node.name} 长 {length} 行（>50）",
                }
            )
        arguments = node.args
        param_count = (
            len(arguments.args) + len(arguments.posonlyargs) + len(arguments.kwonlyargs)
        )
        if param_count > 5:
            smells.append(
                {
                    "type": "too_many_params",
                    "line": node.lineno,
                    "detail": f"函数 {node.name} 有 {param_count} 个参数（>5）",
                }
            )
        depth = _max_nesting_depth(node)
        if depth > 4:
            smells.append(
                {
                    "type": "deep_nesting",
                    "line": node.lineno,
                    "detail": f"函数 {node.name} 嵌套深度 {depth}（>4）",
                }
            )
    return smells


def _extract_imports(tree: ast.AST, package_parts: list) -> list:
    """提取 import 模块名，相对导入按当前包路径还原为完整模块名。"""
    imports = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0:
                if node.module:
                    imports.append(node.module)
                continue
            base_parts = list(package_parts)
            if node.level > 1:
                base_parts = base_parts[: max(0, len(base_parts) - (node.level - 1))]
            if node.module:
                base_parts.extend(node.module.split("."))
            if base_parts:
                imports.append(".".join(base_parts))
    return imports


def analyze_file(root: Path, path: Path) -> Optional[dict]:
    """分析单个 Python 文件；语法错误文件返回 None。"""
    try:
        source = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

    try:
        cst.parse_module(source)
        tree = ast.parse(source)
    except (cst.ParserSyntaxError, SyntaxError):
        return None

    lines = source.splitlines()
    loc = len(lines)
    logical_loc = sum(
        1 for line in lines if line.strip() and not line.strip().startswith("#")
    )
    func_count = sum(
        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) for node in ast.walk(tree)
    )
    class_count = sum(isinstance(node, ast.ClassDef) for node in ast.walk(tree))

    complexities = []
    try:
        complexities = [item.complexity for item in cc_visit(source)]
    except Exception:
        complexities = []

    relative = path.relative_to(root)
    module = _module_name(relative)
    is_package = relative.name == "__init__.py"
    package_parts = module.split(".") if is_package else module.split(".")[:-1]
    return {
        "file_path": relative.as_posix(),
        "module": module,
        "imports": _extract_imports(tree, package_parts),
        "loc": loc,
        "logical_loc": logical_loc,
        "func_count": func_count,
        "class_count": class_count,
        "avg_complexity": round(sum(complexities) / len(complexities), 2)
        if complexities
        else 0.0,
        "max_complexity": max(complexities) if complexities else 0,
        "smells": _detect_smells(source, tree, loc),
    }


def _build_dependencies(results: list, module_names: set) -> list:
    """构建仓库内部模块依赖边（只保留指向仓库内模块的 import）。"""
    edges = set()
    ordered_modules = sorted(module_names, key=len, reverse=True)
    for data in results:
        source_module = data["module"]
        for imported in data["imports"]:
            for module in ordered_modules:
                if imported == module or imported.startswith(module + "."):
                    if module != source_module:
                        edges.add((source_module, module))
                    break
    return [{"source": source, "target": target} for source, target in sorted(edges)]


def scan_repo(repo: Qwerty, progress: Optional[ProgressCallback] = None) -> dict:
    """扫描仓库当前 HEAD 的 Python 源码并写入 code_metric 表。"""
    if not repo.local_path:
        raise CodeAnalyzeError("仓库尚未克隆，请先执行 Git 分析")
    root = Path(repo.local_path)
    if not root.exists():
        raise CodeAnalyzeError(f"仓库目录不存在：{root}")

    files = list(_iter_python_files(root))
    if progress:
        progress(10, f"发现 {len(files)} 个 Python 文件")

    CodeMetric.query.filter_by(repo_id=repo.id).delete(synchronize_session=False)
    db.session.commit()

    results = []
    module_names = set()
    for index, (path, _) in enumerate(files, start=1):
        data = analyze_file(root, path)
        if data is None:
            continue
        results.append(data)
        module_names.add(data["module"])
        if index % 20 == 0:
            db.session.commit()
            if progress:
                percent = 10 + int(index / len(files) * 70) if files else 80
                progress(min(percent, 85), f"已扫描 {index}/{len(files)} 个文件")

    for data in results:
        db.session.add(
            CodeMetric(
                repo_id=repo.id,
                file_path=data["file_path"],
                loc=data["loc"],
                logical_loc=data["logical_loc"],
                func_count=data["func_count"],
                class_count=data["class_count"],
                avg_complexity=data["avg_complexity"],
                max_complexity=data["max_complexity"],
                smells=json.dumps(data["smells"], ensure_ascii=False),
            )
        )
    db.session.commit()

    dependencies = _build_dependencies(results, module_names)
    db.session.add(
        AnalysisSnapshot(
            repo_id=repo.id,
            metrics_json=json.dumps(
                {
                    "code": {
                        "files": len(results),
                        "dependencies": dependencies,
                    }
                },
                ensure_ascii=False,
            ),
            params_json=json.dumps({"scanned_files": len(files)}),
        )
    )
    db.session.commit()

    if progress:
        progress(98, "代码健康度扫描完成")
    return {
        "files": len(results),
        "smells": sum(len(data["smells"]) for data in results),
        "dependencies": len(dependencies),
    }