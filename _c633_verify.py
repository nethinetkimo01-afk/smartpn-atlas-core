# -*- coding: utf-8 -*-
r"""★C-633 後端層機械驗證(★不是畫面證據 —— ★畫面那一半在 s14_run.py act8)。

★量什麼(逐條對 S8 出口):
  ① before=2 / 來源 8 → after=10
  ② ★前 2 筆★逐格 bit 相同(★全欄 + 實際人數 + post 值,★不是只比幾個欄)
  ③ 新 8 筆 seq = 3..10(★接在後面)
  ④ ★公式欄 standard_time ★沒有被複製(★來源有值,★目標 NULL)
  ⑤ ★合併群不帶過來(★來源有一群,★目標 0 群)
  ⑥ ★鎖定版 → `locked`(★端點層會轉 409)+ ★回頭查 DB 沒改
  ⑦ ★來源該分區 0 筆 → 明白提示(★不是靜默)
  ⑧ ★三種找法各找得到(鞋名/ART/Model)
"""
import io
import os
import shutil
import sqlite3
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

SRC_DB = os.path.join(tempfile.gettempdir(), 'sim7_5140.db')
DB = os.path.join(tempfile.gettempdir(), 'c633_verify.db')
shutil.copyfile(SRC_DB, DB)
os.environ['ATLAS_DB'] = DB
sys.path.insert(0, r'D:\smartpn-mp-model-wt\flask_backend')
import database as d                                        # noqa: E402

SEG, ZONE = 'cutting', '裁斷手工'
EOLR = 120
RC = 0


def say(tag, ok, msg):
    global RC
    if not ok:
        RC = 1
    print('%s %s  %s' % ('★過' if ok else '★不過', tag, msg))


c = sqlite3.connect(DB)
c.row_factory = sqlite3.Row
c.execute('DELETE FROM model_ie_process')
c.execute('DELETE FROM model_ie_stage')
c.execute("INSERT INTO model_ie_stage(id,model_id,stage_name,is_approved) "
          "VALUES(11,1,'來源版',0),(22,2,'目標版',0)")
COLS = [r[1] for r in c.execute('PRAGMA table_info(model_ie_process)')]


def mk(mid, sid, seq, name, extra=None):
    v = {'model_id': mid, 'eolr': d.CANON_EOLR, 'segment': SEG, 'zone': ZONE,
         'seq': seq, 'stage_id': sid, 'process_name': name,
         'normal_time': 10.0 + seq, 'allowance_pct': 10, 'standard_time': 99.0 + seq,
         'part_name': 'P%d' % seq, 'mat_cat': 'M%d' % seq, 'machine': 'MC%d' % seq}
    v.update(extra or {})
    c.execute('INSERT INTO model_ie_process(%s) VALUES(%s)'
              % (','.join(v), ','.join('?' * len(v))), list(v.values()))
    return c.execute('SELECT last_insert_rowid()').fetchone()[0]


# 來源(model 1)8 筆;目標(model 2)2 筆
src_ids = [mk(1, 11, i, '來源第%d道' % i) for i in range(1, 9)]
tgt_ids = [mk(2, 22, i, '目標第%d道' % i) for i in range(1, 3)]
for rid, v in zip(src_ids, range(1, 9)):
    c.execute('INSERT INTO model_ie_row_actual(row_id,eolr,actual_operators)'
              ' VALUES(?,?,?)', (rid, EOLR, 1.5 + v))
for rid in tgt_ids:
    c.execute('INSERT INTO model_ie_row_actual(row_id,eolr,actual_operators)'
              ' VALUES(?,?,?)', (rid, EOLR, 7.25))
# 來源有一個合併群(★不該被帶過來)
try:
    c.execute("INSERT INTO model_ie_process_group(model_id,stage_id,segment,zone,seqs)"
              " VALUES(1,11,?,?,'[1, 2]')", (SEG, ZONE))
except sqlite3.OperationalError as e:
    print('（合併群表:%s）' % e)
c.commit()


def snap(mid, sid):
    """一個分區的完整快照:全欄 + 該版實際人數(★逐格 bit 比對用)。"""
    out = []
    for r in c.execute('SELECT * FROM model_ie_process WHERE model_id=? AND stage_id=?'
                       ' AND segment=? AND zone=? ORDER BY seq', (mid, sid, SEG, ZONE)):
        row = {k: r[k] for k in COLS if k not in ('id', 'updated_at')}
        a = c.execute('SELECT actual_operators FROM model_ie_row_actual WHERE row_id=?'
                      ' AND eolr=?', (r['id'], EOLR)).fetchone()
        row['_actual@%d' % EOLR] = a[0] if a else None
        out.append(row)
    return out


before = snap(2, 22)
say('基準值 D4', len(before) == 2 and len(snap(1, 11)) == 8,
    '目標 %d 筆 / 來源 %d 筆(★X=2、Y=8 都不是 0)' % (len(before), len(snap(1, 11))))

r = d.import_model_ie_zone(2, EOLR, SEG, ZONE, 1, user='s7ed', stage_id=22)
print('  回傳:%s' % r)
after = snap(2, 22)
say('① X+Y', r.get('ok') and r.get('before') == 2 and r.get('after') == 10
    and len(after) == 10, '匯入前 2 + 來源 8 → 實得 %d 筆' % len(after))
diff = [i for i in range(min(2, len(after))) if after[i] != before[i]]
say('② 前 2 筆逐格 bit 相同', len(before) == 2 and diff == [],
    '逐格差異 %d 格;比了 %d 欄(含實際人數)' % (len(diff), len(before[0]) if before else 0))
seqs = [x['seq'] for x in after]
say('③ 接在後面', seqs == list(range(1, 11)) and
    [x['process_name'] for x in after[2:]] == ['來源第%d道' % i for i in range(1, 9)],
    # E2(2026-10-17):實得要印出依 seq 排的名稱 —— 只印 seq 時「插在前面」與「接在後面」seq 都是 1..10,
    #   判準會翻紅、印出來的實得卻一模一樣(紅向框架判觀測值不變)。判準本身一個字未改。
    'seq=%s;依 seq 的名稱=%s;後 8 筆的名稱 = 來源那 8 筆' % (seqs, [x['process_name'] for x in after]))
srcstd = [x['standard_time'] for x in snap(1, 11)]
newstd = [x['standard_time'] for x in after[2:]]
say('④ 公式欄不複製', all(v is not None for v in srcstd) and all(v is None for v in newstd),
    '來源 standard_time %s → 目標新列 %s' % (srcstd[:3], newstd[:3]))
try:
    ng = c.execute('SELECT COUNT(*) FROM model_ie_process_group WHERE model_id=2').fetchone()[0]
    nsrc = c.execute('SELECT COUNT(*) FROM model_ie_process_group WHERE model_id=1').fetchone()[0]
except sqlite3.OperationalError:
    ng, nsrc = 0, 0
say('⑤ 合併群不帶過來', ng == 0 and nsrc >= 1, '來源 %d 群 → 目標 %d 群' % (nsrc, ng))
act = [x['_actual@%d' % EOLR] for x in after[2:]]
say('★實際人數有帶(S8-4)', act == [1.5 + i for i in range(1, 9)], '新 8 筆實際人數 %s' % act[:3])

# ⑥ 鎖定版
#   ★★鎖定的定義走【系統既有那一把】(`model_lock_state`:該 Model 底下任一 header 的
#     `ie_stage.is_approved=1`)—— ★不是我另外挑一個欄來設。
#     ★第一版這支驗證改的是 `model_ie_stage.is_approved`,★它★不是系統的鎖 ⇒
#     ★量到「沒擋住」是【量測工具設錯了門】,★不是被測物沒鎖(D6 鐵則第 7)。
_hids = d._model_header_ids(c, 2)
assert _hids, '★model 2 沒有 header ⇒ 這條驗不了(不假造)'
c.execute("INSERT INTO ie_stage(header_id,stage_name,is_approved) VALUES(?,'鎖定版',1)",
          (_hids[0],))
c.commit()
say('⑥ 工具先驗(D6)', d.model_lock_state(2)['locked'] is True,
    '★先確認這個庫在此刻【真的是鎖定狀態】:%s' % d.model_lock_state(2))
snap_before_lock = snap(2, 22)
r2 = d.import_model_ie_zone(2, EOLR, SEG, ZONE, 1, user='s7ed', stage_id=22)
say('⑥ 鎖定版擋(API 層)', r2.get('ok') is False and r2.get('locked') is True,
    '實得 %s' % {k: r2.get(k) for k in ('ok', 'locked')})
_af = snap(2, 22)
say('⑥ 鎖定版擋(★回頭查 DB)', _af == snap_before_lock,
    '★匯入被擋之後:列數 %d → %d;逐格不同的列 %d'
    % (len(snap_before_lock), len(_af),
       sum(1 for a, b in zip(_af, snap_before_lock) if a != b)
       + abs(len(_af) - len(snap_before_lock))))
c.execute('DELETE FROM ie_stage WHERE header_id=? AND stage_name=?', (_hids[0], '鎖定版'))
c.commit()

# ⑦ 來源 0 筆
r3 = d.import_model_ie_zone(2, EOLR, SEG, 'ATOM', 1, user='s7ed', stage_id=22)
say('⑦ 來源 0 筆明白提示', r3.get('ok') is False and '0 筆' in (r3.get('error') or ''),
    '實得 %r' % (r3.get('error'),))

# ⑧ 三種找法
for q, want, tag in (('GD-SHOE-1', '鞋名', '鞋名找'), ('GD-M1', 'Model', 'Model 找'),):
    rows = d.search_ie_model_sources(q, SEG, ZONE, exclude_model_id=2)
    hit = [x for x in rows if want in x['match']]
    say('⑧ %s' % tag, len(hit) >= 1,
        'q=%r → %d 筆,命中 %s 的 %d 筆;n_rows=%s'
        % (q, len(rows), want, len(hit), [x['n_rows'] for x in rows]))
art = c.execute('SELECT art FROM ob_articles WHERE model_id=1 LIMIT 1').fetchone()
if art:
    rows = d.search_ie_model_sources(art[0], SEG, ZONE, exclude_model_id=2)
    say('⑧ ART 找', any('ART' in x['match'] for x in rows),
        'q=%r → %d 筆' % (art[0], len(rows)))
else:
    say('⑧ ART 找', False, '★這個庫的 model 1 沒有 ob_articles 列 ⇒ ★量不到(不假造)')
say('⑧ 空字串不回整庫', d.search_ie_model_sources('') == [], '實得 []')

print('\n★RC=%d' % RC)
sys.exit(RC)
