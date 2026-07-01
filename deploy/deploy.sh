#!/bin/bash
# ================================================================
# 大学招生信息系统 — 一键部署脚本
# 在阿里云 ECS (Ubuntu 22.04) 上运行:
#   chmod +x deploy/deploy.sh
#   sudo bash deploy/deploy.sh
# ================================================================

set -e

APP_NAME="admissions"
APP_DIR="/opt/${APP_NAME}"
DATA_DIR="/var/lib/${APP_NAME}"
LOG_DIR="/var/log/${APP_NAME}"
SOCKET="/run/${APP_NAME}.sock"
NGINX_CONF="/etc/nginx/sites-available/${APP_NAME}"

echo "========================================"
echo "  大学招生信息系统 — 部署开始"
echo "========================================"

# === 1. 系统依赖 ===
echo "[1/6] 安装系统依赖..."
apt-get update -qq
apt-get install -y -qq python3 python3-pip python3-venv nginx

# === 2. 创建目录结构 ===
echo "[2/6] 创建目录结构..."
mkdir -p "${DATA_DIR}"
mkdir -p "${LOG_DIR}"
mkdir -p /run

# === 3. 部署应用代码 ===
echo "[3/6] 部署应用代码..."
if [ -d "${APP_DIR}" ]; then
    echo "  备份旧版本到 ${APP_DIR}.bak ..."
    rm -rf "${APP_DIR}.bak"
    cp -r "${APP_DIR}" "${APP_DIR}.bak"
fi

# 从当前目录复制（假设脚本在项目根目录的 deploy/ 下运行）
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

if [ "${PROJECT_DIR}" != "${APP_DIR}" ]; then
    mkdir -p "${APP_DIR}"
    cp -r "${PROJECT_DIR}"/* "${APP_DIR}/"
fi

# === 4. 安装 Python 依赖 ===
echo "[4/6] 安装 Python 依赖..."
cd "${APP_DIR}"
pip3 install -q -r requirements.txt

# === 5. 初始化数据库 ===
echo "[5/6] 初始化数据库..."
ADMISSIONS_DATA_DIR="${DATA_DIR}" python3 -c "
from database import init_db, get_all_provinces
init_db()
print(f'数据库初始化完成，省份数量: {len(get_all_provinces())}')
"

# === 6. 配置 Nginx + Systemd ===
echo "[6/6] 配置 Systemd 和 Nginx..."

# 设置权限
chown -R www-data:www-data "${DATA_DIR}" "${LOG_DIR}" "${APP_DIR}"

# Nginx
cp "${APP_DIR}/deploy/nginx.conf" "${NGINX_CONF}"
# 如果 default 站点占用了 80 端口，先禁用它
rm -f /etc/nginx/sites-enabled/default
ln -sf "${NGINX_CONF}" /etc/nginx/sites-enabled/

# 测试 Nginx 配置
if nginx -t 2>&1; then
    systemctl reload nginx || systemctl restart nginx
    echo "  Nginx 配置完成 ✓"
else
    echo "  ⚠ Nginx 配置测试失败，请手动检查"
fi

# Systemd
cp "${APP_DIR}/deploy/admissions.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable "${APP_NAME}"
systemctl restart "${APP_NAME}"

echo ""
echo "========================================"
echo "  部署完成！"
echo "========================================"
echo ""
echo "  管理地址: http://<服务器IP>?key=<你设的密码>"
echo "  公开地址: http://<服务器IP>"
echo ""
echo "  查看状态: systemctl status ${APP_NAME}"
echo "  查看日志: journalctl -u ${APP_NAME} -f"
echo "  重启服务: systemctl restart ${APP_NAME}"
echo ""
echo "  ⚠ 请修改默认管理员密码！"
echo "     编辑 /etc/systemd/system/admissions.service"
echo "     修改 Environment=\"ADMIN_PASSWORD=...\""
echo "     然后执行: systemctl daemon-reload && systemctl restart ${APP_NAME}"
echo ""
echo "======================================================================"

# === 可选：备份脚本的 crontab ===
echo ""
echo "要设置每日自动备份，执行:"
echo "  echo '0 3 * * * /opt/admissions/deploy/backup.sh' | crontab -"
echo ""
