# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 16 批:HTTP 那一層(Flask test_client,不開瀏覽器、不起服務)。
量表 = tools\\acc_032_recheck_b04_http.py 原樣(第 160 條 §8-3 兩條路 + 反審核那一動;第 4 批「查 · 已實作退回」seg09 讀的那一份),
只把落檔夾 BOX 換到 沙盒\\redrun\\b16\\http,破壞案(PATCH)另加本批的兩案(逐字替換,命中要恰好 1 處,不然 assert 停)。
跑完另外回沙盒庫查:反審核那一顆(M2)與對照組(M1,仍通過)各 header 的 ie_stage.is_approved、lock_history 列數(8-3 驗收欄
【按【反審核】⇒ 200 且 unlocked 1 / unapproved_review_id → ie_stage.is_approved → 0】)。
用法:python tools\\redrun_b16_http.py --out <json> [--patch B16_UNLOCK0|B16_KEEPAPPR]
"""
import io
import json
import os
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import acc_032_recheck_b04_http as H   # noqa: E402

H.BOX = os.path.join(r'D:\smartpn-station\沙盒', 'redrun', 'b16', 'http')
os.makedirs(H.BOX, exist_ok=True)

H.PATCH.update({
    # 160 ④-a:反審核回的 unlocked 改成 0
    'B16_UNLOCK0': ('flask_backend/database.py', "            'unapproved_review_id': new_id, 'unlocked': res.get('count', 0)}",
                    "            'unapproved_review_id': new_id, 'unlocked': 0}"),
    # 160 ④-b:unlock_stage 不把 ie_stage.is_approved 設回 0(只改 unlock_stage 那一處;docstring 那一行一起當錨,恰好 1 處)
    'B16_KEEPAPPR': ('flask_backend/database.py',
                     "    \"\"\"解鎖：把該 header 的鎖定版解除(is_approved 全設 0)。限 admin/manager 呼叫。\"\"\"\n    conn = get_conn()\n    try:\n"
                     "        conn.execute('UPDATE ie_stage SET is_approved=0 WHERE header_id=?', (header_id,))",
                     "    \"\"\"解鎖：把該 header 的鎖定版解除(is_approved 全設 0)。限 admin/manager 呼叫。\"\"\"\n    conn = get_conn()\n    try:\n"
                     "        conn.execute('UPDATE ie_stage SET is_approved=is_approved WHERE header_id=?', (header_id,))"),
})


def after(out_path, patch):
    d = json.load(io.open(out_path, encoding='utf-8'))
    sbx = d['sandbox']
    c = sqlite3.connect(sbx)
    c.row_factory = sqlite3.Row
    res = {}
    for k in ('M1', 'M2'):
        mid = d['m'][k]['model']
        hids = [r[0] for r in c.execute('SELECT DISTINCT header_id FROM ob_articles WHERE model_id=? AND header_id IS NOT NULL', (mid,))]
        res[k] = {'model': mid, 'headers': hids,
                  'ie_stage is_approved': {h: [r[0] for r in c.execute('SELECT COALESCE(is_approved,0) FROM ie_stage WHERE header_id=? ORDER BY id', (h,))] for h in hids},
                  'lock_history 列數': {h: c.execute('SELECT COUNT(*) FROM lock_history WHERE header_id=?', (h,)).fetchone()[0] for h in hids}}
    c.close()
    d['b16_after'] = res
    d['b16_patch'] = patch
    io.open(out_path, 'w', encoding='utf-8').write(json.dumps(d, ensure_ascii=False, indent=1, default=str))
    print('b16_after %s' % json.dumps(res, ensure_ascii=False))


if __name__ == '__main__':
    out = sys.argv[sys.argv.index('--out') + 1]
    pt = sys.argv[sys.argv.index('--patch') + 1] if '--patch' in sys.argv else None
    try:
        rc = H.main()
    except AssertionError as e:
        print('BAD(母體或前提不成立):%s' % e)
        sys.exit(3)
    after(out, pt)
    sys.exit(rc)
