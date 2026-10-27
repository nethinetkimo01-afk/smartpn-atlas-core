# -*- coding: utf-8 -*-
"""第 21 批:瀏覽器破壞案的樹複本(HEAD 樹 b07_tree_<HEAD> 另拷一份、只改一處;原句恰好 1 處、改後 sha256 不同)。
用法:python tools\\_redrun_b21_trees.py <案 ...>   ⇒ 印出 <案> <樹> <落檔夾>
"""
import hashlib
import io
import os
import shutil
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
B21 = os.path.join(r'D:\smartpn-station\沙盒', 'redrun', 'b21')
CASES = {
    # 205 ①:按取消仍呼叫鎖定 API
    'PR_CANCEL': ('ie_cell_detail.html', "  if (note === null) return;                   // ★取消不留痕（與「留白確定」是兩件事）",
                  "  if (note === null) {}                        // B21 破壞:取消照樣送鎖定"),
    # 205 ②:留白確定寫入 null
    'PR_BLANKNULL': ('ie_cell_detail.html', "    body: JSON.stringify({note})\n  });\n  const j = await r.json();\n  if (j.ok) { await AtlasDialog.alert({title:'已設為鎖定版 🔒'",
                     "    body: JSON.stringify({note: note === '' ? null : note})\n  });\n  const j = await r.json();\n  if (j.ok) { await AtlasDialog.alert({title:'已設為鎖定版 🔒'"),
    # 205 ④ / ⑤:approveCurrentStage() 的備註那一格加回 `|| ''`
    'PR_OROR': ('ie_cell_detail.html', "okText:'確定', allowEmpty:true});\n  if (note === null) return;",
                "okText:'確定', allowEmpty:true}) || '';\n  if (note === null) return;"),
    # 209 逐支表段 ①:app.py 檔尾多加一支掛 _require_admin 的端點(None = 檔尾追加)
    'ADMIN7': ('flask_backend/app.py', None,
               "\n\n@app.route('/api/b21/admin_probe', methods=['POST'])\ndef b21_admin_probe():\n    err = _require_admin()\n    if err: return err\n    return jsonify({'ok': True})\n"),
    # 209 安靜無效段 ④:backup_admin.html 檔尾另寫一份角色判斷
    'ROLEJS': ('backup_admin.html', None, "\n<script>/* B21 破壞 */ if (CURRENT_USER && CURRENT_USER.role === 'admin') { document.title = document.title; }</script>\n"),
    # 210 取代段 E3':loadStages() 對 #stage-sel 呼叫 .remove()
    'STAGEREM': ('ie_model_edit.html', "    sel.style.display = (STAGES.length) ? '' : 'none';\n",
                 "    sel.style.display = (STAGES.length) ? '' : 'none';\n    sel.remove();      // B21 破壞\n"),
    # 210 取代段 E7' 後半:拿掉鎖定 / 解鎖那兩顆的 .remove()
    'LOCKKEEP': ('ie_model_edit.html', "!CAN_LOCK){\n    if(lb2) lb2.remove();\n    if(ub)  ub.remove()",
                 "!CAN_LOCK){\n    if(lb2) lb2.hidden=true;\n    if(ub)  ub.hidden=true"),
}


def head():
    return subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=os.path.dirname(HERE), capture_output=True, encoding='utf-8').stdout.strip()


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def rmtree(p):
    def onerr(f, path, _):
        os.chmod(path, 0o666)
        f(path)
    shutil.rmtree(p, onerror=onerr)


def make(case):
    base = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck', 'b07_tree_' + head())
    assert os.path.isfile(os.path.join(base, 'flask_backend', 'app.py')), '沒有 HEAD 樹:%s' % base
    t = os.path.join(B21, 'tree_%s' % case)
    if os.path.isdir(t):
        rmtree(t)
    shutil.copytree(base, t)
    rel, a, b = CASES[case]
    p = os.path.join(t, rel)
    src = io.open(p, encoding='utf-8', newline='').read()
    if a is None:
        io.open(p, 'w', encoding='utf-8', newline='').write(src + b)
    else:
        if '\r\n' in src:
            a, b = a.replace('\n', '\r\n'), b.replace('\n', '\r\n')
        n = src.count(a)
        assert n == 1, '破壞造不上去:%s 原句命中 %d 處' % (case, n)
        io.open(p, 'w', encoding='utf-8', newline='').write(src.replace(a, b))
    assert sha(p) != sha(os.path.join(base, rel))
    box = os.path.join(B21, 'box_%s' % case)
    os.makedirs(box, exist_ok=True)
    return t, box


if __name__ == '__main__':
    for c in sys.argv[1:]:
        t, box = make(c)
        print(c, t, box)
