# -*- coding: utf-8 -*-
"""129 上線切換 —— 冒煙五條（`129_CUTOVER_PLAN.md` 第二部 ⑦），**30 秒內**。

五條（逐字照計畫）：
  1. 根路徑進登入頁
  2. 三角色各登入成功
  3. editor 雙擊進得了編輯頁
  4. 存一格後重開值還在
  5. 唯讀零可改入口

★**純標準庫、真 HTTP**：129 沒有 playwright、沒有 pytest；而且 R6 明訂不搜字串、不用
  `test_client` —— 要打就打真的那個埠。「雙擊進得了編輯頁」在無瀏覽器環境下的**可驗形狀**
  ＝「以 editor 的 cookie GET `/ie-edit` 拿得到 200（不是被踢回登入頁）**且**同一組參數的
  取數 API 回得出 zones」。雙擊本身是瀏覽器事件，129 現場由 Jim 的六步動線親眼走過（第四部）。

★**第 4 條會寫正式庫**——這是計畫明訂的（「存一格後重開值還在」）。
  ∴ 本支**先讀原值、寫完驗完立刻寫回**，並把「已還原」也做成一條斷言。
  沒有還原斷言的冒煙測試，等於每次上線都在正式資料上留一道刮痕。

★**臨時帳號**：沿用 `_deploy_129.py::_sys_user` 的既有做法（用**服務自己那支 python**
  動 `sys_users`），三個角色各一個，`finally` 刪除並斷言殘留 0。
  角色名以 `database.py:516` 的白名單為準：`manager` / `data_entry` / `read_only`。
"""

import io
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    except Exception:
        pass

BUDGET_S = 30.0          # ★計畫明訂：冒煙五條 30 秒內
ROLES = (('_smk_mgr', 'manager'), ('_smk_ed', 'data_entry'), ('_smk_ro', 'read_only'))
PW = 'Smk#129_%d' % os.getpid()


def _emit(msg=''):
    try:
        print(msg)
    except Exception:
        print(str(msg).encode('utf-8', 'replace').decode('utf-8', 'replace'))


class Smoke:
    def __init__(self, root, db, port, python_exe, budget=BUDGET_S):
        self.root = root
        self.db = db
        self.port = port
        self.py = python_exe
        self.budget = budget
        self.base = 'http://127.0.0.1:%d' % port
        self.checks = []
        self.cookies = {}
        self.elapsed = None
        # ★降級旗標：三、四、五條「無對象可測」時為 True。**它不是綠也不是紅，是未驗**。
        #   `_deploy_129.smoke()` 會把它印成警告，讓「這次沒驗到」出現在現場那張畫面上。
        self.degraded = False
        # 暫時分派給臨時 editor 的 header_id，`finally` 逐一精準移除（見 `_grant`／`_revoke`）。
        self.granted_hids = []

    # ── 基礎設施 ──────────────────────────────────────────────────────────────
    def ck(self, name, ok, detail=''):
        self.checks.append({'name': name, 'ok': bool(ok), 'detail': detail})
        _emit('    %s %s%s' % ('[OK]' if ok else '[X] ', name, ('　— %s' % detail) if detail else ''))
        return bool(ok)

    def http(self, path, cookie=None, method='GET', body=None, timeout=15):
        data = json.dumps(body).encode() if body is not None else None
        hdr = {'Content-Type': 'application/json'}
        if cookie:
            hdr['Cookie'] = cookie
        rq = urllib.request.Request(self.base + path, data=data, headers=hdr, method=method)
        try:
            with urllib.request.urlopen(rq, timeout=timeout) as f:
                raw = f.read().decode('utf-8', 'replace')
                try:
                    return f.status, json.loads(raw)
                except Exception:
                    return f.status, {'_html': raw}
        except urllib.error.HTTPError as e:
            raw = e.read().decode('utf-8', 'replace')
            try:
                return e.code, json.loads(raw)
            except Exception:
                return e.code, {'_html': raw[:400]}
        except Exception as e:
            return None, {'_err': repr(e)}

    def _sys_user(self, action, username, role=None):
        backend = os.path.join(self.root, 'flask_backend')
        if action == 'create':
            code = ('import sys;sys.path.insert(0,r"%s");import database as d;'
                    'print("RESULT:%%r" %% (d.create_user(%r,"冒煙五條（暫時）",%r,%r),))'
                    % (backend, username, role, PW))
        else:
            code = ('import sys;sys.path.insert(0,r"%s");import database as d;'
                    'us=[u for u in d.list_users() if u["username"]==%r];'
                    '[d.delete_user(u["id"]) for u in us];'
                    'print("REMAIN:%%d" %% len([u for u in d.list_users() if u["username"]==%r]))'
                    % (backend, username, username))
        env = dict(os.environ)
        env['ATLAS_DB'] = self.db
        return subprocess.run([self.py, '-c', code], cwd=backend, capture_output=True,
                              text=True, encoding='utf-8', errors='replace', timeout=180, env=env)

    def _grant(self, model_id):
        """把目標 Model **暫時**分派給臨時 editor，回傳被加列的 header_id。

        ★為什麼非做不可（2026-08-07 bf 實得的真缺陷，不是演練環境特例）：
          `data_entry` 是唯一有 `ie_edit` 的角色（`database.py:462`；manager 只有
          `audit`／`base_data`），而 F-032 明訂「**編輯者只能編輯派給自己的**」。
          臨時建的 `_smk_ed` 身上**一個分派都沒有** → 冒煙4 的寫入必然被擋 →
          ⑦ 判紅 → **129 首裝會被自己的冒煙擋掉並自動還原**。
          bf 的 f-1 就是這樣紅的（第二次雙擊 exit 1；資料零損失，但安裝失敗）。

        ★**完全可逆**：`ie_assignments` 是 `INSERT OR IGNORE` 的**加列**表，
          `remove_ie_assignment(header_id, user_id)` 只刪這一對。
          ∴ 別人的分派一格都不會動 —— 不是「先清空再還原」那種會弄丟東西的做法。
        """
        backend = os.path.join(self.root, 'flask_backend')
        # ★2026-10-12(夜間工單演練實得的真缺陷,不是演練環境特例):指派前置條件(Model 與 ART 都要有才可指派,Jim 15:10)上線後,
        #   Model 欄匯空值的庫裡**沒有任何型體可經指派 API 派出去** ⇒ 原本走 `assign_model_to_user` 的這一步必然被擋 ⇒ 冒煙3-0 紅
        #   ⇒ ⑦ 判紅 ⇒ 129 首裝被自己的冒煙擋掉並自動還原(演練 3 實跑:安裝 exit 1)。
        #   做法:冒煙的臨時 editor 直接寫 `ie_assignments` 那幾列(只加 (header, 臨時帳號) 這一對,用完 `_revoke` 逐列刪)。
        #   這【不是】manager 的指派決定,不經指派 API,不動指派前置條件那道閘(它一個字沒改);臨時帳號也在冒煙結束時刪除。
        code = ('import sys,json;sys.path.insert(0,r"%s");import database as d;'
                'u=[x for x in d.list_users() if x["username"]==%r];'
                'c=d.get_conn() if u else None;'
                'hids=[x[0] for x in c.execute("SELECT DISTINCT header_id FROM ob_articles WHERE model_id=?",(%r,)).fetchall()] if u else [];'
                '[c.execute("INSERT OR IGNORE INTO ie_assignments(header_id,user_id,assigned_at) VALUES(?,?,datetime(%sNOW%s))",(h,u[0]["id"])) for h in hids];'
                '(c.commit(),c.close()) if u else None;'
                'r=({"ok":bool(hids),"header_ids":hids} if u else {"ok":False,"error":"no user"});'
                'print("GRANT:"+json.dumps(r,ensure_ascii=False))' % (backend, ROLES[1][0], model_id, chr(39), chr(39))).replace('NOW', 'now')
        env = dict(os.environ)
        env['ATLAS_DB'] = self.db
        p = subprocess.run([self.py, '-c', code], cwd=backend, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=180, env=env)
        for ln in (p.stdout or '').splitlines():
            if ln.startswith('GRANT:'):
                try:
                    r = json.loads(ln[6:])
                except Exception:
                    return []
                if r.get('ok'):
                    self.granted_hids = r.get('header_ids') or []
                    return self.granted_hids
                return []
        return []

    def _revoke(self):
        """精準移除剛剛加的那幾列（只刪 `(header_id, _smk_ed)` 這一對）。"""
        if not self.granted_hids:
            return True, '無需移除（本輪沒有加過分派）'
        backend = os.path.join(self.root, 'flask_backend')
        code = ('import sys;sys.path.insert(0,r"%s");import database as d;'
                'u=[x for x in d.list_users() if x["username"]==%r];'
                'uid=u[0]["id"] if u else None;'
                '[d.remove_ie_assignment(h,uid) for h in %r] if uid else None;'
                'left=[h for h in %r if any(a for a in d.get_ie_assignments(header_id=h) '
                '  if a.get("user_id")==uid)] if uid else [];'
                'print("REVOKE_LEFT:%%d" %% len(left))'
                % (backend, ROLES[1][0], self.granted_hids, self.granted_hids))
        env = dict(os.environ)
        env['ATLAS_DB'] = self.db
        p = subprocess.run([self.py, '-c', code], cwd=backend, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=180, env=env)
        out = (p.stdout or '')
        return ('REVOKE_LEFT:0' in out), (out.strip()[-120:] or (p.stderr or '').strip()[-120:])

    def login(self, user):
        rq = urllib.request.Request(
            self.base + '/api/login', method='POST',
            headers={'Content-Type': 'application/json'},
            data=json.dumps({'username': user, 'password': PW}).encode())
        try:
            with urllib.request.urlopen(rq, timeout=15) as f:
                return f.status, (f.getheader('Set-Cookie') or '').split(';')[0]
        except urllib.error.HTTPError as e:
            return e.code, ''
        except Exception:
            return None, ''

    # ── 五條 ──────────────────────────────────────────────────────────────────
    def one_root_login_page(self):
        st, b = self.http('/')
        html = b.get('_html', '') if isinstance(b, dict) else ''
        st2, b2 = self.http('/login')
        html2 = b2.get('_html', '') if isinstance(b2, dict) else ''
        # 判準是**登入頁的實體元件**（`#username`／`#password`），不是「回了 200」——
        # 200 回一個白畫面同樣是 200。
        has = ('id="username"' in html2 or "id='username'" in html2)
        return self.ck('冒煙1 根路徑進登入頁',
                       st in (200, 302, 301) and st2 == 200 and has,
                       '/ → HTTP %s；/login → HTTP %s，含 #username=%s' % (st, st2, has))

    def two_three_roles(self):
        ok, d = True, []
        for un, role in ROLES:
            st, ck = self.login(un)
            self.cookies[role] = ck
            d.append('%s(%s)=HTTP %s%s' % (un, role, st, '' if ck else ' 無 cookie'))
            if st != 200 or not ck:
                ok = False
        return self.ck('冒煙2 三角色各登入成功（manager／data_entry／read_only）', ok, '；'.join(d))

    def pick_target(self):
        """挑一個**既有**的 model 與既有的一列 —— 冒煙不在正式庫上新增東西。

        回傳 `(target, why, kind)`；`kind` ∈ `broken` / `nodata` / `''`。
        ★**「壞掉」與「還沒有資料」必須分開**：129 首次安裝當下**本來就一個 Model 都沒有**
          （`129_CUTOVER_PLAN` 第五部：更新**後**才由 manager 建 Model、搬 ART）。
          把「沒有 Model」判成冒煙失敗 → **129 首裝必然被自己的冒煙擋掉並自動還原**，
          而擋下來的原因與這次要裝的東西完全無關。同 `pre_health` 的形狀。
          但 `/api/models` **回非 200** 是真的壞掉 → 那要紅。
        """
        st, ml = self.http('/api/models', self.cookies.get('manager'))
        models = ml.get('models') if isinstance(ml, dict) else None
        if st != 200:
            return None, 'GET /api/models → HTTP %s（取數端點壞了）' % st, 'broken'
        if not models:
            return None, '現場目前一個 Model 都沒有（首裝時的正常狀態）', 'nodata'
        for m in models[:20]:
            mid = m.get('id') or m.get('model_id')
            if not mid:
                continue
            for eolr in (60, 120):
                st2, sh = self.http('/api/model/%s/ie?eolr=%d&segment=cutting' % (mid, eolr),
                                    self.cookies.get('data_entry'))
                if st2 != 200 or not isinstance(sh, dict):
                    continue
                for z in sh.get('zones', []):
                    for r in z.get('rows', []):
                        if r.get('seq'):
                            return ({'mid': mid, 'eolr': eolr, 'zone': z.get('zone') or r.get('zone'),
                                     'seq': r.get('seq'),
                                     'orig': r.get('actual_operators')}, '', '')
        return (None, '有 %d 個 Model 但都還沒有 IE 資料列（首裝後尚未建表時的正常狀態）'
                % len(models), 'nodata')

    def three_editor_page(self, tgt):
        st, b = self.http('/ie-edit?model_id=%s&eolr=%d&segment=cutting' % (tgt['mid'], tgt['eolr']),
                          self.cookies.get('data_entry'))
        html = b.get('_html', '') if isinstance(b, dict) else ''
        # 被踢回登入頁也會是 200 —— 所以同時要求「不是登入頁」且取數 API 回得出 zones。
        not_login = 'id="username"' not in html
        st2, sh = self.http('/api/model/%s/ie?eolr=%d&segment=cutting' % (tgt['mid'], tgt['eolr']),
                            self.cookies.get('data_entry'))
        zones = sh.get('zones') if isinstance(sh, dict) else None
        return self.ck('冒煙3 editor 進得了編輯頁（model %s／EOLR %d）' % (tgt['mid'], tgt['eolr']),
                       st == 200 and not_login and st2 == 200 and bool(zones),
                       '/ie-edit HTTP %s（非登入頁=%s）；取數 HTTP %s，zones=%s'
                       % (st, not_login, st2, len(zones) if zones else 0))

    def four_save_persists(self, tgt):
        orig = tgt['orig']
        probe = 7.0 if (orig is None or float(orig or 0) != 7.0) else 8.0
        body = {'eolr': tgt['eolr'], 'segment': 'cutting', 'zone': tgt['zone'],
                'seq': tgt['seq'], 'actual_operators': str(probe)}
        st, b = self.http('/api/model/%s/ie_row' % tgt['mid'], self.cookies.get('data_entry'),
                          'PUT', body)
        wrote = (st == 200 and isinstance(b, dict) and b.get('ok'))
        st2, sh = self.http('/api/model/%s/ie?eolr=%d&segment=cutting' % (tgt['mid'], tgt['eolr']),
                            self.cookies.get('data_entry'))
        got = None
        for z in (sh.get('zones', []) if isinstance(sh, dict) else []):
            for r in z.get('rows', []):
                if r.get('seq') == tgt['seq'] and (z.get('zone') or r.get('zone')) == tgt['zone']:
                    got = r.get('actual_operators')
        persisted = got is not None and float(got) == probe
        ok = self.ck('冒煙4 存一格後重開值還在（重讀一次當 oracle，不看存檔當下的回應）',
                     wrote and persisted,
                     '寫入 HTTP %s；重讀實得 %r（應為 %r）' % (st, got, probe))

        # ★寫回原值 —— 正式庫不留刮痕，且「已還原」自己也是一條斷言。
        back = {'eolr': tgt['eolr'], 'segment': 'cutting', 'zone': tgt['zone'],
                'seq': tgt['seq'],
                'actual_operators': '' if orig in (None, '') else str(orig)}
        st3, _ = self.http('/api/model/%s/ie_row' % tgt['mid'], self.cookies.get('data_entry'),
                           'PUT', back)
        st4, sh2 = self.http('/api/model/%s/ie?eolr=%d&segment=cutting' % (tgt['mid'], tgt['eolr']),
                             self.cookies.get('data_entry'))
        now = None
        for z in (sh2.get('zones', []) if isinstance(sh2, dict) else []):
            for r in z.get('rows', []):
                if r.get('seq') == tgt['seq'] and (z.get('zone') or r.get('zone')) == tgt['zone']:
                    now = r.get('actual_operators')
        same = (now is None and orig is None) or (
            now is not None and orig is not None and float(now) == float(orig))
        self.ck('冒煙4-r ★探針值已寫回原值（正式庫零刮痕）', same,
                '原值 %r ／ 還原後 %r（還原 HTTP %s）' % (orig, now, st3))
        return ok and same

    def five_readonly(self, tgt):
        ro = self.cookies.get('read_only')
        st, b = self.http('/api/model/%s/ie_row' % tgt['mid'], ro, 'PUT',
                          {'eolr': tgt['eolr'], 'segment': 'cutting', 'zone': tgt['zone'],
                           'seq': tgt['seq'], 'actual_operators': '99'})
        blocked = (st is not None and st != 200) or (isinstance(b, dict) and not b.get('ok'))
        st2, sh = self.http('/api/model/%s/ie?eolr=%d&segment=cutting' % (tgt['mid'], tgt['eolr']),
                            ro)
        after = None
        for z in (sh.get('zones', []) if isinstance(sh, dict) else []):
            for r in z.get('rows', []):
                if r.get('seq') == tgt['seq'] and (z.get('zone') or r.get('zone')) == tgt['zone']:
                    after = r.get('actual_operators')
        untouched = not (after is not None and float(after) == 99.0)
        # ★判準是**後端擋不擋**，不是畫面有沒有按鈕：前端灰底繞得過去（`_deploy_129.py:236` 同一句）。
        return self.ck('冒煙5 唯讀零可改入口（繞過畫面直打 API 一樣被擋）',
                       blocked and untouched,
                       'read_only PUT → HTTP %s；庫內實得 %r（不得是 99.0）' % (st, after))

    # ── 主流程 ────────────────────────────────────────────────────────────────
    def run(self):
        made = []
        try:
            for un, role in ROLES:
                p = self._sys_user('create', un, role)
                if p.returncode == 0:
                    made.append(un)
                else:
                    self.ck('冒煙0 建臨時帳號 %s' % un, False,
                            (p.stderr or p.stdout or '').strip()[-160:])
                    return False
            t0 = time.time()
            tgt, why, kind = None, '', 'broken'
            ok = self.one_root_login_page()
            ok = self.two_three_roles() and ok
            if ok:
                tgt, why, kind = self.pick_target()
            if not tgt:
                if kind == 'nodata' and ok:
                    # ★據實列為未驗項，不假裝驗過、也不假裝失敗（R6）。
                    self.degraded = True
                    self.ck('冒煙3〜5 ★無對象可測 → 列為**未驗項**（不擋安裝）', True, why)
                    self.ck('冒煙3〜5-w ★這三條這次**沒有驗到**，別當成驗過了', True,
                            '要驗請在 manager 建完 Model／IE 資料後，於 5010 走完整動線')
                    self.elapsed = time.time() - t0
                    return self.ck('冒煙T 已跑的條目在 %.0f 秒內跑完' % self.budget,
                                   self.elapsed <= self.budget, '實得 %.1f 秒' % self.elapsed)
                self.ck('冒煙3 editor 進得了編輯頁', False, '挑不到目標列：%s' % why)
                self.elapsed = time.time() - t0
                return False
            hids = self._grant(tgt['mid'])
            ok = self.ck('冒煙3-0 ★前提：把目標 Model 暫時分派給臨時 editor'
                         '（F-032 編輯者只能編輯派給自己的）', bool(hids),
                         'header_id=%s' % (hids or '分派失敗 → 冒煙4 必然被擋')) and ok
            ok = self.three_editor_page(tgt) and ok
            ok = self.four_save_persists(tgt) and ok
            ok = self.five_readonly(tgt) and ok
            self.elapsed = time.time() - t0
            # ★時限本身是一條斷言：計畫寫「30 秒內」，那它就是判準，不是願望。
            ok = self.ck('冒煙T 五條在 %.0f 秒內跑完' % self.budget,
                         self.elapsed <= self.budget,
                         '實得 %.1f 秒' % self.elapsed) and ok
            return ok
        finally:
            # ★順序：先撤分派再刪帳號。反過來的話 user_id 已經不在，
            #   `remove_ie_assignment` 拿不到 uid → 分派列會變成指向不存在使用者的孤兒。
            rok, rdetail = self._revoke()
            if self.granted_hids:
                self.ck('冒煙8 ★暫時分派已精準移除（別人的分派一格未動）', rok, rdetail)
            remain = []
            for un in made:
                p = self._sys_user('delete', un)
                out = (p.stdout or '')
                if 'REMAIN:0' not in out:
                    remain.append('%s→%s' % (un, out.strip()[-40:]))
            self.ck('冒煙9 臨時帳號已全數刪除（殘留 0）', not remain,
                    '殘留：%s' % ('；'.join(remain) if remain else '無'))


def run_smoke(root, db, port, python_exe, budget=BUDGET_S):
    s = Smoke(root, db, port, python_exe, budget)
    ok = s.run()
    return ok, s.checks, s.elapsed, s.degraded


def main():
    import argparse
    ap = argparse.ArgumentParser(description='129 冒煙五條（30 秒內）')
    ap.add_argument('--root', required=True)
    ap.add_argument('--db', required=True)
    ap.add_argument('--port', type=int, default=5000)
    ap.add_argument('--python', default=sys.executable)
    ap.add_argument('--budget', type=float, default=BUDGET_S)
    a = ap.parse_args()
    _emit('=' * 70)
    _emit('129 冒煙五條（129_CUTOVER_PLAN 第二部 ⑦）')
    _emit('=' * 70)
    ok, checks, el, degraded = run_smoke(a.root, a.db, a.port, a.python, a.budget)
    n_ok = len([c for c in checks if c['ok']])
    _emit('')
    _emit('%s 冒煙 %d 綠 / %d 紅%s%s'
          % ('[OK]' if ok else '[X] ', n_ok, len(checks) - n_ok,
             ('，%.1f 秒' % el) if el is not None else '',
             '　★三〜五條為未驗項（無對象可測）' if degraded else ''))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
