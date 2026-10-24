# -*- coding: utf-8 -*-
"""往來 043 第四項:密碼字串出現即紅(preflight 第 21 項用;另立,不改第 19 項)。

★比對用的字串【不寫進 preflight、不寫進本檔、不以明文寫進任何檔】:043 第四項「從 D:\\smartpn-secrets\\ 底下讀」——
  秘密目錄 `D:\\smartpn-secrets\\pw_scan\\` 只放:
    token.dpapi        字串經 Windows DPAPI(CryptProtectData,綁本機這個帳號)加密後的位元組;別台 / 別的帳號解不開
    fingerprint.json   長度 + sha256(解開後先比這個,對不上就不掃、判不過)
  掃描時只在記憶體裡解開,逐檔 bytes.find。
  (第一版用「只存 sha256、逐窗算雜湊」:全樹超過 10 分鐘跑不完,當 preflight 一項不能用,2026-10-24 16:4x 改成本版。)
★字串一次建好:`python tools/pw_presence.py init` —— 照往來 041 第一項第 2 點的取法,從 DC 版本線 HEAD
  `DC/1_規格/IE交接說明.md` 第 48 行取(工作樹那一行已換掉,版本線不改寫),只在記憶體裡;
  sha256 前 12 碼必須等於 041 第 1 輪記的 `506ff83b4f03` 才寫,否則不寫(fail-closed)。
★受管檔案(043 第四項):DC 的 1_規格 / 2_指令 / 3_過程 / 5_產出 / 9_歸檔,與程式樹(不進 .git)。只看文字檔副檔名。

用法:python tools/pw_presence.py init
      python tools/pw_presence.py scan [--dc <DC>] [--tree <程式樹>]   → 印命中檔數與前 20 個檔名(不印字串);命中 ⇒ exit 1
環境變數:PW_DIR(秘密目錄,測試用)、PW_TREE(程式樹,測試用)
"""
import ctypes
import ctypes.wintypes as W
import hashlib
import json
import os
import re
import subprocess
import sys

PW_DIR = os.environ.get('PW_DIR') or r'D:\smartpn-secrets\pw_scan'
WT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
DC_DEFAULT = r'D:\smartpn-datacenter\DC'
MANAGED = ('1_規格', '2_指令', '3_過程', '5_產出', '9_歸檔')
SKIP_DIRS = {'.git', 'node_modules', '__pycache__', '.venv', 'venv'}
TEXT_EXT = {'.md', '.txt', '.py', '.js', '.html', '.htm', '.css', '.json', '.jsonl', '.csv', '.bat', '.cmd', '.ps1',
            '.sql', '.yml', '.yaml', '.ini', '.cfg', '.toml', '.log', '.xml', '.tsv', '.sh', '.vbs'}
FP041 = '506ff83b4f03'


class _BLOB(ctypes.Structure):
    _fields_ = [('cbData', W.DWORD), ('pbData', ctypes.POINTER(ctypes.c_char))]


def _dpapi(data, protect):
    src = _BLOB(len(data), ctypes.cast(ctypes.create_string_buffer(data, len(data)), ctypes.POINTER(ctypes.c_char)))
    out = _BLOB()
    f = ctypes.windll.crypt32.CryptProtectData if protect else ctypes.windll.crypt32.CryptUnprotectData
    if not f(ctypes.byref(src), None, None, None, None, 0x1, ctypes.byref(out)):   # CRYPTPROTECT_UI_FORBIDDEN
        raise OSError('DPAPI 失敗')
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


def _token_from_history():
    r = subprocess.run(['git', '-C', os.path.dirname(DC_DEFAULT), 'show', 'HEAD:DC/1_規格/IE交接說明.md'],
                       capture_output=True, encoding='utf-8', errors='strict')
    if r.returncode != 0:
        return None
    lines = r.stdout.replace('\r\n', '\n').split('\n')
    m = re.search(r'密碼\s*([^\s|)）]+)', lines[47]) if len(lines) > 47 else None
    return m.group(1) if m else None


def put(b):
    """把位元組字串加密存進 PW_DIR(init 與測試共用)。"""
    os.makedirs(PW_DIR, exist_ok=True)
    open(os.path.join(PW_DIR, 'token.dpapi'), 'wb').write(_dpapi(b, True))
    json.dump({'len': len(b), 'sha256': hashlib.sha256(b).hexdigest(), 'fp12': hashlib.sha256(b).hexdigest()[:12],
               'how': 'DPAPI(本機帳號);明文不落檔'}, open(os.path.join(PW_DIR, 'fingerprint.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)


def init():
    tok = _token_from_history()
    if not tok:
        print('版本線第 48 行取不到字串,不寫(fail-closed)')
        return 2
    b = tok.encode('utf-8')
    if hashlib.sha256(b).hexdigest()[:12] != FP041:
        print('字串指紋與往來 041 第 1 輪不同,不寫(fail-closed)')
        return 2
    put(b)
    print('已寫 %s(DPAPI 加密 + 長度 %d 與 sha256;明文不落檔)' % (PW_DIR, len(b)))
    return 0


def load():
    try:
        d = json.load(open(os.path.join(PW_DIR, 'fingerprint.json'), encoding='utf-8'))
        b = _dpapi(open(os.path.join(PW_DIR, 'token.dpapi'), 'rb').read(), False)
    except (OSError, ValueError, KeyError):
        return None
    if len(b) != d.get('len') or hashlib.sha256(b).hexdigest() != d.get('sha256'):
        return None
    return b


def roots(dc, tree):
    out = [os.path.join(dc, d) for d in MANAGED]
    if tree:
        out.append(tree)
    return out


def scan(dc=DC_DEFAULT, tree=None):
    """回 (ok, 說明, [(路徑, 處數)])。秘密目錄讀不到 / 解不開 ⇒ 不能舉證 ⇒ 判不過(fail-closed)。"""
    tok = load()
    if tok is None:
        return False, '比對字串讀不到或解不開(%s;先跑 tools\\pw_presence.py init;不能舉證「不含」≠「不含」)' % PW_DIR, []
    tree = tree if tree is not None else (os.environ.get('PW_TREE') or WT)
    hits, nfile, unread = [], 0, []
    for root in roots(dc, tree):
        if not os.path.isdir(root):
            unread.append('%s(不存在)' % root)
            continue
        for dp, dns, fns in os.walk(root):
            dns[:] = sorted(d for d in dns if d not in SKIP_DIRS and not d.endswith('.git'))
            for fn in sorted(fns):
                if os.path.splitext(fn)[1].lower() not in TEXT_EXT:
                    continue
                p = os.path.join(dp, fn)
                try:
                    data = open(p, 'rb').read()
                except OSError as e:
                    unread.append('%s(%s)' % (p, type(e).__name__))
                    continue
                nfile += 1
                k = data.count(tok)
                if k:
                    hits.append((p, k))
    if unread:
        return False, '掃了 %d 檔;讀不動 %d 個(指名):%s' % (nfile, len(unread), unread[:5]), hits
    if hits:
        # 往來 046 第三項第 2 節:更新包裡的命中標【已知 · 更新包副本 · 往來 046 第三項】,與受管檔案【分開計數】;
        # 不合併成一個數字、不排除在掃描之外 —— 判定照舊:任一處命中 ⇒ 不過。
        pack = [(p, k) for p, k in hits if is_pack_copy(dc, p)]
        rest = [(p, k) for p, k in hits if not is_pack_copy(dc, p)]
        return False, '掃了 %d 檔;受管檔案 %d 檔、%d 處,例 %s ‖ 更新包副本 %d 檔、%d 處【已知 · 更新包副本 · 往來 046 第三項】' % (
            nfile, len(rest), sum(k for _, k in rest), [os.path.basename(p) for p, _ in rest[:5]],
            len(pack), sum(k for _, k in pack)), hits
    return True, '掃了 %d 檔;0 處' % nfile, hits


def is_pack_copy(dc, p):
    """往來 046 第三項:路徑在 DC\\5_產出\\更新包\\ 底下 ⇒ 更新包副本(只用來分開計數,不影響判定)。"""
    base = os.path.normcase(os.path.join(os.path.abspath(dc), '5_產出', '更新包')) + os.sep
    return os.path.normcase(os.path.abspath(p)).startswith(base)


def main(argv):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if argv and argv[0] == 'init':
        return init()
    if argv and argv[0] == 'scan':
        dc = argv[argv.index('--dc') + 1] if '--dc' in argv else DC_DEFAULT
        tree = argv[argv.index('--tree') + 1] if '--tree' in argv else None
        ok, why, hits = scan(dc, tree)
        print(why)
        if '--out' in argv:                           # 逐檔清單(只記路徑與處數,不記字串)
            out = argv[argv.index('--out') + 1]
            with open(out, 'w', encoding='utf-8', newline='\n') as f:
                for p, k in hits:
                    f.write(json.dumps({'path': p, 'n': k}, ensure_ascii=False) + '\n')
        for p, k in hits[:20]:
            print('  %s(%d 處)' % (p, k))
        return 0 if ok else 1
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
