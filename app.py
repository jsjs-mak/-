"""
大学招生信息系统 — Flask 主应用
"""

import os
import secrets

from flask import Flask, jsonify, request, render_template, redirect, url_for, make_response
from database import init_db, get_all_provinces, add_school, get_schools, get_school, delete_school
from database import upsert_admission_plan, get_admission_plan, get_school_plans, set_major_plans, get_major_plans
from database import compare_plans
from parser import parse_admission_text

app = Flask(__name__)

ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', '')
ADMIN_COOKIE_NAME = 'admissions_admin_token'
# 有效 token 集合（服务重启后丢失，需要重新登录。简单但够用）
_valid_tokens = set()


def is_editable():
    """判断当前请求是否拥有编辑权限。

    权限判断（满足任一即可）：
    1. 未设置 ADMIN_PASSWORD → 本地访问允许（开发模式）
    2. Cookie 中有有效的 admin token
    3. URL 参数 `?key=密码` 匹配（会同时种下 Cookie）
    """
    ip = request.remote_addr or ''

    # 1. 开发模式：没有设密码 + 本地/局域网IP
    if not ADMIN_PASSWORD:
        return ip in ('127.0.0.1', 'localhost', '::1') or ip.startswith('192.168.')

    # 2. Cookie 有效 token
    token = request.cookies.get(ADMIN_COOKIE_NAME, '')
    if token in _valid_tokens:
        return True

    # 3. URL 参数匹配 → 自动登录
    key = request.args.get('key', '')
    if key == ADMIN_PASSWORD:
        return True  # after_request 会种 Cookie

    return False


@app.context_processor
def inject_editable():
    """注入 is_editable 到所有模板"""
    return dict(is_editable=is_editable())


# ============================================================
# 页面路由
# ============================================================

@app.route('/')
def index():
    """首页：地区选择 → 院校列表"""
    provinces = get_all_provinces()
    province_id = request.args.get('province_id', type=int)
    school_type = request.args.get('type', '')
    schools = get_schools(province_id=province_id, school_type=school_type or None) if province_id else []
    return render_template('index.html', provinces=provinces, schools=schools,
                           selected_province=province_id, selected_type=school_type)


@app.route('/login', methods=['GET', 'POST'])
def login():
    """管理登录页"""
    error = ''
    if request.method == 'POST':
        pwd = request.form.get('password', '')
        if pwd == ADMIN_PASSWORD and ADMIN_PASSWORD:
            token = secrets.token_hex(32)
            _valid_tokens.add(token)
            resp = make_response(redirect(url_for('index')))
            resp.set_cookie(ADMIN_COOKIE_NAME, token, max_age=365*24*3600,
                           httponly=True, samesite='Lax')
            return resp
        error = '密码错误'
    return render_template('login.html', error=error)


@app.after_request
def _after_request(resp):
    """每次响应后：如果 URL 带了对的 key 参数，自动种 Cookie 记住登录"""
    if resp.content_type and 'text/html' in resp.content_type:
        key = request.args.get('key', '')
        if key == ADMIN_PASSWORD and ADMIN_PASSWORD:
            token = secrets.token_hex(32)
            _valid_tokens.add(token)
            resp.set_cookie(ADMIN_COOKIE_NAME, token, max_age=365*24*3600,
                           httponly=True, samesite='Lax')
    return resp


@app.route('/school/<int:school_id>')
def school_detail(school_id):
    """院校详情"""
    school = get_school(school_id)
    if not school:
        return "院校不存在", 404
    plans = get_school_plans(school_id)
    provinces = get_all_provinces()
    return render_template('school.html', school=school, plans=plans, provinces=provinces)


@app.route('/school/<int:school_id>/input', methods=['GET', 'POST'])
def input_plan(school_id):
    """录入招生计划（仅本地）"""
    if not is_editable():
        return "只读模式，不允许录入", 403

    school = get_school(school_id)
    if not school:
        return "院校不存在", 404
    provinces = get_all_provinces()

    if request.method == 'POST':
        year = request.form.get('year', type=int)
        target_province_id = request.form.get('target_province_id', type=int)
        category = request.form.get('category', '')
        batch = request.form.get('batch', '')
        raw_text = request.form.get('raw_text', '')

        majors = parse_admission_text(raw_text, category=category, batch=batch)

        if not majors:
            return render_template('input.html', school=school, provinces=provinces,
                                   error="未能解析到有效的专业数据，请检查格式后重试",
                                   year=year, target_province_id=target_province_id,
                                   category=category, batch=batch, raw_text=raw_text)

        if 'preview' in request.form:
            return render_template('input.html', school=school, provinces=provinces,
                                   preview_majors=majors,
                                   year=year, target_province_id=target_province_id,
                                   category=category, batch=batch, raw_text=raw_text,
                                   total_count=sum(m[3] for m in majors))

        if 'confirm' in request.form:
            plan_id = upsert_admission_plan(school_id, year, target_province_id)
            set_major_plans(plan_id, majors)
            return redirect(url_for('school_detail', school_id=school_id))

    return render_template('input.html', school=school, provinces=provinces)


@app.route('/school/<int:school_id>/compare')
def compare(school_id):
    """对比 2025 vs 2026"""
    school = get_school(school_id)
    if not school:
        return "院校不存在", 404
    provinces = get_all_provinces()
    target_province_id = request.args.get('target_province_id', type=int)

    result = None
    if target_province_id:
        result = compare_plans(school_id, target_province_id)

    return render_template('compare.html', school=school, provinces=provinces,
                           result=result, target_province_id=target_province_id)


# ============================================================
# API 路由
# ============================================================

@app.route('/api/provinces')
def api_provinces():
    return jsonify(get_all_provinces())


@app.route('/api/schools', methods=['GET', 'POST', 'DELETE'])
def api_schools():
    if request.method == 'GET':
        province_id = request.args.get('province_id', type=int)
        school_type = request.args.get('type', '')
        schools = get_schools(province_id=province_id, school_type=school_type or None)
        return jsonify(schools)

    # 写操作需要验证权限
    if not is_editable():
        return jsonify({'error': '只读模式'}), 403

    if request.method == 'POST':
        data = request.get_json()
        school_id = add_school(data['name'], data['province_id'], data['type'])
        return jsonify({'id': school_id, 'message': '添加成功'}), 201

    if request.method == 'DELETE':
        school_id = request.args.get('id', type=int)
        if school_id:
            delete_school(school_id)
            return jsonify({'message': '删除成功'})
        return jsonify({'error': '缺少 id'}), 400


@app.route('/api/plans/<int:school_id>')
def api_plans(school_id):
    return jsonify(get_school_plans(school_id))


@app.route('/api/plans/<int:school_id>/majors')
def api_plan_majors(school_id):
    year = request.args.get('year', type=int)
    target_province_id = request.args.get('target_province_id', type=int)
    plan = get_admission_plan(school_id, year, target_province_id)
    if not plan:
        return jsonify([])
    return jsonify(get_major_plans(plan['id']))


@app.route('/api/plans-majors/<int:plan_id>')
def api_plan_majors_by_id(plan_id):
    return jsonify(get_major_plans(plan_id))


@app.route('/api/compare/<int:school_id>')
def api_compare(school_id):
    target_province_id = request.args.get('target_province_id', type=int)
    if not target_province_id:
        return jsonify({'error': '缺少 target_province_id'}), 400
    result = compare_plans(school_id, target_province_id)
    if not result:
        return jsonify({'error': '数据不存在'}), 404
    return jsonify(result)


# ============================================================
if __name__ == '__main__':
    init_db()
    print("=" * 50)
    print("  大学招生信息系统已启动")
    print("  本机管理: http://localhost:5000")
    print("  他人查看: http://<你的IP>:5000")
    print("=" * 50)
    app.run(debug=True, host='0.0.0.0', port=5000)
