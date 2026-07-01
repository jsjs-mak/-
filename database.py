"""
数据库初始化与操作模块
SQLite 单文件数据库，包含省份、院校、招生计划、专业计划四张表
"""

import sqlite3
import os

# 数据目录可通过环境变量配置（云服务器部署到 /var/lib/admissions/）
DB_DIR = os.environ.get('ADMISSIONS_DATA_DIR',
                         os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
DB_PATH = os.path.join(DB_DIR, "admissions.db")

# ============================================================
# 初始化
# ============================================================

def get_db():
    """获取数据库连接（row_factory 用于返回字典格式结果）"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """建表 + 预置省份数据"""
    os.makedirs(DB_DIR, exist_ok=True)
    conn = get_db()
    cursor = conn.cursor()

    cursor.executescript("""
        CREATE TABLE IF NOT EXISTS province (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE
        );

        CREATE TABLE IF NOT EXISTS school (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            province_id INTEGER NOT NULL,
            type TEXT NOT NULL CHECK(type IN ('本科', '专科')),
            FOREIGN KEY (province_id) REFERENCES province(id)
        );

        CREATE TABLE IF NOT EXISTS admission_plan (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            school_id INTEGER NOT NULL,
            year INTEGER NOT NULL CHECK(year IN (2025, 2026)),
            target_province_id INTEGER NOT NULL,
            FOREIGN KEY (school_id) REFERENCES school(id) ON DELETE CASCADE,
            FOREIGN KEY (target_province_id) REFERENCES province(id),
            UNIQUE(school_id, year, target_province_id)
        );

        CREATE TABLE IF NOT EXISTS major_plan (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            admission_plan_id INTEGER NOT NULL,
            major_name TEXT NOT NULL,
            category TEXT DEFAULT '',
            batch TEXT DEFAULT '',
            count INTEGER DEFAULT 0,
            notes TEXT DEFAULT '',
            FOREIGN KEY (admission_plan_id) REFERENCES admission_plan(id) ON DELETE CASCADE
        );
    """)

    # 预置 31 个省份
    provinces = [
        "北京", "天津", "河北", "山西", "内蒙古",
        "辽宁", "吉林", "黑龙江",
        "上海", "江苏", "浙江", "安徽", "福建", "江西", "山东",
        "河南", "湖北", "湖南", "广东", "广西", "海南",
        "重庆", "四川", "贵州", "云南", "西藏",
        "陕西", "甘肃", "青海", "宁夏", "新疆"
    ]
    for p in provinces:
        cursor.execute("INSERT OR IGNORE INTO province (name) VALUES (?)", (p,))

    conn.commit()
    conn.close()


# ============================================================
# 省份操作
# ============================================================

def get_all_provinces():
    conn = get_db()
    rows = conn.execute("SELECT * FROM province ORDER BY id").fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ============================================================
# 院校操作
# ============================================================

def add_school(name, province_id, school_type):
    conn = get_db()
    cursor = conn.execute(
        "INSERT INTO school (name, province_id, type) VALUES (?, ?, ?)",
        (name, province_id, school_type)
    )
    conn.commit()
    school_id = cursor.lastrowid
    conn.close()
    return school_id


def get_schools(province_id=None, school_type=None):
    conn = get_db()
    query = """
        SELECT s.*, p.name AS province_name,
               (SELECT COUNT(*) FROM admission_plan ap WHERE ap.school_id = s.id) AS plan_count
        FROM school s
        JOIN province p ON s.province_id = p.id
        WHERE 1=1
    """
    params = []
    if province_id:
        query += " AND s.province_id = ?"
        params.append(province_id)
    if school_type:
        query += " AND s.type = ?"
        params.append(school_type)
    query += " ORDER BY s.name"
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_school(school_id):
    conn = get_db()
    row = conn.execute(
        "SELECT s.*, p.name AS province_name FROM school s JOIN province p ON s.province_id = p.id WHERE s.id = ?",
        (school_id,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def delete_school(school_id):
    conn = get_db()
    conn.execute("DELETE FROM school WHERE id = ?", (school_id,))
    conn.commit()
    conn.close()


# ============================================================
# 招生计划操作
# ============================================================

def upsert_admission_plan(school_id, year, target_province_id):
    """创建或获取招生计划（Upsert）"""
    conn = get_db()
    cursor = conn.execute(
        """INSERT INTO admission_plan (school_id, year, target_province_id)
           VALUES (?, ?, ?)
           ON CONFLICT(school_id, year, target_province_id) DO UPDATE SET school_id=school_id
           RETURNING id""",
        (school_id, year, target_province_id)
    )
    plan_id = cursor.fetchone()[0]
    conn.commit()
    conn.close()
    return plan_id


def get_admission_plan(school_id, year, target_province_id):
    """获取某校某年在某省的招生计划"""
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM admission_plan WHERE school_id=? AND year=? AND target_province_id=?",
        (school_id, year, target_province_id)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def get_school_plans(school_id):
    """获取某校所有招生计划（含省份名称）"""
    conn = get_db()
    rows = conn.execute(
        """SELECT ap.*, p.name AS target_province_name
           FROM admission_plan ap
           JOIN province p ON ap.target_province_id = p.id
           WHERE ap.school_id = ?
           ORDER BY ap.year DESC, p.name""",
        (school_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def clear_major_plans(admission_plan_id):
    """清空某招生计划下的所有专业"""
    conn = get_db()
    conn.execute("DELETE FROM major_plan WHERE admission_plan_id = ?", (admission_plan_id,))
    conn.commit()
    conn.close()


def add_major_plan(admission_plan_id, major_name, category="", batch="", count=0, notes=""):
    """添加一条专业计划"""
    conn = get_db()
    cursor = conn.execute(
        "INSERT INTO major_plan (admission_plan_id, major_name, category, batch, count, notes) VALUES (?, ?, ?, ?, ?, ?)",
        (admission_plan_id, major_name, category, batch, count, notes)
    )
    conn.commit()
    major_id = cursor.lastrowid
    conn.close()
    return major_id


def add_major_plans_batch(admission_plan_id, majors):
    """批量添加专业计划
    majors: [(major_name, category, batch, count, notes), ...]
    """
    conn = get_db()
    conn.executemany(
        "INSERT INTO major_plan (admission_plan_id, major_name, category, batch, count, notes) VALUES (?, ?, ?, ?, ?, ?)",
        [(admission_plan_id, m[0], m[1], m[2], m[3], m[4]) for m in majors]
    )
    conn.commit()
    conn.close()


def get_major_plans(admission_plan_id):
    """获取某招生计划下的所有专业"""
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM major_plan WHERE admission_plan_id = ? ORDER BY id",
        (admission_plan_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def set_major_plans(admission_plan_id, majors):
    """替换招生计划下的所有专业（先清空再批量插入）"""
    clear_major_plans(admission_plan_id)
    if majors:
        add_major_plans_batch(admission_plan_id, majors)


# ============================================================
# 对比功能
# ============================================================

def compare_plans(school_id, target_province_id):
    """对比 2025 vs 2026 招生计划差异
    返回格式:
    {
        "school": {...},
        "target_province": "...",
        "plan_2025": { "year": 2025, "total_count": N, "majors": [...] },
        "plan_2026": { "year": 2026, "total_count": N, "majors": [...] },
        "new_majors": [...],      # 2026有 2025无
        "removed_majors": [...],  # 2025有 2026无
        "common_majors": [...],   # 两年都有（含人数变化）
        "summary": { "new": N, "removed": N, "increased": N, "decreased": N, "unchanged": N }
    }
    """
    school = get_school(school_id)
    if not school:
        return None

    target_province_name = ""
    conn = get_db()
    p_row = conn.execute("SELECT name FROM province WHERE id=?", (target_province_id,)).fetchone()
    if p_row:
        target_province_name = p_row["name"]
    conn.close()

    plan_2025 = get_admission_plan(school_id, 2025, target_province_id)
    plan_2026 = get_admission_plan(school_id, 2026, target_province_id)

    majors_2025 = get_major_plans(plan_2025["id"]) if plan_2025 else []
    majors_2026 = get_major_plans(plan_2026["id"]) if plan_2026 else []

    # 按专业名建索引
    map_2025 = {m["major_name"]: m for m in majors_2025}
    map_2026 = {m["major_name"]: m for m in majors_2026}

    names_2025 = set(map_2025.keys())
    names_2026 = set(map_2026.keys())

    new_names = names_2026 - names_2025
    removed_names = names_2025 - names_2026
    common_names = names_2025 & names_2026

    new_majors = [map_2026[n] for n in sorted(new_names)]
    removed_majors = [map_2025[n] for n in sorted(removed_names)]

    # 计算共有的专业中人数变化
    common_majors = []
    increased = 0
    decreased = 0
    unchanged = 0
    for n in sorted(common_names):
        m25 = map_2025[n]
        m26 = map_2026[n]
        diff = m26["count"] - m25["count"]
        status = "unchanged"
        if diff > 0:
            status = "increased"
            increased += 1
        elif diff < 0:
            status = "decreased"
            decreased += 1
        else:
            unchanged += 1
        common_majors.append({
            "major_name": n,
            "count_2025": m25["count"],
            "count_2026": m26["count"],
            "diff": diff,
            "status": status,
            "category": m26["category"] or m25["category"],
            "batch": m26["batch"] or m25["batch"],
        })

    return {
        "school": school,
        "target_province": target_province_name,
        "plan_2025": {
            "year": 2025,
            "total_count": sum(m["count"] for m in majors_2025),
            "major_count": len(majors_2025),
            "majors": majors_2025
        } if plan_2025 else None,
        "plan_2026": {
            "year": 2026,
            "total_count": sum(m["count"] for m in majors_2026),
            "major_count": len(majors_2026),
            "majors": majors_2026
        } if plan_2026 else None,
        "new_majors": new_majors,
        "removed_majors": removed_majors,
        "common_majors": common_majors,
        "summary": {
            "new": len(new_majors),
            "removed": len(removed_majors),
            "increased": increased,
            "decreased": decreased,
            "unchanged": unchanged
        }
    }


# ============================================================
# 启动时自动初始化
# ============================================================
if __name__ == "__main__":
    init_db()
    print(f"数据库初始化完成: {DB_PATH}")
    print(f"省份数量: {len(get_all_provinces())}")
