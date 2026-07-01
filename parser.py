"""
招生计划文本解析器
支持从网页复制的表格文本中提取 专业名称 + 招生人数
"""

import re


def parse_admission_text(text, category="", batch=""):
    """解析粘贴的招生计划文本，返回专业列表

    支持两种格式自动切换：
    1. 夸克高考多行格式:
       城市轨道交通运营管理
       选科要求: 不限 | - | 3 | 5300元

    2. 传统单行格式:
       计算机科学与技术  139
       计算机科学与技术 | 物理类 | 139

    Returns:
        [(major_name, category, batch, count, notes), ...]
    """
    if not text or not text.strip():
        return []

    lines = text.strip().split("\n")
    non_empty = [l.strip() for l in lines if l.strip()]

    # 检测夸克格式：连续两行模式（专业名行 + 选科要求/竖线详情行）
    if _detect_quark(non_empty):
        return _parse_quark(non_empty, category, batch)

    # 传统单行格式
    return _parse_simple(non_empty, category, batch)


def _detect_quark(lines):
    """检测夸克格式"""
    for l in lines:
        if '选科要求' in l or '较去年人数变化' in l or '计划' in l:
            return True
    return False


def _parse_quark(lines, category, batch):
    """解析夸克高考多行格式（兼容3种夸克复制格式）"""
    # 判断是哪种夸克子格式
    has_pipe = any('|' in l for l in lines)
    has_bianhua = any('较去年' in l or '人数变化' in l for l in lines)
    has_jihua = any(re.match(r'^\d{2}计划$', l) for l in lines)

    if has_bianhua or has_jihua:
        return _parse_quark_v2(lines, category, batch)
    elif has_pipe:
        return _parse_quark_v1(lines, category, batch)
    else:
        return _parse_quark_v1(lines, category, batch)


def _parse_quark_v2(lines, category, batch):
    """解析夸克新版格式:
    药品质量与安全
    普通类二段 / 选科要求：不限
    26计划
    15
    较去年人数变化
    10
    """
    results = []
    seen = set()
    i = 0

    while i < len(lines):
        line = lines[i]
        i += 1

        # 跳过空白、纯数字变化行（如"10"、"持平"等较去年数据）
        if not line:
            continue
        if line in ('持平', '新增', '取消'):
            continue
        if re.match(r'^[+-]?\d+$', line) and i > 0:
            continue

        # 跳过"XX计划"行
        if re.match(r'^\d{2}计划$', line):
            # 下一行就是人数
            if i < len(lines) and lines[i].strip().isdigit():
                # 但我们需要先有专业名，这里只是标记
                pass
            continue

        # 跳过"较去年人数变化"行
        if '较去年' in line or '人数变化' in line:
            continue

        # 跳过批次/选科要求行
        if '选科要求' in line or '普通类' in line or '提前批' in line or '艺术类' in line:
            continue

        # 跳过纯数字（这些是人数变化的数值，已在上面处理）
        if re.match(r'^\d+$', line):
            continue

        # 专业名：包含中文、不包含上述关键词
        if re.search(r'[一-鿿]', line) and '计划' not in line:
            major_name = line
            # 向前看找人数
            count = 0
            batch_info = batch
            cat_info = category
            j = i
            while j < len(lines) and j < i + 5:
                nl = lines[j].strip()
                if '选科要求' in nl:
                    cat_info = cat_info or nl
                if '普通类' in nl or '提前批' in nl:
                    batch_info = batch_info or nl.split('/')[0].strip()
                if re.match(r'^\d{2}计划$', nl) and j + 1 < len(lines):
                    next_nl = lines[j + 1].strip()
                    if next_nl.isdigit():
                        count = int(next_nl)
                j += 1

            if major_name not in seen and count > 0:
                seen.add(major_name)
                notes = f'{batch_info} / {cat_info}' if (batch_info or cat_info) else ''
                results.append((major_name, cat_info, batch_info, count, notes))

    return results


def _parse_quark_v1(lines, category, batch):
    """解析夸克旧版竖线格式:
    城市轨道交通运营管理
    选科要求: 不限 | - | 3 | 5300元
    """
    results = []
    seen = set()
    i = 0

    while i < len(lines):
        line = lines[i]

        if line in ('专业', '招生人数', '学制', '学费', '选科要求', '|', '-') or line == '|':
            i += 1
            continue

        if '|' not in line and '选科要求' not in line and not re.match(r'^[\d\-\|\.\s元]+$', line):
            major_name = line
            detail_parts = []
            j = i + 1
            while j < len(lines):
                nl = lines[j]
                if ('|' not in nl and '选科要求' not in nl
                        and nl not in ('专业', '招生人数', '学制', '学费')
                        and not re.match(r'^[\d\-\|\.\s元]+$', nl)):
                    break
                detail_parts.append(nl)
                j += 1

            detail_line = ' '.join(detail_parts)
            count, tuition = _extract_quark_detail(detail_line)

            if major_name not in seen:
                seen.add(major_name)
                notes = tuition if tuition else ''
                results.append((major_name, category, batch, count, notes))

            i = j
        else:
            i += 1

    return results


def _extract_quark_detail(detail_text):
    """从夸克详情文本提取人数和学费
    输入: "选科要求: 不限 | - | 3 | 5300元"
    """
    # 移除选科要求前缀
    text = re.sub(r'选科要求[：:]\s*\S+', '', detail_text).strip()

    # 用 | 分割
    parts = [p.strip() for p in text.split('|')]
    parts = [p for p in parts if p]

    count = 0
    tuition = ''
    numbers_found = []

    for p in parts:
        p = p.strip()
        # 提取数字
        nums = re.findall(r'\d+', p)
        if nums:
            num = int(nums[0])
            if '元' in p:
                tuition = p
            elif num <= 50:  # 学制或人数，都是小数字
                numbers_found.append(num)

    # 最小的数字（或第一个数字）作为人数，排除掉 3（学制）当只有一个数字时
    # 通常有2个数字：学制(3)和人数，或者1个数字：人数
    if numbers_found:
        if len(numbers_found) >= 2:
            # 排除明显是学制的（=3），取另一个
            for n in numbers_found:
                if n != 3:
                    count = n
                    break
            if count == 0:
                count = numbers_found[0]
        else:
            count = numbers_found[0]

    # 验证合理性
    if count < 1 or count > 500:
        count = 0

    return count, tuition


def _parse_simple(lines, category, batch):
    """解析传统单行格式"""
    results = []
    seen = set()

    for line in lines:
        parsed = _parse_line(line, category, batch)
        if parsed:
            name, cat, bat, count, notes = parsed
            if name not in seen:
                seen.add(name)
                results.append((name, cat, bat, count, notes))

    return results


def _parse_line(line, default_category, default_batch):
    """解析单行文本"""
    if _is_header_line(line):
        return None

    # 去掉行首序号
    line = re.sub(r'^[\s]*[\(\（]?\d+[\)\）\.\、\s]+', '', line)

    if '|' in line:
        return _parse_pipe_format(line, default_category, default_batch)

    if '\t' in line:
        return _parse_tab_format(line, default_category, default_batch)

    return _parse_space_format(line, default_category, default_batch)


def _is_header_line(line):
    """判断是否为表头行"""
    headers = ['专业名称', '招生专业', '计划人数', '招生人数', '科类', '批次',
               '学费', '学制', '备注', '序号', '合计', '总计', '校区']
    match_count = sum(1 for h in headers if h in line)
    if match_count >= 2:
        return True
    if re.match(r'^[\d\s\.\-,]+$', line):
        return True
    return False


def _parse_pipe_format(line, default_category, default_batch):
    """解析竖线分隔格式"""
    parts = [p.strip() for p in line.split('|')]
    parts = [p for p in parts if p]

    if len(parts) < 2:
        return None

    major_name = parts[0]
    category = default_category
    batch = default_batch
    count = 0
    notes = ""

    for p in parts[1:]:
        num = _extract_count(p)
        if num > 0:
            count = num
            continue
        if _is_category(p):
            category = p
            continue
        if _is_batch(p):
            batch = p
            continue
        if p and p != major_name:
            notes = (notes + " " + p).strip()

    if count == 0:
        count = _extract_count(parts[-1])

    return (major_name, category, batch, count, notes)


def _parse_tab_format(line, default_category, default_batch):
    """解析制表符分隔"""
    parts = [p.strip() for p in line.split('\t')]
    parts = [p for p in parts if p]
    return _parse_parts_list(parts, default_category, default_batch)


def _parse_space_format(line, default_category, default_batch):
    """解析空格分隔"""
    match = re.match(r'^(.+?)\s{2,}(\d+)\s*$', line)
    if match:
        name = match.group(1).strip()
        count = int(match.group(2))
        return (name, default_category, default_batch, count, "")

    match = re.match(r'^(.+)\s+(\d+)$', line)
    if match:
        name = match.group(1).strip()
        count = int(match.group(2))
        if re.search(r'[一-鿿]', name):
            return (name, default_category, default_batch, count, "")

    numbers = re.findall(r'\b(\d+)\b', line)
    if numbers:
        potential_count = int(numbers[-1])
        if 1 <= potential_count <= 5000:
            last_num_match = list(re.finditer(r'\b\d+\b', line))
            if last_num_match:
                last_match = last_num_match[-1]
                name_part = line[:last_match.start()].strip().rstrip('|').strip()
                if re.search(r'[一-鿿]', name_part):
                    return (name_part, default_category, default_batch, potential_count, "")

    return None


def _parse_parts_list(parts, default_category, default_batch):
    """通用部分列表解析"""
    if not parts:
        return None

    major_name = parts[0]
    if not re.search(r'[一-鿿]', major_name):
        return None

    category = default_category
    batch = default_batch
    count = 0
    notes = ""

    for p in parts[1:]:
        num = _extract_count(p)
        if num > 0:
            count = num
            continue
        if _is_category(p):
            category = p
            continue
        if _is_batch(p):
            batch = p
            continue
        if p and p != major_name:
            notes = (notes + " " + p).strip()

    return (major_name, category, batch, count, notes)


def _extract_count(text):
    """从文本中提取招生人数"""
    match = re.search(r'\b(\d+)\b', str(text))
    if match:
        num = int(match.group(1))
        if 1 <= num <= 5000:
            return num
    return 0


def _is_category(text):
    """判断是否为科类"""
    categories = ['物理类', '历史类', '物理', '历史', '综合', '文理', '不限',
                  '理工', '文史', '文科', '理科', '不分文理']
    return text.strip() in categories


def _is_batch(text):
    """判断是否为批次"""
    batches = ['本科批', '本科提前批', '本科一批', '本科二批', '专科批',
               '提前批', '国家专项', '地方专项', '高校专项',
               '艺术类', '体育类', '对口类']
    return text.strip() in batches


# ============================================================
if __name__ == "__main__":
    # 测试夸克格式
    test_quark = """专业
|
招生人数
|
学制
|
学费
城市轨道交通运营管理
选科要求: 不限
|
-
|
3
|
5300元
商务英语
选科要求: 不限
|
-
|
3
|
4700元"""

    print("=== 夸克格式 ===")
    for r in parse_admission_text(test_quark):
        print(f"  {r[0]:20s} {r[3]}人 {r[4]}")

    # 测试传统格式
    test_simple = """计算机科学与技术  139
土木工程  165
电气工程及其自动化  94"""

    print("\n=== 传统格式 ===")
    for r in parse_admission_text(test_simple, category="物理类"):
        print(f"  {r[0]:20s} {r[3]}人")
