# -*- coding: utf-8 -*-
"""Claude Code PreToolUse 鉤子:Bash 指令含 heredoc 就擋下(exit 2,理由寫 stderr 給模型看)。
起因:往來 003 第五項禁止 heredoc 寫檔後,執行端派的分身仍用了三次(錯誤帳第 11、13 筆);指示擋不住、
preflight 第 18 項只能事後抓 —— 依〈規格書規矩〉第 12 條,把閘改成事前擋。分身吃同一份專案設定,一樣被擋。
判法與 preflight 第 18 項同一個函式(preflight.heredoc_in)。
掛法(.claude\\settings.json,不進 git):
  {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command",
    "command": "python D:/smartpn-mp-model-wt/tools/hooks/block_heredoc.py"}]}]}}
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import preflight as P  # noqa: E402

# 往來 057 第 37 筆:Bash 欄出現從 stdin 跑 Python(`python -` / `python3 -`,中間可夾 -I 這類旗標)也擋。
# 雙引號字串先抹掉(同 heredoc_in),`python -c "..."`、`python tools\x.py` 不擋。
STDIN_PY = re.compile(r'(?:^|[\s;&|(])python3?(?:\.exe)?(?:\s+-[A-Za-z]+)*\s+-(?=\s|$|[;&|)<])')


def stdin_python(cmd):
    bare = re.sub(r'"(?:' + chr(92) + chr(92) + r'.|[^"' + chr(92) + chr(92) + r'])*"', '""', cmd or '')
    return bool(STDIN_PY.search(bare))


def main():
    try:
        d = json.loads(sys.stdin.buffer.read().decode('utf-8', errors='replace') or '{}')
    except ValueError:
        return 0
    if d.get('tool_name') != 'Bash':
        return 0
    cmd = (d.get('tool_input') or {}).get('command', '')
    if P.heredoc_in(cmd):
        sys.stderr.buffer.write(('擋下:這個 Bash 指令有 heredoc(<<EOF / <<\'EOF\' / <<-EOF)。本專案禁止 heredoc(往來 003 第五項;'
                                 '它吃反斜線、會安靜寫壞檔)。改法:用 Write 工具把內容寫成 .py 檔,再 python 那個檔。\n').encode('utf-8'))
        return 2
    if stdin_python(cmd):
        sys.stderr.buffer.write(('擋下:這個 Bash 指令從 stdin 跑 Python(python - / python3 -)。本專案禁止(往來 057 第 37 筆;'
                                 '空 heredoc 與光禿禿的 python - 已犯三次,等 stdin 會卡死)。改法:用 Write 工具寫成 .py 檔,再 python 那個檔。\n').encode('utf-8'))
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
