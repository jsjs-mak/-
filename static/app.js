/**
 * 大学招生信息系统 — 前端交互
 */

// ============================================================
// 记住筛选偏好 - 自动恢复
// ============================================================
document.addEventListener('DOMContentLoaded', function() {
    const pSelect = document.getElementById('provinceSelect');
    const tSelect = document.getElementById('typeSelect');
    if (pSelect && tSelect) {
        const savedP = localStorage.getItem('pref_province');
        const savedT = localStorage.getItem('pref_type');
        if (!pSelect.value && savedP) {
            pSelect.value = savedP;
            if (savedT) tSelect.value = savedT;
            document.getElementById('filterForm').submit();
        }
    }
});

// ============================================================
// 添加院校（首页）
// ============================================================
document.addEventListener('DOMContentLoaded', function() {
    const addForm = document.getElementById('addSchoolForm');
    if (addForm) {
        addForm.addEventListener('submit', async function(e) {
            e.preventDefault();
            const name = document.getElementById('schoolName').value.trim();
            const provinceId = parseInt(document.getElementById('schoolProvince').value);
            const type = document.getElementById('schoolType').value;
            const msgEl = document.getElementById('addMsg');

            if (!name || !provinceId) {
                msgEl.textContent = '请填写完整信息';
                msgEl.style.color = '#dc2626';
                return;
            }

            try {
                const resp = await fetch('/api/schools', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ name, province_id: provinceId, type })
                });
                const data = await resp.json();
                if (resp.ok) {
                    msgEl.textContent = '✅ 添加成功！刷新页面即可看到';
                    msgEl.style.color = '#059669';
                    document.getElementById('schoolName').value = '';
                    // 3秒后自动刷新
                    setTimeout(() => location.reload(), 1500);
                } else {
                    msgEl.textContent = '❌ ' + (data.error || '添加失败');
                    msgEl.style.color = '#dc2626';
                }
            } catch (err) {
                msgEl.textContent = '❌ 网络错误';
                msgEl.style.color = '#dc2626';
            }
        });
    }
});

// ============================================================
// 删除院校
// ============================================================
async function deleteSchool(id, name) {
    if (!confirm(`确定要删除「${name}」吗？\n该院校的所有招生计划数据也会被一并删除。`)) {
        return;
    }
    try {
        const resp = await fetch(`/api/schools?id=${id}`, { method: 'DELETE' });
        const data = await resp.json();
        if (resp.ok) {
            location.reload();
        } else {
            alert('删除失败: ' + (data.error || '未知错误'));
        }
    } catch (err) {
        alert('网络错误，删除失败');
    }
}

// ============================================================
// 粘贴智能解析辅助（录入页）
// ============================================================
document.addEventListener('DOMContentLoaded', function() {
    const textarea = document.querySelector('textarea[name="raw_text"]');
    if (textarea) {
        // 支持从剪贴板直接粘贴带格式的文本
        textarea.addEventListener('paste', function(e) {
            // 浏览器默认行为已处理粘贴，这里做清理
            setTimeout(() => {
                let val = textarea.value;
                // 清理常见复制产生的多余字符
                // 把连续多个空格/制表符合并（但保留换行）
                val = val.replace(/\t/g, '    ');
                // 移除多余的空行
                val = val.replace(/\n{3,}/g, '\n\n');
                textarea.value = val;
            }, 10);
        });
    }
});
