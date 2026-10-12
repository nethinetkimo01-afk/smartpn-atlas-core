# -*- coding: utf-8 -*-
"""db_fingerprint.py —— 庫的「內容指標」(工單 20261012 清空重匯與129上線 第三項 5)。
只靠內容辨識庫的身分:不看檔名、不看檔案大小(同一個 atlas.db 檔名歷史上裝過四種不同內容,「78MB」判準也錯過、白跑三輪)。
只用標準庫 sqlite3、唯讀開啟;可在 129 上直接跑(不需要專案程式)。

  python db_fingerprint.py <庫路徑>                 印內容指標(JSON)
  python db_fingerprint.py <庫路徑> --expect <指標.json>   逐項與期望相同才 exit 0;任一項不同 → 列出並 exit 1(停手回滾)

指標六項(工單逐字):ie_process 列數 / header 數 / Model 數 / model_post_op 組數 / 長表格數 / MP 總和
  ie_process 列數      = 舊結構表 ie_process 列數
  header 數            = ob_header 列數
  Model 數             = model 列數
  model_post_op 組數   = model_post_op 列數(含停用)
  長表格數             = model_ie_post_value 列數(post 組長表值)
  MP 總和              = Σ 實際人數(model_ie_process.actual_operators + model_ie_row_actual.actual_operators;MP 定義,不頂替)
另附(輔助,不當唯一判準):model_ie_process 列數、sys_users 列數、schema_migrations 筆數。"""
import json
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def fp(path):
    c = sqlite3.connect('file:' + path.replace('\\', '/') + '?mode=ro', uri=True)
    n = lambda sql: c.execute(sql).fetchone()[0]
    out = {
        'ie_process': n('select count(*) from ie_process'),
        'ob_header': n('select count(*) from ob_header'),
        'model': n('select count(*) from model'),
        'model_post_op': n('select count(*) from model_post_op'),
        'model_ie_post_value': n('select count(*) from model_ie_post_value'),
        # MP 總和 = Σ 實際人數(MP 定義,中樞 1045 條 1:禁止頂替):本尊列實際人數 + 第二 EOLR 實際人數(model_ie_row_actual)
        'mp_total': round(n('select coalesce(sum(actual_operators),0) from model_ie_process') + n('select coalesce(sum(actual_operators),0) from model_ie_row_actual'), 6),
        'aux_model_ie_process': n('select count(*) from model_ie_process'),
        'aux_sys_users': n('select count(*) from sys_users'),
        'aux_schema_migrations': n('select count(*) from schema_migrations'),
    }
    c.close()
    return out


if __name__ == '__main__':
    p = sys.argv[1]
    cur = fp(p)
    if '--expect' in sys.argv:
        exp = json.load(open(sys.argv[sys.argv.index('--expect') + 1], encoding='utf-8'))
        exp = exp.get('fingerprint', exp)
        bad = {k: (exp[k], cur.get(k)) for k in ('ie_process', 'ob_header', 'model', 'model_post_op', 'model_ie_post_value', 'mp_total') if exp[k] != cur.get(k)}
        print(json.dumps(cur, ensure_ascii=False, indent=1))
        if bad:
            print('★內容指標不同(期望, 實得):', json.dumps(bad, ensure_ascii=False), '→ 停手回滾')
            sys.exit(1)
        print('內容指標六項與期望逐項相同 ✔')
    else:
        print(json.dumps(cur, ensure_ascii=False, indent=1))
