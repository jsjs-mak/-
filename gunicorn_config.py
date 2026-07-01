"""
Gunicorn 生产环境配置
启动命令: gunicorn -c gunicorn_config.py wsgi:app
"""

import multiprocessing
import os

# === 绑定方式 ===
# 方式A: Unix Socket（推荐，配合 Nginx，性能更好更安全）
bind = f"unix:{os.environ.get('ADMISSIONS_SOCKET', '/run/admissions.sock')}"
# 方式B: 如果不用 Nginx，直接用端口:
# bind = "127.0.0.1:8000"

# === Worker 进程 ===
workers = int(os.environ.get("ADMISSIONS_WORKERS", 2))
worker_class = "sync"          # SQLite 不需要异步 worker（写操作串行）
threads = 2                    # 每个 worker 2个线程，处理并发读请求
timeout = 60                   # 请求超时（秒）
graceful_timeout = 30          # 优雅退出超时
max_requests = 1000            # 每个 worker 处理1000请求后重启（防内存泄漏）
max_requests_jitter = 100      # 随机抖动，避免同时重启

# === 日志 ===
accesslog = os.environ.get("ADMISSIONS_ACCESS_LOG", "/var/log/admissions/access.log")
errorlog = os.environ.get("ADMISSIONS_ERROR_LOG", "/var/log/admissions/error.log")
loglevel = os.environ.get("ADMISSIONS_LOG_LEVEL", "info")

# === 进程管理 ===
user = os.environ.get("ADMISSIONS_USER", "www-data")
group = os.environ.get("ADMISSIONS_GROUP", "www-data")
umask = 0o007                  # socket 文件权限：owner+group 可读写
pidfile = "/run/admissions.pid"
daemon = False                 # 由 systemd 管理，不自行后台化

# === 安全 ===
# 限制请求行/头大小（防止恶意请求）
limit_request_line = 4096
limit_request_fields = 50
limit_request_field_size = 8190

# === preload ===
# 预加载 app，减少内存占用（所有 worker 共享）
preload_app = True
