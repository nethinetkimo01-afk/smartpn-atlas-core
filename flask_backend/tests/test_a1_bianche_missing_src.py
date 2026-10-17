# -*- coding: utf-8 -*-
r"""順修的舉證：`generate_bianche` 來源 xlsx 缺席時，到底是安靜過去還是指名報錯。

背景：本批把 `generate_bianche._tmp` 從「import 期硬 `copy2`，檔案不在就整個模組載入失敗」
改成「來源不存在時原樣回傳」。稽核指出——把一個會炸的失敗換成安靜回傳，
正是協定最防的「安靜地」形狀，而當時只有一句「下游會自己 fail-loud」的**預測**，沒有實跑證據。

本測試就是那個證據，並補上紅向：
  ① import 期不再因為缺檔而死（取數函式才測得到）
  ② 但**真正要讀 xlsx 的入口 `run()` 一定擋下來，且訊息指名缺哪一份、哪個環境變數**
  ③ 不指名的舊行為（openpyxl 的「does not support  file format」）**不算 fail-loud**——
     實測記錄它原本會說什麼，證明改進不是空話
  ④ 缺檔時**不得產出檔案**（半成品比報錯更難發現）
  ⑤ 紅向：把守門拿掉，斷言就該紅（否則這條測試沒在守東西）

跑法：python flask_backend/tests/test_a1_bianche_missing_src.py
"""
import os, sys, tempfile
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, FB)

sys.path.insert(0, os.path.join(os.path.dirname(FB), 'tools'))
import redframe as RF  # noqa: E402  紅向框架(第十六項第 1 件)

PASS, FAIL = [], []
VERDICTS = []


def run_rows(exc_type, msg):
    """被測行為:run() 丟出的例外型別與訊息(這支測的就是「報錯的樣子」,例外本身即觀測值)。"""
    return [('2-2', exc_type == 'MissingSourceXlsx', exc_type),
            ('2-4', ('SMARTPN_SCHEDULE' in msg or 'SMARTPN_BIANCHE' in msg), msg[:120])]


def ck(name, cond, extra=''):
    (PASS if cond else FAIL).append(name)
    print('%s %s%s' % ('  [綠]' if cond else '  [紅]', name, ('  ← %s' % (extra,)) if extra else ''))
    return cond


def main():
    # 明確製造「來源缺席」的情境（兩個環境變數都不設）
    os.environ.pop('SMARTPN_SCHEDULE', None)
    os.environ.pop('SMARTPN_BIANCHE', None)
    os.environ.setdefault('ATLAS_DB', os.path.join(tempfile.gettempdir(), 'a1_missing_src.db'))

    print('【1】import 期：缺來源檔不該讓整個模組死掉（否則取數根本測不到）')
    try:
        import generate_bianche as gb
        import build_result_table as brt
        ok_import = True
        err = ''
    except Exception as e:
        ok_import = False
        err = '%s: %s' % (type(e).__name__, e)
    ck('1-1 缺來源 xlsx 時 import 成功', ok_import, err)
    if not ok_import:
        return _summary()
    ck('1-2 前提成立：兩個來源路徑確實是空的（沒被別處設走）',
       not brt.SCHEDULE and not brt.BIANCHE, (brt.SCHEDULE, brt.BIANCHE))

    print('\n【2】★真正要讀 xlsx 的入口必須擋下來，而且要指名')
    raised, msg, exc_type = False, '', ''
    try:
        gb.run()
    except gb.MissingSourceXlsx as e:
        raised, msg, exc_type = True, str(e), type(e).__name__
    except Exception as e:
        raised, msg, exc_type = False, str(e), type(e).__name__
    base_obs = RF.observations(run_rows(exc_type, msg))
    ck('2-1 run() 有擋下來（不是安靜跑完）', raised or exc_type,
       '%s: %s' % (exc_type, msg[:80]))
    ck('2-2 ★丟的是 MissingSourceXlsx（專用型別，可被上層辨識）',
       exc_type == 'MissingSourceXlsx', exc_type)
    ck('2-3 ★訊息指名「哪一份來源」', ('進度表' in msg) or ('編制表' in msg), msg[:100])
    ck('2-4 ★訊息指名「哪個環境變數要設」', 'SMARTPN_SCHEDULE' in msg or 'SMARTPN_BIANCHE' in msg,
       msg[:100])
    ck('2-5 訊息說得出「未設」還是「指到的檔案不存在」', ('未設' in msg) or ('不存在' in msg),
       msg[:100])

    print('\n【3】缺檔時不得產出檔案（半成品比報錯更難發現）')
    out = gb.OUT_PATH
    ck('3-1 沒有生出 auto_bianche.xlsx', not os.path.exists(out), out)

    print('\n【4】對照：不指名的舊行為長什麼樣（證明「有炸」≠「fail-loud」）')
    old_msg, old_type = '', ''
    try:
        brt.load_schedule()
    except Exception as e:
        old_type, old_msg = type(e).__name__, str(e)
    ck('4-1 直接呼叫 brt.load_schedule 確實會炸（技術上有炸）', bool(old_type), old_type)
    ck('4-2 ★但它既沒說缺哪一份、也沒說要設哪個變數 → 不算 fail-loud',
       'SMARTPN' not in old_msg and '進度表' not in old_msg,
       '%s: %s' % (old_type, old_msg[:90]))

    print('\n【5】紅向：把守門拿掉，上面的斷言就該紅（否則它沒在守東西）')
    orig = gb._require_xlsx
    gb._require_xlsx = lambda path, envname, what: path      # 突變：守門失效
    mech = None if gb._require_xlsx is not orig else '_require_xlsx 沒被換掉'
    try:
        gb.run()
        mut_type, mut_msg = '', ''
    except Exception as e:
        mut_type, mut_msg = type(e).__name__, str(e)
    finally:
        gb._require_xlsx = orig
    for nm, t in (('5 守門拿掉 → 例外型別', '2-2'), ('5 守門拿掉 → 訊息指名環境變數', '2-4')):
        v = RF.judge(nm, t, base_obs, run_rows(mut_type, mut_msg), mech)
        VERDICTS.append(v)
        print('  ' + v.line())
        ck('紅向框架判有效:' + nm, v.counted, v.why)
    ck('5-1 ★守門拿掉後就不再是 MissingSourceXlsx（斷言 2-2 會紅）',
       mut_type != 'MissingSourceXlsx', '%s: %s' % (mut_type, mut_msg[:70]))
    ck('5-2 ★守門拿掉後訊息也不再指名（斷言 2-3／2-4 會紅）',
       'SMARTPN_SCHEDULE' not in mut_msg and '進度表' not in mut_msg, mut_msg[:80])
    restored = _probe_type(gb)
    ck('5-3 還原守門後，指名的行為回來（證明紅是突變造成的，不是測試壞了）',
       restored == 'MissingSourceXlsx', restored)

    return _summary()


def _probe_type(gb):
    try:
        gb.run()
        return ''
    except Exception as e:
        return type(e).__name__


def _summary():
    print('\n' + '=' * 66)
    print('綠 %d／紅 %d' % (len(PASS), len(FAIL)))
    print('紅向框架:' + RF.summary(VERDICTS))
    for f in FAIL:
        print('  紅 -', f)
    print('=' * 66)
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
