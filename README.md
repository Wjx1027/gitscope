# GitScope — 开源软件仓库演化洞察平台

[![Tests](https://github.com/Wjx1027/gitscope/actions/workflows/test.yml/badge.svg)](https://github.com/Wjx1027/gitscope/actions/workflows/test.yml)
[![Python](https://img.shields.io/badge/python-3.11-blue.svg)](https://www.python.org/)

> 2026 年开源软件基础课程大作业
>
> 小组成员：吴金鑫（20242081373）、邓嘉豪（20242081561）

GitScope 是一个基于 Flask 的开源仓库分析平台，对知名 Python 开源项目的 **Git 提交历史**、**GitHub Issue 缺陷报告**与**源码结构**进行多维度量化分析，通过 ECharts 可视化呈现，并支持一键导出 Markdown 分析报告。

## 功能特性

| 模块 | 能力 |
|---|---|
| 仓库演化分析 | 提交趋势、代码规模增长、贡献者结构（核心/活跃/边缘）、文件热度、提交类型分布 |
| Issue 缺陷规律 | 月度新增/关闭趋势、生命周期分布、标签分布、Bug 占比、修复效率 |
| 代码健康度 | 基于 libcst + ast + radon 的圈复杂度、函数规模、坏味道规则、模块依赖图 |
| 总览与报告 | Dashboard 聚合指标、Markdown 报告预览与下载 |
| 多仓库对比 | 选择 1–4 个仓库对比提交、Issue 与代码质量指标（表格 + 雷达图） |

## 界面预览

| 分析总览 | 演化分析 |
|---|---|
| ![分析总览](docs/images/dashboard.png) | ![演化分析](docs/images/evolution.png) |

| Issue 规律 | 代码健康度 |
|---|---|
| ![Issue 规律](docs/images/issues.png) | ![代码健康度](docs/images/code.png) |

![多仓库对比](docs/images/compare.png)

## 技术栈

| 层次 | 技术 |
|---|---|
| 后端 | Python 3.11、Flask 3、Flask-SQLAlchemy、SQLite |
| 前端 | Jinja2 服务端渲染、ECharts 5、自定义 CSS 设计系统（浅色/暗色主题） |
| 分析 | git log --numstat、GitPython、libcst、ast、radon、pandas |
| 测试 | pytest、pytest-cov |

## 快速开始

### 1. 环境要求

- Python 3.11+
- Git（需在 PATH 中）
- curl（Windows 10/11 自带）

### 2. 安装依赖

```bash
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. 配置（可选）

复制 `.env.example` 为 `.env`，可填写 GitHub Token 提高 Issue 采集限额：

```
GITHUB_TOKEN=ghp_xxx
MAX_COMMITS=20000
```

> 不配置 Token 也可运行（GitHub API 未认证限额为 60 次/小时）。

### 4. 启动

```bash
.venv\Scripts\python.exe run.py
```

浏览器访问 `http://127.0.0.1:8000`（可用 `PORT` 环境变量改端口）。

### 5. 使用流程

1. 首页添加 GitHub 仓库（如 `https://github.com/pallets/flask`）
2. 点击「开始分析」，等待 Git 历史解析完成（Flask 实测约 25 秒）
3. 点击「查看分析」进入 Dashboard
4. 「Issue 规律」页点击「采集 Issue 数据」（Flask 实测约 5 分钟，2,783 条）
5. 「代码健康度」页点击「扫描代码」（Flask 实测约 3 秒）
6. 「分析报告」页预览 / 下载 Markdown 报告
7. 首页点击「多仓库对比」，勾选多个仓库生成对比表格与雷达图

## 目录结构

```
gitscope/
├── app/
│   ├── __init__.py            # Flask 应用工厂
│   ├── config.py              # 配置
│   ├── models.py              # 8 张数据表（核心实体 Qwerty）
│   ├── views/                 # 页面路由（首页/仓库/总览/演化/Issue/代码/报告）
│   ├── api/                   # REST API
│   ├── services/              # 分析引擎与业务服务
│   ├── tasks/                 # 后台任务调度
│   ├── templates/             # Jinja2 模板
│   └── static/                # CSS / JS / ECharts
├── tests/                     # pytest 测试
├── docs/                      # 设计文档
├── data/                      # SQLite 数据库与仓库克隆目录（gitignore）
├── run.py
├── requirements.txt
└── pytest.ini
```

## qwerty 命名说明（课程要求）

按照课程考核要求「将项目中的某个实体/类/数据库名称设置为 qwerty」，本项目将核心实体**「被分析的开源仓库」**命名为：

- **ORM 类**：`app/models.py` → `class Qwerty(db.Model)`
- **数据库表**：`qwerty`
- **数据库文件**：`data/qwerty.db`

其余业务表（commit、issue、code_metric 等）均通过 `repo_id` 外键关联 `qwerty.id`。

## 测试

```bash
# 运行全部测试
.venv\Scripts\python.exe -m pytest

# 生成覆盖率报告
.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing
```

当前状态：**94 项测试全部通过，代码覆盖率 86%**；另包含 Hypothesis 模糊测试实验（900 组随机输入，未发现真实缺陷）。

## 分析指标口径

- 提交统计基于默认分支 HEAD 最近 `MAX_COMMITS` 条（默认 20,000）
- 提交时间使用作者时间并统一为 UTC
- 贡献者按 `author_email` 去重；核心 ≥5%、活跃 1%–5%、边缘 <1%
- 代码扫描排除 `tests/`、`docs/`、`examples/`、`build/` 等目录，跳过语法错误文件
- 坏味道规则：函数 >50 行、参数 >5 个、嵌套深度 >4、文件 >500 行
- 提交类型分类：Conventional Commits 前缀优先，关键词兜底

## 常见问题

| 问题 | 解决方案 |
|---|---|
| 端口被占用 | `set PORT=8080 && python run.py`（PowerShell：`$env:PORT=8080; python run.py`） |
| GitHub API 连接失败 | 程序自动重试 3 次并使用系统 curl；建议配置 `GITHUB_TOKEN` |
| 图表空白 | 确认 `app/static/vendor/echarts.min.js` 存在 |
| Issue 采集很慢 | 属正常现象（每页 100 条逐页拉取），配置 Token 可提高限额 |

## 文档

- [需求分析与系统设计](docs/01-需求分析与系统设计.md)
- [系统实现与测试](docs/02-系统实现与测试.md)

## License

[MIT](LICENSE)