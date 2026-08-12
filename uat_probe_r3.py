# -*- coding: utf-8 -*-
r"""R3（ORDERS_20260812_2230）：C-016「切段更新 URL」**紅向**。

C-016 已實作（`_syncUrl()` ＋ `history.replaceState`，`setSeg`／`setEolr` 各呼叫一次），
但紅向未跑 —— 而**沒紅過的斷言可能根本沒在測東西**。本支補跑。

判準（綠向）
  切到針車 → F5 → **仍在針車**；按瀏覽器上一頁 → 回**列表**（不是回裁斷）
紅向
  抽掉 `_syncUrl` 呼叫 → F5 **回裁斷段**；還原 → 仍在針車

★不只看 URL，一併看**畫面真的畫出哪一段**：
  URL 對而畫面沒跟上（或反過來）都是真實的壞法，只驗一邊會漏。
  ∴ 每次都同時取 `segment` 參數與 `table.zt` 的 zone 清單。
★`ie_model_edit.html` 內含 **4 個 NUL 位元組** —— 這正是「禁 grep 掃 HTML」的原因
  （grep 遇 NUL 會把整個檔當二進位靜默跳過，回 0 命中而不報錯）。
  本支一律 python 逐行實讀。
"""
import hashlib
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from uat_probe_b import BASE, login, start  # noqa: E402
from uat_probe_r2 import seed  # noqa: E402

PAGE = os.path.join(ROOT, 'ie_model_edit.html')

# 突變錨點：setSeg／setEolr 兩行一起換，**整塊**當錨點以保證唯一。
ANCHOR = ("async function setSeg(s){ SEG=s; _syncUrl(); await load(); }\n"
          "async function setEolr(e){ EOLR=e; _syncUrl(); await load(); }")
MUTANT = ("async function setSeg(s){ SEG=s; await load(); }\n"
          "async function setEolr(e){ EOLR=e; await load(); }")

CUT_ZONES = {'裁斷機', 'ATOM', 'EMMA', 'Laser', 'YINGHUI', '移印', '轉印', '裁斷手工'}

R = []


def ck(name, ok, detail=''):
    R.append((name, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', name,
                         ('\n        └─ %s' % detail) if detail else ''))
    return bool(ok)


def rd():
    with open(PAGE, 'rb') as f:
        return f.read()


def wr(b):
    with open(PAGE, 'wb') as f:
        f.write(b)


def nl(s, raw):
    """把錨點的換行對齊檔案實際用的換行（本檔是 CRLF）。"""
    return s.replace('\n', '\r\n') if b'\r\n' in raw else s


OBSERVE = """()=>{
  const u=new URL(location.href);
  return {
    href: location.pathname + location.search,
    segment: u.searchParams.get('segment'),
    eolr: u.searchParams.get('eolr'),
    zones: [...document.querySelectorAll('table.zt')].map(t=>t.dataset.zone)
  };
}"""


def seg_of(obs):
    """畫面上**實際**畫出來的是哪一段 —— 由 zone 清單反推，不看 URL。"""
    z = set(obs.get('zones') or [])
    if not z:
        return '(沒有任何 table.zt)'
    return 'cutting' if (z & CUT_ZONES) else 'stitching/other'


def scenario(pg, mid, tag):
    """切到針車 → F5 → 上一頁。回三個觀測點。"""
    pg.goto(BASE + '/ie-list', wait_until='networkidle')
    pg.wait_for_timeout(600)
    pg.goto(BASE + '/ie-edit?model_id=%d&eolr=60&segment=cutting' % mid,
            wait_until='networkidle')
    pg.wait_for_timeout(1400)
    before = pg.evaluate(OBSERVE)

    tab = pg.locator('#tab-stitching')
    if not tab.count():
        return {'err': '找不到 #tab-stitching', 'before': before}
    tab.click()
    pg.wait_for_timeout(1400)
    after_tab = pg.evaluate(OBSERVE)

    pg.reload(wait_until='networkidle')
    pg.wait_for_timeout(1600)
    after_f5 = pg.evaluate(OBSERVE)

    pg.go_back(wait_until='networkidle')
    pg.wait_for_timeout(1400)
    after_back = pg.evaluate(OBSERVE)

    print('   [%s] 進場        = %s（畫面段=%s）'
          % (tag, before['href'], seg_of(before)))
    print('   [%s] 點針車頁籤後 = %s（畫面段=%s）'
          % (tag, after_tab['href'], seg_of(after_tab)))
    print('   [%s] F5 後        = %s（畫面段=%s）'
          % (tag, after_f5['href'], seg_of(after_f5)))
    print('   [%s] 按上一頁後   = %s'
          % (tag, after_back['href']))
    return {'before': before, 'tab': after_tab, 'f5': after_f5, 'back': after_back}


def main():
    raw0 = rd()
    sha0 = hashlib.sha256(raw0).hexdigest()
    print('=' * 96)
    print('R3 · C-016 切段更新 URL —— 紅向補跑')
    print('ie_model_edit.html SHA256 = %s（%d B，NUL %d 個）'
          % (sha0, len(raw0), raw0.count(b'\x00')))
    print('=' * 96)

    a = nl(ANCHOR, raw0).encode('utf-8')
    n = raw0.count(a)
    ck('P-0 前提：突變錨點在檔內**恰好 1 次**（不唯一就不准 replace）',
       n == 1, '命中 %d 次' % n)
    if n != 1:
        return 2

    info, log = seed()
    if not info:
        print('種子失敗：' + log[:400])
        return 2
    mid = info['m1']
    print('種子：%s（用 100-1，model_id=%d）'
          % (json.dumps(info, ensure_ascii=False), mid))

    srv = start()
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            try:
                pg = br.new_context(viewport={'width': 1500, 'height': 950}).new_page()
                login(pg, 'uadm')

                # ── 綠向 ────────────────────────────────────────────────
                print('\n── 綠向：C-016 在（_syncUrl 有被呼叫）──')
                g = scenario(pg, mid, '綠')
                ck('綠向 前提：進場時真的在裁斷段（不然後面切段沒有意義）',
                   g['before']['segment'] == 'cutting'
                   and seg_of(g['before']) == 'cutting',
                   'segment=%s 畫面段=%s'
                   % (g['before']['segment'], seg_of(g['before'])))
                ck('綠向  點針車頁籤 → URL 的 segment 變成 stitching',
                   g['tab']['segment'] == 'stitching',
                   'segment=%s' % g['tab']['segment'])
                ck('綠向  ★F5 後**仍在針車**（URL 與畫面都是）',
                   g['f5']['segment'] == 'stitching'
                   and seg_of(g['f5']) != 'cutting',
                   'segment=%s 畫面段=%s'
                   % (g['f5']['segment'], seg_of(g['f5'])))
                ck('綠向  ★按上一頁 → 回**列表**（不是回裁斷段）',
                   '/ie-list' in g['back']['href'],
                   '上一頁落點=%s' % g['back']['href'])

                # ── 紅向：抽掉 _syncUrl 呼叫 ────────────────────────────
                print('\n── 紅向：抽掉 _syncUrl 呼叫，F5 必須被丟回裁斷段 ──')
                wr(raw0.replace(a, nl(MUTANT, raw0).encode('utf-8')))
                try:
                    r_ = scenario(pg, mid, '紅')
                    ck('紅向 前提：突變後進場仍在裁斷段',
                       r_['before']['segment'] == 'cutting',
                       'segment=%s' % r_['before']['segment'])
                    ck('紅向  點針車頁籤後 URL **不再**跟著變（_syncUrl 沒了）',
                       r_['tab']['segment'] == 'cutting',
                       'segment=%s（應停在 cutting）' % r_['tab']['segment'])
                    ck('紅向  ★F5 後**被丟回裁斷段** → 證綠向那條真的在測 C-016',
                       r_['f5']['segment'] == 'cutting'
                       and seg_of(r_['f5']) == 'cutting',
                       'segment=%s 畫面段=%s'
                       % (r_['f5']['segment'], seg_of(r_['f5'])))
                finally:
                    wr(raw0)

                # ── 還原後複驗 ──────────────────────────────────────────
                print('\n── 還原後複驗 ──')
                sha1 = hashlib.sha256(rd()).hexdigest()
                ck('還原  ie_model_edit.html 逐位元還原（SHA 相同）',
                   sha1 == sha0, '還原後 %s' % sha1)
                g2 = scenario(pg, mid, '還原')
                ck('還原  F5 後又**仍在針車**（證紅是突變造成的，不是環境壞了）',
                   g2['f5']['segment'] == 'stitching'
                   and seg_of(g2['f5']) != 'cutting',
                   'segment=%s 畫面段=%s'
                   % (g2['f5']['segment'], seg_of(g2['f5'])))
                ck('還原  按上一頁仍回列表',
                   '/ie-list' in g2['back']['href'],
                   '上一頁落點=%s' % g2['back']['href'])
            finally:
                br.close()
    finally:
        wr(raw0)                      # 任何例外都要把頁面放回去
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except Exception:
            srv.kill()

    ck('收尾  檔案最終狀態 = 原始 SHA',
       hashlib.sha256(rd()).hexdigest() == sha0)

    g = sum(1 for _, ok in R if ok)
    r = len(R) - g
    print('\n' + '=' * 96)
    print('%d 綠 / %d 紅   （共 %d 條）' % (g, r, len(R)))
    for nme, ok in R:
        if not ok:
            print('  紅 - %s' % nme)
    print('=' * 96)
    return 0 if r == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
