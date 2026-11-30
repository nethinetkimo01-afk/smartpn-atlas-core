# -*- coding: utf-8 -*-
"""version_info.py —— 版本標示由【程式自己算】(規格書修正單_20261009_驗收要在上線版上做 三 條 10~13)。

  不讀任何人手寫的檔(`update_state.json` 不再是版本來源):版本碼 = 實際程式檔的指紋。
  · 指紋範圍:`flask_backend\\*.py|*.sql|summary_config.json`(只算直接那一層,不含 data/、tests/、__pycache__)與最上層 `*.html|*.js`;
    各站自己的設定檔(update_source.json / backup_target.json / update_settings.json)不算;`BUILD.json` 本身不算(它裡面放的就是指紋)。
  · ★啟動快照:指紋在【服務啟動那一刻】算一次並固定(`startup()`,批次驗證用)。
  · ★健康頁的 build 另外在【請求時】重算(`live()`/`stale_report()`),涵蓋程式檔 + 靜態檔(html/js/css);與啟動快照不符就明示『行程未重啟』(中樞 20261010_1450 條 5)。
  · 批次號只有一個來源:打包時寫進 `BUILD.json`({batch, fingerprint});執行時若 BUILD.json 的指紋 = 程式自己算的指紋 ⇒ 批次已驗證,畫面寫「第 N 批」;
    不相符(有人改過程式或 BUILD.json 壞了)⇒ 只顯示版本碼,批次寫「未驗證」。
  · 這支只用標準庫,不 import app / database(打包工具與更新流程也 import 它)。"""
import hashlib
import io
import json
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))          # <app>\flask_backend
APP = os.path.dirname(HERE)                                 # <app>
SITE_CONFIG = {'update_source.json', 'backup_target.json', 'update_settings.json', 'BUILD.json'}
_FIXED = {}
STATIC_EXT = ('.html', '.js', '.css')      # 靜態檔(最上層);中樞 20261010_1450 條 5:build 指紋必須涵蓋靜態檔
_LIVE_CACHE = {}


def bind_runtime(app_dir=None, be_dir=None):
    """F2/F3:釘死這次行程的樹。serve/app 用本檔絕對路徑載入後呼叫。
    之後 compute/startup/build_manifest 一律吃這棵樹,不吃 PYTHONPATH 外來模組的 __file__。"""
    global APP, HERE, _FIXED, _LIVE_CACHE
    if be_dir:
        HERE = os.path.abspath(be_dir)
        APP = os.path.dirname(HERE)
    elif app_dir:
        APP = os.path.abspath(app_dir)
        HERE = os.path.join(APP, 'flask_backend')
    else:
        return APP
    _FIXED.clear()
    _LIVE_CACHE.clear()
    return APP


def _files(app_dir):
    out = []
    be = os.path.join(app_dir, 'flask_backend')
    if os.path.isdir(be):
        for f in sorted(os.listdir(be)):
            p = os.path.join(be, f)
            if os.path.isfile(p) and f not in SITE_CONFIG and (f.endswith(('.py', '.sql')) or f == 'summary_config.json'):
                out.append(('flask_backend/' + f, p))
    for f in sorted(os.listdir(app_dir)):
        p = os.path.join(app_dir, f)
        if os.path.isfile(p) and f.endswith(STATIC_EXT):
            out.append((f, p))
    return out


def compute(app_dir=None):
    """算一棵程式樹的指紋。回 {'fingerprint': 12 碼, 'files': 檔數}。"""
    app_dir = app_dir or APP
    h = hashlib.sha256()
    n = 0
    for rel, p in _files(app_dir):
        with open(p, 'rb') as f:
            fh = hashlib.sha256(f.read()).hexdigest()
        h.update(('%s\0%s\n' % (rel, fh)).encode('utf-8'))
        n += 1
    return {'fingerprint': h.hexdigest()[:12], 'files': n}


def fingerprint_of(rel_to_sha):
    """打包工具用:不碰磁碟,由 {相對路徑: sha256} 推算「換版之後那棵樹」的指紋(規則與 compute 完全相同)。
    路徑一律用 `flask_backend/<檔>` 與最上層 `<檔>`;不符規則的檔(子資料夾、設定檔、別的副檔名)自動略過。"""
    be, top = [], []
    for rel, sha in rel_to_sha.items():
        rel = rel.replace('\\', '/')
        parts = rel.split('/')
        if len(parts) == 2 and parts[0] == 'flask_backend':
            f = parts[1]
            if f not in SITE_CONFIG and (f.endswith(('.py', '.sql')) or f == 'summary_config.json'):
                be.append((rel, sha))
        elif len(parts) == 1 and parts[0].endswith(STATIC_EXT):
            top.append((rel, sha))
    h = hashlib.sha256()
    for rel, sha in sorted(be) + sorted(top):
        h.update(('%s\0%s\n' % (rel, sha)).encode('utf-8'))
    return h.hexdigest()[:12]


def _parts(app_dir=None):
    """算 {'all','code','static'} 三個指紋。code = flask_backend 的 py/sql/summary_config;static = 最上層 html/js/css。
    all 的算法與 compute() 完全相同(BUILD.json 比對用)。"""
    app_dir = app_dir or APP
    allh, codeh, stath = hashlib.sha256(), hashlib.sha256(), hashlib.sha256()
    for rel, p in _files(app_dir):
        with open(p, 'rb') as f:
            fh = hashlib.sha256(f.read()).hexdigest()
        line = ('%s\0%s\n' % (rel, fh)).encode('utf-8')
        allh.update(line)
        (codeh if rel.startswith('flask_backend/') else stath).update(line)
    return {'all': allh.hexdigest()[:12], 'code': codeh.hexdigest()[:12], 'static': stath.hexdigest()[:12]}


def live(app_dir=None):
    """【請求時】重算(中樞 20261010_1450 條 5):指紋涵蓋程式檔與靜態檔。
    為了讓健康頁(探針常打)不每次都讀整棵樹:先用 (路徑, mtime_ns, size) 當簽名,簽名沒變就沿用上次結果;簽名變了才重新雜湊。"""
    app_dir = app_dir or APP
    sig = []
    for rel, p in _files(app_dir):
        try:
            st = os.stat(p)
            sig.append((rel, st.st_mtime_ns, st.st_size))
        except OSError:
            sig.append((rel, -1, -1))
    sig = tuple(sig)
    if _LIVE_CACHE.get('sig') != sig:
        _LIVE_CACHE['val'] = _parts(app_dir)
        _LIVE_CACHE['sig'] = sig
    return dict(_LIVE_CACHE['val'])


def stale_report():
    """啟動時載入的那一份 vs 現在磁碟上的:不符就明示(⑨ 第 6 條:不得靜默)。
    回 {'build_live', 'stale': bool, 'stale_note': str}。
      靜態檔變了:畫面(即時讀檔)已經是新的,但行程沒重啟 ⇒ 『靜態檔已變更,行程未重啟』
      程式檔變了:行程跑的還是舊程式 ⇒ 『程式檔已變更,行程未重啟』"""
    s = startup()
    lv = live()
    code_changed = lv['code'] != s['code_fp']
    static_changed = lv['static'] != s['static_fp']
    notes = []
    if static_changed:
        notes.append('靜態檔已變更,行程未重啟')
    if code_changed:
        notes.append('程式檔已變更,行程未重啟')
    return {'build_live': lv['all'], 'stale': bool(notes), 'stale_note': ';'.join(notes)}


def build_manifest(app_dir=None):
    app_dir = app_dir or APP
    try:
        with io.open(os.path.join(app_dir, 'flask_backend', 'BUILD.json'), encoding='utf-8-sig') as f:
            return json.load(f)
    except Exception:
        return {}


def _git_commit(app_dir):
    """程式自己問 git:這棵樹現在的 commit 短雜湊(服務啟動那一刻算一次)。沒有 .git(例如 129 安裝包)或 git 不在 ⇒ None。
    ★不讀 update_state.json 或任何手寫檔(規格 20261009驗收要在上線版上做 三)。"""
    try:
        r = subprocess.run(['git', '-C', app_dir, 'rev-parse', '--short', 'HEAD'], capture_output=True, timeout=5, creationflags=0x08000000)
        out = (r.stdout or b'').decode('utf-8', 'replace').strip()
        return out if r.returncode == 0 and 4 <= len(out) <= 40 else None
    except Exception:
        return None


def _read_boot_token():
    """FAIL#11: stamp 寫入的一次性 token;舊行程不會有新 token → 健檢可識破卡死指紋。"""
    p = os.path.join(HERE, 'data', 'update_boot_token.json')
    try:
        with io.open(p, encoding='utf-8-sig') as f:
            return (json.load(f) or {}).get('token')
    except Exception:
        return None


def startup(app_dir=None):
    """服務啟動時呼叫一次(app 載入時)。之後 `current()` 一律回這一份。
    F3:一律對 bind_runtime／參數指定的樹 compute,不帶參數時用模組 APP(已應被 serve 釘死)。"""
    if not _FIXED:
        ad = os.path.abspath(app_dir or APP)
        c = compute(ad)
        pp = _parts(ad)
        m = build_manifest(ad)
        ok = bool(m) and m.get('fingerprint') == c['fingerprint']
        _FIXED.update({'build': c['fingerprint'], 'files': c['files'], 'code_fp': pp['code'], 'static_fp': pp['static'], 'batch_verified': ok,
                       'batch': (m.get('batch') if ok else None), 'commit': _git_commit(ad),
                       'boot_token': _read_boot_token(),
                       'app_dir': ad, 'version_info_file': os.path.abspath(__file__)})
    return _FIXED


def current():
    return dict(startup())


def label():
    """給人看的一句:`第 15 批(版本碼 a1b2c3d4e5f6)` 或 `版本碼 a1b2c3d4e5f6(批次未驗證)`。"""
    c = current()
    if c['batch_verified'] and c['batch'] is not None:
        return '第 %s 批(版本碼 %s)' % (c['batch'], c['build'])
    return '版本碼 %s(批次未驗證)' % c['build']
