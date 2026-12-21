"""GitScope 启动入口。

运行方式：
    python run.py

可通过环境变量 PORT 指定端口（默认 8000）：
    set PORT=8080 && python run.py   （Windows CMD）
    PORT=8080 python run.py          （Git Bash）
"""

import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    app.run(host="127.0.0.1", port=port, debug=True)