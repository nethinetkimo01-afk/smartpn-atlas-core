# -*- coding: utf-8 -*-
"""tools\\hooks\\block_heredoc.py 驗收(以真實 PreToolUse 輸入形狀、子程序呼叫鉤子)。
  P1~P4 會被擋(exit 2、stderr 有「擋下」):<<'EOF' 寫檔、<<EOF、<<-EOF、分身用過的空 heredoc「python -I - <<'X' ... X」
  N1~N4 不擋(exit 0):一般指令、雙引號字串裡的 <<'EOF'、here-string <<<、非 Bash 工具
  R1 紅向:鉤子改成永遠不判 heredoc(判法回 False)→ P1 必須翻紅;過紅向框架(破壞前先斷言破壞生效)
用法:python tools/test_block_heredoc.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redframe as RF            # noqa: E402

HOOK = os.path.join(HERE, 'hooks', 'block_heredoc.py')
BLOCK = [
    ('P1', "cat > x.py <<'EOF'\nprint(1)\nEOF"),
    ('P2', 'python - <<EOF\nprint(1)\nEOF'),
    ('P3', 'cat <<-END > y.txt\n\tz\nEND'),
    ('P4', "cd x; python -I - <<'X' 2>/dev/null || true\nX\necho skip"),
    # 往來 057 第 37 筆:從 stdin 跑 Python(沒有 heredoc 也擋)
    ('P5', 'python3 -'),
    ('P6', 'cd x && python - 2>/dev/null; true'),
    ('P7', 'python -I - < x.py'),
]
PASS = [
    ('N1', 'Bash', 'python tools/preflight.py | head -1'),
    ('N2', 'Bash', 'python -c "s = \'<<EOF\'; print(s)"'),
    ('N3', 'Bash', 'git commit -q -F - <<< ""'),
    ('N4', 'Write', "cat > x <<'EOF'"),
    ('N5', 'Bash', 'python tools\\x.py'),
    ('N6', 'Bash', 'python -c "import sys; print(sys.argv)" -'),
    ('N7', 'Bash', 'python -m pytest -q tools/test_x.py'),
    ('N8', 'Bash', 'python tools/order_gate.py check 057 "-"'),
]


def call(hook, tool, cmd):
    payload = {'session_id': 't', 'hook_event_name': 'PreToolUse', 'tool_name': tool, 'tool_input': {'command': cmd}}
    r = subprocess.run([sys.executable, hook], input=json.dumps(payload).encode('utf-8'), capture_output=True)
    return r.returncode, r.stderr.decode('utf-8', errors='replace')


def run(hook):
    res = []
    for fid, cmd in BLOCK:
        rc, err = call(hook, 'Bash', cmd)
        res.append((fid, rc == 2 and '擋下' in err, 'exit %d' % rc))
    for fid, tool, cmd in PASS:
        rc, err = call(hook, tool, cmd)
        res.append((fid, rc == 0, 'exit %d' % rc))
    return res


base = run(HOOK)
for fid, ok, got in base:
    print(('✓' if ok else '✗'), fid, got)
assert all(ok for _, ok, _ in base), '正向沒全過'
# 紅向:暫存區複本,判法換成永遠 False
tmp = tempfile.mkdtemp(prefix='hd_red_')
try:
    os.makedirs(os.path.join(tmp, 'hooks'))
    shutil.copyfile(os.path.join(HERE, 'preflight.py'), os.path.join(tmp, 'preflight.py'))
    src = open(HOOK, encoding='utf-8').read()
    red = RF.replace_once(src, 'if P.heredoc_in(cmd):', 'if False and P.heredoc_in(cmd):')
    assert 'if False and P.heredoc_in(cmd):' in red
    rh = os.path.join(tmp, 'hooks', 'block_heredoc.py')
    open(rh, 'w', encoding='utf-8').write(red)
    v = RF.judge('鉤子判法拿掉(永遠放行)', 'P1', RF.observations(base), run(rh))
    # R2(往來 057 第 37 筆):stdin 判法拿掉 → P5(python3 -)必須翻紅
    red2 = RF.replace_once(src, 'if stdin_python(cmd):', 'if False and stdin_python(cmd):')
    assert 'if False and stdin_python(cmd):' in red2
    open(rh, 'w', encoding='utf-8').write(red2)
    v2 = RF.judge('stdin 判法拿掉(python - 放行)', 'P5', RF.observations(base), run(rh))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
for x in (v, v2):
    print(' ', x.state, x.name if hasattr(x, 'name') else '', getattr(x, 'why', ''))
print(RF.summary([v, v2]))
sys.exit(0 if v.state == RF.VALID and v2.state == RF.VALID else 1)
