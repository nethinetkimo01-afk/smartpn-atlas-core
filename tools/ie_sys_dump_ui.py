#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ie_sys_dump_ui.py —— 把「列表頁實際渲染哪幾欄」與「每個動作真的點一次會怎樣」
機械地吐成 CSV。

**這支程式不做判定**：它開真的瀏覽器、登真的帳號、按真的按鈕，把發生的事抄下來。
抓不到的欄位一律留空（不寫「未查」、不猜）。

★破壞性動作（刪 Model／刪鞋名／解鎖…）一律**按到確認框為止就取消**——
  記到的是「這顆鈕真的會彈出什麼」，而不是把驗收資料刪掉。
★真鞋名不入 CSV：所有輸出經 `_mask()` 換成 «真名»（入規27）。

用法：
    set ATLAS_BASE=http://127.0.0.1:5010
    python tools/ie_sys_dump_ui.py
"""
import csv
import io
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT_DIR = os.path.join(ROOT, "00_HANDOFF")

BASE = os.environ.get("ATLAS_BASE", "http://127.0.0.1:5010")
PW = os.environ.get("ATLAS_DEMO_PW", "jimdemo2026")
ROLES = [("demo_mgr", "manager"), ("demo_ed", "data_entry"), ("tongcai", "read_only")]

from playwright.sync_api import sync_playwright                # noqa: E402


def log(*a):
    sys.stderr.write(" ".join(str(x) for x in a) + "\n")
    sys.stderr.flush()


# ── 真名遮罩 ────────────────────────────────────────────────────────────────
# ★遮罩清單**從真庫全量載入**（`ob_header.model_name`＋`model.display_name`＋
#   `ob_articles.art`），不是只擋幾個手挑的名字 —— 只擋三個的話，畫面上隨便一列
#   別的鞋型就把真名帶出去了（實得：對話框標題與 onclick 參數各漏一次）。
import sqlite3                                                  # noqa: E402

SANDBOX_DB = os.environ.get(
    "ATLAS_SANDBOX_DB",
    os.path.join(os.environ.get("TEMP", "."), "layout_sandbox_5010.db"))

_NAMES = []
_NAMES_NORM = []


def _load_names():
    vals = set()
    try:
        c = sqlite3.connect("file:%s?mode=ro" % SANDBOX_DB, uri=True)
        for q in ("SELECT model_name FROM ob_header",
                  "SELECT display_name FROM model",
                  "SELECT art FROM ob_articles"):
            try:
                for (v,) in c.execute(q):
                    if v and len(str(v).strip()) >= 4:
                        vals.add(str(v).strip())
            except Exception:
                pass
        c.close()
    except Exception:
        pass
    out = set()
    for v in vals:
        out.add(v)
        out.add(re.sub(r"\s+", " ", v))
        # 畫面會截斷顯示 → 前綴也要擋
        for k in range(6, len(v)):
            out.add(v[:k])
            out.add(re.sub(r"\s+", " ", v[:k]))
    return sorted((x for x in out if len(x) >= 4), key=len, reverse=True)


_ALL = _load_names()
_NAMES[:] = _ALL
_NAMES_NORM[:] = _ALL


def _mask(s):
    """真名遮罩。★空白正規化前後都要比對 —— `innerText` 會把連續空白壓成一個。"""
    s = "" if s is None else str(s)
    for v in _NAMES:
        if v and v in s:
            s = s.replace(v, "«真名»")
    s = re.sub(r"\s+", " ", s).strip()
    for v in _NAMES_NORM:
        if v and v in s:
            s = s.replace(v, "«真名»")
    return re.sub(r"(«真名»)+", "«真名»", s)



def read(p):
    with io.open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


LIST_SRC = read(os.path.join(ROOT, "ie_list.html"))


# ══════════════════════════════════════════════════════════════════════════════
# A. 列表頁：實際渲染的 <th> 順序 ＋ 每欄的值從哪來
# ══════════════════════════════════════════════════════════════════════════════
HEAD_LIST = ["欄序", "欄位名", "性質", "值從哪來", "規則"]


def block_td_sources():
    """從 ie_list.html 的 Model 列渲染段，依序抽出每個 <td> 的值運算式。"""
    i = LIST_SRC.find("b.rows.forEach((r,i)=>{")
    if i < 0:
        return []
    body = LIST_SRC[i:LIST_SRC.find("  });", i)]
    out = []
    for m in re.finditer(r"<td[^>]*>'\+\s*([^+]*(?:\+[^<']*)?)", body):
        expr = m.group(1).strip().rstrip("+").strip()
        out.append(expr)
    # 沒有 '+ 的靜態 td（如 <td class="mk"></td>）補空
    return out


def dump_list_page(pg):
    pg.goto(BASE + "/app#ie", wait_until="networkidle")
    fr = pg.frame(name="frame-ie")
    fr.wait_for_load_state("networkidle")
    fr.wait_for_timeout(1200)

    ths = fr.eval_on_selector_all(
        "table thead th", "els=>els.map(e=>e.innerText.trim())")
    # 每欄的 rowspan 與有無輸入控件（取第一列 Model 列實測）
    meta = fr.evaluate("""()=>{
        const tr=document.querySelector('tr.mrow[data-model]');
        if(!tr) return [];
        return Array.from(tr.cells).map(c=>({rs:c.getAttribute('rowspan')||'',
            cls:c.className||'', inp:c.querySelectorAll('input,select,textarea').length}));
    }""")
    srcs = block_td_sources()
    # ★「我的」欄是條件渲染（showMine）：manager 身分不畫這一格，
    #   但原始碼裡它仍是第一個 <td> → 不對齊就會整排右移一欄。
    #   以畫面實得為準：沒有 td.mineflag 就把它從來源清單裡拿掉。
    has_mine = fr.locator("tr.mrow[data-model] td.mineflag").count() > 0
    if not has_mine and srcs and "tag-mine" in srcs[0]:
        srcs = srcs[1:]

    rows = []
    for i, name in enumerate(ths):
        m = meta[i] if i < len(meta) else {}
        rule = []
        if m.get("rs"):
            rule.append("rowspan=%s" % m["rs"])
        rows.append([i + 1, _mask(name),
                     "手工" if m.get("inp") else "",
                     _mask(srcs[i]) if i < len(srcs) else "",
                     "；".join(rule)])
    return rows, ths


# ══════════════════════════════════════════════════════════════════════════════
# B. 動作：每一顆按鈕／右鍵項真的點一次
# ══════════════════════════════════════════════════════════════════════════════
HEAD_ACT = ["畫面", "動作/欄位", "誰能做", "做了會怎樣", "備註"]


def observe(ctx, before_url):
    """點完之後畫面上真的發生什麼：對話框？訊息？換頁？什麼都沒有？"""
    ctx.wait_for_timeout(700)
    out = []
    try:
        if ctx.locator("#atlas-dlg").count():
            t = ctx.locator("#atlas-dlg-title").inner_text()
            has_in = ctx.locator("#atlas-dlg-input").count() > 0
            out.append("彈出對話框「%s」%s" % (_mask(t), "（有輸入框）" if has_in else "（確認框）"))
            ctx.locator("#atlas-dlg-cancel").click()
            ctx.wait_for_timeout(250)
    except Exception:
        pass
    try:
        if ctx.locator("#msg").count():
            t = ctx.locator("#msg").inner_text().strip()
            if t:
                out.append("訊息：%s" % _mask(t))
    except Exception:
        pass
    return out


def frame_url(page):
    f = page.frame(name="frame-ie")
    return f.url if f else ""


def click_and_record(page, ctx, screen, label, role, sel, note="", fp_before=None):
    before = page.url
    fbefore = frame_url(page)
    try:
        ctx.locator(sel).first.click(timeout=4000)
    except Exception as e:
        return [screen, label, role, "點不到（%s）" % type(e).__name__, note]
    ev = observe(ctx, before)
    if fp_before is not None:
        fp_after = fingerprint(ctx)
        if fp_after and fp_after != fp_before:
            ev.append("畫面文字改變")
    after = page.url
    if after != before:
        ev.append("換頁 → %s" % after.replace(BASE, ""))
    fafter = frame_url(page)
    if fafter and fafter != fbefore:
        ev.append("內框換頁 → %s" % fafter.replace(BASE, ""))
    return [screen, label, role, "；".join(ev) if ev else "沒有反應", note]


def reset_list(pg):
    """回到列表頁的乾淨狀態。

    ★一定要 reload：`/app#ie` 只有 hash 不同時 `goto` 不會重新載入，
      而「編製表」那顆鈕會把 iframe 導到 /bianche —— 不 reload 的話，
      後面每一顆鈕都會回報「點不到」，那是量測失準，不是系統壞了。
    """
    pg.goto(BASE + "/app#ie", wait_until="domcontentloaded")
    # ★語言鈕會把 ie_lang 寫進 localStorage → 不還原的話，後面每一列都變成越文，
    #   那是量測被前一個動作汙染，不是系統行為。
    try:
        pg.evaluate("()=>{try{localStorage.setItem('ie_lang','zh')}catch(e){}}")
    except Exception:
        pass
    pg.reload(wait_until="networkidle")
    fr = pg.frame(name="frame-ie")
    if fr:
        fr.wait_for_load_state("networkidle")
        fr.wait_for_timeout(700)
    return fr


def fingerprint(fr):
    """畫面文字指紋：語言切換這類「只改文字」的動作，靠它才看得出有沒有反應。"""
    try:
        return fr.evaluate(
            "()=>Array.from(document.querySelectorAll('table thead th,button'))"
            ".map(e=>e.innerText.trim()).join('|')")
    except Exception:
        return ""


def login(pg, user):
    pg.goto(BASE + "/login", wait_until="domcontentloaded")
    pg.locator("#username").fill(user)
    pg.locator("#password").fill(PW)
    pg.locator("#btnLogin").click()
    pg.wait_for_url(re.compile(r"/(app|allocation)"), timeout=20000)
    pg.wait_for_load_state("networkidle")


def dump_actions(p):
    rows = []
    for user, role in ROLES:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1900, "height": 1200})
        try:
            login(pg, user)
        except Exception:
            rows.append(["登入", user, role, "登入後未導向 /app 或 /allocation", ""])
            b.close()
            continue

        # ── 列表頁：頂部按鈕 ──────────────────────────────────────────────
        fr = pg.frame(name="frame-ie")
        if fr:
            fr.wait_for_load_state("networkidle")
            fr.wait_for_timeout(1000)
            btns = fr.eval_on_selector_all(
                "button", "els=>els.map(e=>[e.id||'',e.innerText.trim()].join('|'))")
            for spec in btns:
                bid, txt = spec.split("|", 1)
                if not bid:
                    continue
                rows.append(click_and_record(pg, fr, "列表頁", "按鈕 %s（%s）" % (txt, bid),
                                             role, "#" + bid, fp_before=fingerprint(fr)))
                fr = reset_list(pg)

            # ── 列表頁：右鍵 Model 列 → 選單有哪幾項，逐項點 ──────────────
            has_row = fr.locator("tr.mrow[data-model]").count() > 0
            if has_row:
                fr.locator("tr.mrow[data-model]").first.click(button="right")
                fr.wait_for_timeout(500)
                items = fr.eval_on_selector_all(
                    "#ctx > div[id]", "els=>els.map(e=>[e.id,e.innerText.trim()].join('|'))")
                rows.append(["列表頁", "右鍵 model 列（選單項目）", role,
                             "／".join(_mask(x.split("|", 1)[1]) for x in items) or "選單是空的",
                             "id: " + ",".join(x.split("|")[0] for x in items)])
                for spec in items:
                    iid, txt = spec.split("|", 1)
                    fr.locator("tr.mrow[data-model]").first.click(button="right")
                    fr.wait_for_timeout(350)
                    rows.append(click_and_record(pg, fr, "列表頁",
                                                 "右鍵→%s（%s）" % (txt, iid), role, "#" + iid))
                    fr = reset_list(pg)

                # ── 雙擊三種格子 ────────────────────────────────────────
                for cls, name in (("td.mk", "model 格"), ("td.shoe", "鞋名格"),
                                  ("td.arts-cell", "ART 格")):
                    fb = frame_url(pg)
                    fr.locator("tr.mrow[data-model] " + cls).first.dblclick()
                    ev = observe(fr, pg.url)
                    if pg.url != BASE + "/app#ie":
                        ev.append("換頁 → %s" % pg.url.replace(BASE, ""))
                    fa = frame_url(pg)
                    if fa and fa != fb:
                        ev.append("內框換頁 → %s" % fa.replace(BASE, ""))
                    rows.append(["列表頁", "左鍵雙擊 %s" % name, role,
                                 "；".join(ev) if ev else "沒有反應", ""])
                    fr = reset_list(pg)
            else:
                rows.append(["列表頁", "右鍵 model 列", role, "這個角色看不到任何 model 列", ""])

        # ── /models 頁 ────────────────────────────────────────────────────
        r = pg.goto(BASE + "/models", wait_until="networkidle")
        pg.wait_for_timeout(1200)
        if r and r.status >= 400:
            rows.append(["Model管理頁", "開頁", role, "HTTP %d" % r.status, ""])
        else:
            seen = set()
            specs = pg.eval_on_selector_all(
                "button", "els=>els.map(e=>[(e.getAttribute('onclick')||''),e.innerText.trim()].join('|'))")
            for spec in specs:
                oc, txt = spec.split("|", 1)
                # ★★先遮罩再正規化數字。順序反過來的話，鞋名裡的數字會先被換成 N
                #   （`1609ER` → `NER`），遮罩的字串比對就對不上，而字母部分仍是真名
                #   —— 實得：data_leak_gate L2 當場擋下 push，9 列全中。
                key = re.sub(r"\d+", "N", _mask(oc))
                if not oc or key in seen:
                    continue
                seen.add(key)
                rows.append(click_and_record(
                    pg, pg, "Model管理頁", "按鈕 %s" % _mask(txt), role,
                    'button[onclick="%s"]' % oc.replace('"', '\\"'),
                    "onclick=%s" % key))
                pg.goto(BASE + "/models", wait_until="networkidle")
                pg.wait_for_timeout(900)
            # MP 六格是不是可輸入
            mp = pg.evaluate("""()=>{
                const a=Array.from(document.querySelectorAll('input.mp-e'));
                return {總數:a.length, 停用中:a.filter(x=>x.disabled).length,
                        可輸入:a.filter(x=>!x.disabled).length};}""")
            rows.append(["Model管理頁", "MP EOLR 六格 input.mp-e", role,
                         "共 %d 格：可輸入 %d、disabled %d"
                         % (mp["總數"], mp["可輸入"], mp["停用中"]), ""])

        # ── 編輯頁 ────────────────────────────────────────────────────────
        mid = pg.evaluate("""()=>{const t=document.querySelector('.model[data-model]');
                               return t?t.getAttribute('data-model'):null;}""")
        if mid:
            pg.goto(BASE + "/ie-edit?model_id=%s&eolr=60&segment=cutting" % mid,
                    wait_until="networkidle")
            pg.wait_for_timeout(1500)
            specs = pg.eval_on_selector_all(
                "button[id]", "els=>els.map(e=>[e.id,e.innerText.trim()].join('|'))")
            rows.append(["編輯頁", "頂部按鈕清單", role,
                         "／".join(_mask(x.split("|", 1)[1]) or x.split("|")[0] for x in specs),
                         "id: " + ",".join(x.split("|")[0] for x in specs)])
            # 右鍵／插入／拖拉在編輯頁存不存在（實測，不看註解）
            probe = pg.evaluate("""()=>({
                右鍵選單元素: document.querySelectorAll('#ctx,[id^=ctx-]').length,
                draggable元素: document.querySelectorAll('[draggable=true]').length,
                contextmenu監聽: (document.body.oncontextmenu?1:0),
                表格列數: document.querySelectorAll('#grid tbody tr').length,
                輸入格數: document.querySelectorAll('#grid input').length,
                唯讀格數: document.querySelectorAll('#grid input[readonly],#grid input[disabled]').length
            })""")
            for k, v in probe.items():
                rows.append(["編輯頁", k, role, str(v), ""])
        b.close()
    return rows


def write_csv(path, head, rows):
    with io.open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows(rows)
    log("寫出 %s（%d 列）" % (path, len(rows)))


def main():
    log("── 掃描來源 ──")
    log("  站台      : %s" % BASE)
    log("  掃描時點  : %s" % time.strftime("%Y-%m-%d %H:%M:%S"))
    log("  角色      : %s" % ", ".join("%s(%s)" % r for r in ROLES))
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1900, "height": 1200})
        login(pg, "demo_mgr")
        lst, ths = dump_list_page(pg)
        log("  列表頁實得 th：%s" % ths)
        b.close()
        write_csv(os.path.join(OUT_DIR, "IE_SYS_DUMP_列表頁.csv"), HEAD_LIST, lst)
        write_csv(os.path.join(OUT_DIR, "IE_SYS_DUMP_動作.csv"), HEAD_ACT, dump_actions(p))


if __name__ == "__main__":
    main()
