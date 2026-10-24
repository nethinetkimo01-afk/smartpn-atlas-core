# -*- coding: utf-8 -*-
"""tools\\order_gate.py 驗收(往來 011 第 24 筆:第 15 項由報改成擋;紅向 = 假工單三欄缺一欄,該項必須被拒絕、其餘照跑)。
  G1 表格三欄齊的項 → check exit 0
  G2 條列三欄齊的項(`- **模組**:`)→ exit 0          (舊判法看不到條列 → 這條是補洞)
  G3 「### 第三項」三欄缺「依據 Jim 哪一句」→ exit 1、印「拒絕執行」且點名缺哪一欄   (舊判法只認 ## → 看不到)
  G4 「## 四 · 第四項」一欄都沒有 → exit 1             (舊判法要標題以「第」起頭 → 看不到)
  G5 執行項底下的子標題(標題含「第X項」但只是引用別則)不另算一項 → list 只列 G3、G4 兩項
  G6 找不到的項 → exit 2,不得當成可執行
  R1 紅向:判欄位的 col_value 改成永遠有值 → G3 必須翻紅;過紅向框架
用法:python tools/test_order_gate.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redframe as RF            # noqa: E402
import preflight as P            # noqa: E402

FAKE = '''# 往來 999 · 假工單(驗閘用)

## 一 · 第一項 · 表格齊

| 欄 | 內容 |
|---|---|
| **模組** | M1_IE |
| **規格節次** | `2-10` 條 7 |
| **依據 Jim 哪一句** | 2099-12-31「照做」 |

做事。

## 二 · 第二項 · 條列齊

- **模組**:M1_IE
- **規格節次**:`2-10` 條 12
- **依據 Jim 哪一句**:2099-12-31「照做」

### 008 第三項怎麼改

只是引用別則,不是一項。

### 第三項 · 缺依據

- **模組**:M1_IE
- **規格節次**:`2-10` 條 13

## 四 · 第四項 · 一欄都沒有

照別則做完。
'''


def go(gate, *args):
    r = subprocess.run([sys.executable, gate] + list(args), capture_output=True, encoding='utf-8', errors='replace')
    return r.returncode, r.stdout


def run(gate, ch):
    res = []
    rc, out = go(gate, 'check', '999', '表格齊', ch)
    res.append(('G1', rc == 0 and '可執行' in out, 'exit %d' % rc))
    rc, out = go(gate, 'check', '999', '條列齊', ch)
    res.append(('G2', rc == 0 and '可執行' in out, 'exit %d' % rc))
    rc, out = go(gate, 'check', '999', '缺依據', ch)
    res.append(('G3', rc == 1 and '拒絕執行' in out and '依據 Jim 哪一句' in out and '模組' not in out.split('缺')[-1], 'exit %d %s' % (rc, out.strip()[:60])))
    rc, out = go(gate, 'check', '999', '一欄都沒有', ch)
    res.append(('G4', rc == 1 and '模組/規格節次/依據 Jim 哪一句' in out, 'exit %d' % rc))
    rc, out = go(gate, 'list', ch)
    lines = [l for l in out.splitlines() if l.startswith('拒絕執行')]
    res.append(('G5', rc == 1 and len(lines) == 2 and '缺依據' in lines[0] and '一欄都沒有' in lines[1], '%d 行 %s' % (len(lines), lines)))
    rc, out = go(gate, 'check', '999', '不存在的項', ch)
    res.append(('G6', rc == 2, 'exit %d' % rc))
    return res


if __name__ == '__main__':
    tmp = tempfile.mkdtemp(prefix='og_')
    try:
        ch = os.path.join(tmp, 'ch')
        os.makedirs(ch)
        # 往來 033 第四項起:編號 ≥ 033 的工單第一行要是已讀行(時間戳 = 真 DC 那兩個檔的現值);假工單照規矩補上,驗的仍是三欄
        _dc = r'D:\smartpn-datacenter\DC'
        _rl = '已讀:中樞必讀 %s / 索引一頁 %s' % (P.drive_ts(os.path.join(_dc, '00_中樞必讀.md')),
                                              P.drive_ts(os.path.join(_dc, '1_規格', '00_索引_一頁.md')))
        open(os.path.join(ch, '999_中樞_假工單_20991231.md'), 'w', encoding='utf-8').write(_rl + '\n\n' + FAKE)
        base = run(os.path.join(HERE, 'order_gate.py'), ch)
        for fid, ok, got in base:
            print(('✓' if ok else '✗'), fid, got)
        assert all(ok for _, ok, _ in base), '正向沒全過'
        red = os.path.join(tmp, 'red')
        os.makedirs(red)
        shutil.copyfile(os.path.join(HERE, 'order_gate.py'), os.path.join(red, 'order_gate.py'))
        shutil.copyfile(os.path.join(HERE, 'redframe.py'), os.path.join(red, 'redframe.py'))
        src = open(os.path.join(HERE, 'preflight.py'), encoding='utf-8').read()
        bad = RF.replace_once(src, "    return None if not m else m.group(1).strip()\n\n\ndef order_items",
                              "    return 'x'\n\n\ndef order_items")
        assert "    return 'x'\n\n\ndef order_items" in bad
        open(os.path.join(red, 'preflight.py'), 'w', encoding='utf-8').write(bad)
        v = RF.judge('判欄位永遠有值(缺欄看不到)', 'G3', RF.observations(base), run(os.path.join(red, 'order_gate.py'), ch))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(' ', v.state, getattr(v, 'why', ''))
    print(RF.summary([v]))
    sys.exit(0 if v.state == RF.VALID else 1)
