# -*- coding: utf-8 -*-
r"""GOLDEN 唯一模擬數據集的種資料器（產生式；規格＝00_HANDOFF/GOLDEN_DATASET.md）。

★唯一規則：往後所有驗收一律用這一套，不准再各測各種、不准再另建測試資料。
★源頭欄的值只在這裡定義一次；期望值寫在 GOLDEN_DATASET.md，**兩邊都不從系統反推**。

跑法：
    python flask_backend/tests/seed_golden.py                 # 種到 ATLAS_DB
    python flask_backend/tests/seed_golden.py <db 路徑>        # 種到指定 db（會先砍掉重建）
"""
import os
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PW = 'sandbox2026'

# ── 源頭欄定義（唯一一份；GOLDEN_DATASET.md §2）──────────────────────────
CUT = [
    #  分區,       seq, 源頭欄
    ('裁斷機',   1, dict(part_name='部件-面皮', mat_cat='皮',
                        cut_per_hour=600, layers_per_cut=10, qty_per_pair=4,
                        interlock_cut=1, actual_operators=3,
                        post_marking_std=1.8, post_heat_std=2.4)),   # post 有值
    ('裁斷機',   2, dict(part_name='部件-裡布', mat_cat='布',
                        cut_per_hour=450, layers_per_cut=8, qty_per_pair=6,
                        interlock_cut=2, actual_operators=2)),        # post 全空
    ('裁斷手工', 1, dict(process_name='手工修邊', standard_time=6.0, actual_operators=1)),
    ('ATOM',    1, dict(part_name='ATOM件-A', mat_cat='皮', standard_time=30.0,
                        actual_operators=4)),
    ('ATOM',    2, dict(part_name='ATOM件-B', mat_cat='皮', standard_time=30.0,
                        actual_operators=3)),
    ('ATOM',    3, dict(part_name='ATOM件-C', mat_cat='皮', standard_time=30.0,
                        actual_operators=3)),
    ('EMMA',    1, dict(part_name='EMMA件', mat_cat='布', standard_time=4.8,
                        actual_operators=1)),
    ('Laser',   1, dict(part_name='Laser件', standard_time=3.6, actual_operators=1)),
    ('YINGHUI', 1, dict(part_name='鞋墊件', standard_time=2.4, actual_operators=1)),
    ('移印',    1, dict(part_name='移印件', standard_time=1.2, actual_operators=1)),
    ('轉印',    1, dict(part_name='轉印件', standard_time=0.6, actual_operators=1)),
]
SEW = [
    ('針車A', 1, dict(process_name='車縫-前幫', normal_time=24, allowance_pct=25,
                     actual_operators=4)),
    ('針車A', 2, dict(process_name='車縫-後幫', normal_time=40, allowance_pct=20,
                     actual_operators=3)),
]
ASM = [
    ('成型A', 1, dict(process_name='成型-壓底', normal_time=50, allowance_pct=20,
                     actual_operators=5)),
]
# GM-B1：驗滿載率跨 Model 加總（GOLDEN_DATASET.md §5）
CUT_B1 = [
    ('裁斷機', 1, dict(part_name='部件-B面皮', mat_cat='皮',
                      cut_per_hour=900, layers_per_cut=5, qty_per_pair=3,
                      interlock_cut=1, actual_operators=2)),
]
EOLRS = (60, 120)          # ★同一份工序、兩種產線配置（F-009）

STRUCTURE = [
    # 鞋名,          model_key, art,          建資料?, 派給 editor?
    ('SHOE-GOLD-A', 'GM-A1', 'ART-GA-01', 'full', True),
    ('SHOE-GOLD-A', 'GM-A2', 'ART-GA-02', None,   True),
    ('SHOE-GOLD-B', 'GM-B1', 'ART-GB-01', 'b1',   False),
    ('SHOE-GOLD-B', 'GM-B2', 'ART-GB-02', None,   False),
]


def put(db, mid, eolr, seg, zone, seq, kw):
    kw = dict(kw)
    return db.upsert_model_ie_row(
        mid, eolr, seg, zone, seq,
        part_name=kw.pop('part_name', None),
        mat_cat=kw.pop('mat_cat', None),
        standard_time=kw.pop('standard_time', None),
        normal_time=kw.pop('normal_time', None),
        allowance_pct=kw.pop('allowance_pct', None),
        actual_operators=kw.pop('actual_operators', None),
        extra=kw, user='manager')


def main():
    dbpath = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('ATLAS_DB')
    if not dbpath:
        print('[X] 沒指定 db：給參數或設 ATLAS_DB'); return 2
    os.makedirs(os.path.dirname(os.path.abspath(dbpath)), exist_ok=True)
    for s in ('', '-shm', '-wal'):
        try:
            os.remove(dbpath + s)
        except OSError:
            pass
    os.environ['ATLAS_DB'] = dbpath
    sys.path.insert(0, FB)
    import database as db
    import migrate
    db.init_db()
    c = sqlite3.connect(dbpath)
    migrate.apply_all(c, verbose=False)
    c.commit()
    c.close()

    uid = {}
    for un, dn, role in (('editor', '陳編輯（編輯者）', 'data_entry'),
                         ('manager', '王經理（manager）', 'manager'),
                         ('readonly', '林唯讀（唯讀）', 'read_only')):
        db.create_user(un, dn, role, PW)
        cc = sqlite3.connect(dbpath)
        uid[un] = cc.execute('SELECT id FROM sys_users WHERE username=?', (un,)).fetchone()[0]
        cc.close()

    made = []
    for i, (shoe, mkey, art, kind, assign) in enumerate(STRUCTURE):
        mid = db.create_model(mkey, shoe, 'manager')['model_id']
        cc = sqlite3.connect(dbpath)
        cur = cc.execute(
            "INSERT INTO ob_header (model_name, eolr, run, created_at, updated_at)"
            " VALUES (?,?,?,datetime('now'),datetime('now'))", (shoe, 60, 6100 + i))
        hid = cur.lastrowid
        cc.execute("INSERT INTO ob_articles (header_id, art, model_id) VALUES (?,?,?)",
                   (hid, art, mid))
        cc.commit()
        cc.close()
        if kind == 'full':
            for eolr in EOLRS:
                for zone, seq, kw in CUT:
                    put(db, mid, eolr, 'cutting', zone, seq, kw)
                for zone, seq, kw in SEW:
                    put(db, mid, eolr, 'stitching', zone, seq, kw)
                for zone, seq, kw in ASM:
                    put(db, mid, eolr, 'assembly', zone, seq, kw)
        elif kind == 'b1':
            for eolr in EOLRS:
                for zone, seq, kw in CUT_B1:
                    put(db, mid, eolr, 'cutting', zone, seq, kw)
        if assign:
            db.set_ie_assignment(hid, uid['editor'])
        made.append((shoe, mkey, art, mid, hid, kind, assign))

    print('=' * 78)
    print('GOLDEN 數據集已種入：%s' % dbpath)
    print('=' * 78)
    print('帳號（三角色，密碼皆 %s）：editor／manager／readonly' % PW)
    print('結構：')
    for shoe, mkey, art, mid, hid, kind, assign in made:
        print('  %-13s %-6s %-11s model_id=%-2s header_id=%-2s %-6s %s'
              % (shoe, mkey, art, mid, hid,
                 {'full': '全建', 'b1': '裁斷1道', None: '空'}[kind],
                 '★派給 editor' if assign else '（不派）'))
    print('EOLR：%s 各一組（同一份工序、不同產線配置）' % '／'.join(map(str, EOLRS)))
    print('期望值一律查 00_HANDOFF/GOLDEN_DATASET.md，不從系統反推。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
