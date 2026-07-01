#!/bin/bash
# ================================================================
# 数据库备份脚本 — 每天凌晨运行
# 添加到 crontab:
#   echo '0 3 * * * /opt/admissions/deploy/backup.sh' | crontab -
# ================================================================

set -e

DATA_DIR="${ADMISSIONS_DATA_DIR:-/var/lib/admissions}"
BACKUP_DIR="/var/backups/admissions"
DB_FILE="${DATA_DIR}/admissions.db"
RETENTION_DAYS=7

mkdir -p "${BACKUP_DIR}"

TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="${BACKUP_DIR}/admissions_${TIMESTAMP}.db.gz"

# 备份前先做完整性检查
if sqlite3 "${DB_FILE}" "PRAGMA integrity_check;" | grep -q "ok"; then
    # 使用 .dump 导出为 SQL 再压缩（比直接 cp 更可靠，不受写入锁影响）
    sqlite3 "${DB_FILE}" ".dump" | gzip > "${BACKUP_FILE}"
    echo "[$(date)] 备份成功: ${BACKUP_FILE}"
else
    echo "[$(date)] ⚠ 数据库完整性检查失败，执行紧急直接复制..."
    cp "${DB_FILE}" "${BACKUP_DIR}/admissions_${TIMESTAMP}_emergency.db"
fi

# 删除超过保留天数的旧备份
find "${BACKUP_DIR}" -name "admissions_*.db.gz" -mtime "+${RETENTION_DAYS}" -delete 2>/dev/null
find "${BACKUP_DIR}" -name "admissions_*_emergency.db" -mtime "+${RETENTION_DAYS}" -delete 2>/dev/null

# 打印备份统计
COUNT=$(find "${BACKUP_DIR}" -name "admissions_*.db.gz" | wc -l)
echo "[$(date)] 当前保留 ${COUNT} 份备份"
