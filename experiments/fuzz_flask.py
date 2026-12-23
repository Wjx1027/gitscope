"""模糊测试实验：使用 Hypothesis 对 Flask / Werkzeug 公共函数做属性测试。

实验对象（课程推荐的知名 Python 项目依赖）：
1. werkzeug.utils.secure_filename：任意文本输入，输出不得包含路径分隔符；
2. werkzeug.http.parse_options_header：任意 bytes 输入，不应出现未处理异常；
3. flask.json.loads：任意文本输入，合法 JSON 或抛出 JSONDecodeError。

运行方式：
    .venv/Scripts/python.exe -m pytest experiments/fuzz_flask.py -q
"""

from hypothesis import HealthCheck, given, settings, strategies as st
from werkzeug.http import parse_options_header
from werkzeug.utils import secure_filename

from flask import json as flask_json


@settings(max_examples=300, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(st.text())
def test_secure_filename_removes_path_separators(text):
    """secure_filename 的输出不应包含路径分隔符。"""
    result = secure_filename(text)
    assert "/" not in result
    assert "\\" not in result


@settings(max_examples=300, deadline=None)
@given(st.binary())
def test_parse_options_header_does_not_crash(data):
    """parse_options_header 对任意二进制输入不应出现未处理异常。"""
    try:
        parse_options_header(data)
    except (ValueError, TypeError):
        pass


@settings(max_examples=300, deadline=None)
@given(st.text())
def test_flask_json_loads_handles_arbitrary_text(text):
    """flask.json.loads 对任意文本应返回结果或抛出 JSON 解析异常。"""
    try:
        flask_json.loads(text)
    except ValueError:
        pass