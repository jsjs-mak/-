"""
WSGI 入口 — 供 Gunicorn 加载
不与 app.py 的 app.run() 冲突
"""

from app import app

# Gunicorn 通过 `gunicorn wsgi:app` 加载
# 此时不会执行 app.py 中的 if __name__ == '__main__' 块
