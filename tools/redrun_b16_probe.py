# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 16 批:要開瀏覽器的兩條(經 heavy.py run 4 起;一個變體一段,已跑完同 HEAD 的變體不重跑)。

  empty :第 155 條 §5-10-1 四層 —— 量表 = acc_032_recheck_b03_probe.empty() 原樣(判定 = acc_032_recheck_b03.seg15 原樣)。
  states:第 156 條 §第七部 12 種狀態 —— 量表 = acc_032_recheck_b04_probe.states() 原樣(判定 = acc_032_recheck_b04.seg03 原樣)。
每個變體 = HEAD 的 git archive 樹複本(base 不改)/ 另拷一份只改紅向欄那一處(逐字替換,每一對恰好 1 處,不然停)。
只把探針的 BOX(落檔夾)換成 沙盒\\redrun\\b16\\probe\\<組>_<變體>、tree() 換成那一份樹;站、庫、帳號照探針自己的(沙盒站 + 庫複本 + 沙盒帳號)。
用法:python tools\\redrun_b16_probe.py empty|states [變體 ...]
"""
import datetime
import hashlib
import io
import json
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import acc_032_recheck_b03_probe as B3P   # noqa: E402
import acc_032_recheck_b04_probe as B4P   # noqa: E402

PBOX = os.path.join(r'D:\smartpn-station\沙盒', 'redrun', 'b16', 'probe')
LIVE = r'D:\smartpn-station\station.db'

# (檔, 原句, 改成);一個變體可以多對,每一對都要恰好 1 處
VARIANTS = {
    'empty': {
        'base': [],
        # ① 格層:無值改顯 undefined(dec1 是畫面上【無值 ⇒ —】那一支)
        'cell': [('ie_model_edit.html', "function dec1(v){\n  if(v===null||v===undefined||v==='') return '—';",
                  "function dec1(v){\n  if(v===null||v===undefined||v==='') return 'undefined';")],
        # ① 第二趟:第一趟改 dec1 量到的 12 格「—」一格都沒變(那 12 格不是 dec1 畫的)⇒ 改畫那幾格的兩處(分區理論 / 實際人數格)
        'cell2': [('ie_model_edit.html', "    td.textContent = zTh[z]!==undefined ? dec1(zTh[z]) : '—';",
                   "    td.textContent = zTh[z]!==undefined ? dec1(zTh[z]) : 'undefined';"),
                  ('ie_model_edit.html', "    td.textContent = zAc[z]!==undefined ? dec1(zAc[z]) : '—';",
                   "    td.textContent = zAc[z]!==undefined ? dec1(zAc[z]) : 'undefined';")],
        # ③ 區塊層:母體 0 列改顯 0(不顯【尚無資料】)
        'block0': [('ie_matrix.html', "    bar.innerHTML = '<div class=\"stat\">尚無資料</div>';",
                    "    bar.innerHTML = '<div class=\"stat\">0</div>';")],
        # ④ 頁層:拿掉那一句說明
        'page': [('ie_list.html', "      T('list.empty')+(CAN_MANAGE()?T('list.empty.mgr'):T('list.empty.ed'))+'</td></tr>';",
                  "      ''+'</td></tr>';")],
    },
    'states': {
        'base': [],
        # 載入中改成空白(骨架列拿掉)
        'load': [('ie_model_edit.html', "    Array(6).fill('<div class=\"skel\"></div>').join('')+'</div></div>';",
                  "    ''+'</div></div>';")],
        # 無 Model 時 editor 也看得到新增鈕
        'nomodel': [('models.html', "(CAN_MANAGE? '<button class=\"btn g\" onclick=\"showAddModel(\\''+nmq+'\\')\">＋ 新增 Model</button>' : '')",
                     "(true? '<button class=\"btn g\" onclick=\"showAddModel(\\''+nmq+'\\')\">＋ 新增 Model</button>' : '')")],
        # 分區 0 列:常駐空白新增列不見
        'newrow': [('ie_model_edit.html', "  h+=rowHtml(z.zone,{seq:nx},cols,posts,z.std_source,true);",
                    "  h+='';")],
        # 存檔中鈕沒 disabled
        'saving': [('ie_model_edit.html', "  if(sb){ sb.disabled=true; sb.textContent=AtlasI18n.t('btn.saving'); }",
                    "  if(sb){ sb.textContent=AtlasI18n.t('btn.saving'); }")],
        # 失敗提示條顯示堆疊
        'stack': [('ie_model_edit.html', "    msg(AtlasI18n.t('st.savefail',{e:shown}),false);",
                   "    msg(AtlasI18n.t('st.savefail',{e:shown})+' Traceback (most recent call last): File \"app.py\", line 1',false);")],
        # 權限不足:入口顯示後禁用(不是不顯示)
        'perm': [('ie_model_edit.html', "  if(ROLE_READY && READONLY && b){ b.remove(); }", "  if(false){ b.remove(); }"),
                 ('ie_model_edit.html', "      b.style.display='none'; b.removeAttribute('data-locked'); b.disabled=false;",
                  "      b.style.display=''; b.removeAttribute('data-locked'); b.disabled=true;")],
        # 權限不足 第二趟:第一趟改的 #btn-save 那一段 viewer 開頁時畫面上一顆都沒出現(鈕在別處先被 .remove())⇒ 改送審鈕那一處:不拿掉、改成顯示 + disabled
        'perm2': [('ie_model_edit.html', "    if(sb) sb.remove();\n    if(wb) wb.remove();",
                   "    if(sb){ sb.style.display=''; sb.disabled=true; }\n    if(wb) wb.remove();")],
        # 已駁回輸入格仍唯讀(駁回當成待審凍結)
        'reject': [('ie_model_edit.html', "  PENDING = (REVIEW.status==='pending');",
                    "  PENDING = (REVIEW.status==='pending' || REVIEW.status==='rejected');")],
        # 離線沒有橫幅
        'offline': [('ie_model_edit.html', "  const b=$('offbar'); if(b) b.classList.toggle('on',!!on);",
                     "  const b=$('offbar'); if(b) b.classList.toggle('on',false);")],
    },
}


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def rmtree(p):
    def onerr(f, path, _):
        os.chmod(path, 0o666)
        f(path)
    shutil.rmtree(p, onerror=onerr)


def make_tree(base, grp, var, pairs):
    """base 樹另拷一份,逐對替換(恰好 1 處);回 (樹, 造上去的說明)。"""
    if not pairs:
        return base, '原樣(HEAD 樹)'
    t = os.path.join(PBOX, 'tree_%s_%s' % (grp, var))
    if os.path.isdir(t):
        rmtree(t)
    shutil.copytree(base, t)
    made = []
    for rel, a, b in pairs:
        p = os.path.join(t, rel)
        src = io.open(p, encoding='utf-8', newline='').read()
        if '\r\n' in src:
            a, b = a.replace('\n', '\r\n'), b.replace('\n', '\r\n')
        n = src.count(a)
        if n != 1:
            raise AssertionError('破壞造不上去:%s 裡原句命中 %d 處(要 1):%s' % (rel, n, a[:80]))
        io.open(p, 'w', encoding='utf-8', newline='').write(src.replace(a, b))
        assert sha(p) != sha(os.path.join(base, rel)), rel
        made.append('%s:「%s」→「%s」' % (rel, a.strip()[:70], b.strip()[:70]))
    return t, ';'.join(made)


def run(grp, var):
    mod = B3P if grp == 'empty' else B4P
    vbox = os.path.join(PBOX, '%s_%s' % (grp, var))
    mk = os.path.join(vbox, '_done.json')
    h = mod.head()
    if os.path.exists(mk):
        d = json.load(io.open(mk, encoding='utf-8'))
        if d.get('head') == h and d.get('rc') == 0:
            print('%s / %s:已跑過(%s),不重跑' % (grp, var, d.get('at')), flush=True)
            return 0
    os.makedirs(vbox, exist_ok=True)
    orig_box, orig_tree = mod.BOX, mod.tree
    mod.BOX = os.path.join(PBOX, 'basetree')          # HEAD 樹複本放這裡(各組共用)
    os.makedirs(mod.BOX, exist_ok=True)
    base = orig_tree()
    t, made = make_tree(base, grp, var, VARIANTS[grp][var])
    mod.BOX = vbox
    mod.tree = lambda: t
    t0 = datetime.datetime.now()
    try:
        rc = mod.empty() if grp == 'empty' else mod.states()
    finally:
        mod.BOX, mod.tree = orig_box, orig_tree
    io.open(os.path.join(vbox, 'variant.json'), 'w', encoding='utf-8').write(json.dumps(
        {'組': grp, '變體': var, '樹': t, '造上去': made, '造上去了': bool(VARIANTS[grp][var]) or var == 'base'}, ensure_ascii=False, indent=1))
    io.open(mk, 'w', encoding='utf-8').write(json.dumps({'head': h, 'rc': rc, 'at': t0.isoformat(timespec='seconds'),
                                                          '秒': round((datetime.datetime.now() - t0).total_seconds())}, ensure_ascii=False))
    if t != base:
        rmtree(t)
    print('%s / %s:rc=%s(%s 秒)' % (grp, var, rc, round((datetime.datetime.now() - t0).total_seconds())), flush=True)
    return rc


def main():
    grp = sys.argv[1]
    vs = sys.argv[2:] or list(VARIANTS[grp])
    s0 = sha(LIVE)
    n = len(vs)
    rcs = []
    for i, v in enumerate(vs, 1):
        print('第 %d 段 / 共 %d 段:%s / %s' % (i, n, grp, v), flush=True)
        rcs.append(run(grp, v))
    s1 = sha(LIVE)
    print('5140 station.db 開場 = 收尾:%s' % (s0 == s1), flush=True)
    return 0 if s0 == s1 and not any(rcs) else 1


if __name__ == '__main__':
    sys.exit(main())
