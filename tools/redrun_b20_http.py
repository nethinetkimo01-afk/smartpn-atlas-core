# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 20 批:HTTP 那一層的破壞趟(借 acc_032_recheck_b07_http.py 一字不改,只往它的 PATCH 表加本批的破壞)。

每一案 = HEAD 樹複本另拷一份、只改一處(red_tree 斷言原句恰好 1 處、改後 sha256 不同)⇒ 整趟 b07 HTTP 量表重跑一次 ⇒ 落 b07_http_<案>.json。
  UNGROUP     196 ④ / 197 ④:解除合併時先把該群組那一區最小 id 那一道的 actual_operators +1 並先 commit(列數不變)
  SEQHOLE     196 ①:插道時下面的道下移 2 而不是 1 ⇒ 新道 seq 對、列數 +1,而 seq 留一個洞
  SAVEAS_HALF 197 ②:另存新檔寫完前兩張表(工序 / 群組)先 commit,第三張(人數)才寫 ⇒ 第三張失敗時前兩張留下
  SAVEAS_DEAD 197 ③:另存新檔最後一步改成丟例外(恆回滾)⇒ 正常路走不通
  MGR_WRITE   200 ④:Model 路 PUT ie_row 在閘之前先寫進一格(normal_time +0.5)⇒ manager 回 403 而 DB 已被寫
  GHOST       196 ①:刪道那一句 DELETE 的 WHERE 加 0 AND(刪不掉)⇒ 刀後留殘影
  ORPHAN      196 ①:刪道不清掛在那幾列上的 model_ie_row_actual / model_ie_post_actual ⇒ 留孤兒列而工序列數照樣 −1
用法:python tools\\redrun_b20_http.py <案>
"""
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import acc_032_recheck_b07_http as H        # noqa: E402

DBP = 'flask_backend/database.py'
APP = 'flask_backend/app.py'
CASES = {
    'UNGROUP': (DBP, "        n_hc = _dissolve_group(conn, group_id)      # 與「刪合併群內的道」共用同一條路",
                "        _g = conn.execute('SELECT stage_id, segment, zone, eolr FROM model_ie_process_group WHERE id=?', (group_id,)).fetchone(); "
                "conn.execute('UPDATE model_ie_process SET actual_operators=COALESCE(actual_operators,0)+1 WHERE id=(SELECT MIN(id) FROM model_ie_process "
                "WHERE stage_id=? AND segment=? AND zone=? AND eolr IN (0, ?))', (_g['stage_id'], _g['segment'], _g['zone'], _g['eolr'])); conn.commit()\n"
                "        n_hc = _dissolve_group(conn, group_id)      # 與「刪合併群內的道」共用同一條路"),
    'SEQHOLE': (DBP, "moved = _shift_model_ie_seq(conn, model_id, eolrs, seg, zone, after, +1,",
                "moved = _shift_model_ie_seq(conn, model_id, eolrs, seg, zone, after, +2,"),
    'SAVEAS_HALF': (DBP, "                qm = ','.join('?' * len(gid_map))\n                for h in conn.execute(\n"
                         "                        'SELECT group_id, eolr, headcount, updated_by, updated_at '",
                    "                qm = ','.join('?' * len(gid_map))\n                conn.commit()\n                for h in conn.execute(\n"
                    "                        'SELECT group_id, eolr, headcount, updated_by, updated_at '"),
    'SAVEAS_DEAD': (DBP, "        conn.commit()\n        return {'ok': True, 'stage_id': new_stage, 'stage_name': name,",
                    "        raise RuntimeError('B20 破壞:另存新檔恆回滾')\n        return {'ok': True, 'stage_id': new_stage, 'stage_name': name,"),
    'MGR_WRITE': (APP, "    err = _require_ie_editor()\n    if err: return err\n"
                       "    # ★F-032：角色對了還不夠，還要**這個 Model 有派給你**（見 `_require_model_assigned`）。\n"
                       "    err = _require_model_assigned(model_id)\n    if err: return err\n"
                       "    d = request.get_json(force=True) or {}\n    u = _auth_user() or {}\n"
                       "    return _ie_write_result(db.upsert_model_ie_row(",
                  "    _c = db.get_conn(); _c.execute('UPDATE model_ie_process SET normal_time=COALESCE(normal_time,0)+0.5 WHERE id=(SELECT MIN(id) FROM model_ie_process WHERE model_id=?)', (model_id,)); _c.commit(); _c.close()\n"
                  "    err = _require_ie_editor()\n    if err: return err\n"
                  "    # ★F-032：角色對了還不夠，還要**這個 Model 有派給你**（見 `_require_model_assigned`）。\n"
                  "    err = _require_model_assigned(model_id)\n    if err: return err\n"
                  "    d = request.get_json(force=True) or {}\n    u = _auth_user() or {}\n"
                  "    return _ie_write_result(db.upsert_model_ie_row("),
    'GHOST': (DBP, "        cur = conn.execute(\n            'DELETE FROM model_ie_process '\n            ' WHERE model_id=? AND segment=? AND zone=? AND seq=? AND stage_id=? '",
              "        cur = conn.execute(\n            'DELETE FROM model_ie_process '\n            ' WHERE 0 AND model_id=? AND segment=? AND zone=? AND seq=? AND stage_id=? '"),
    'ORPHAN': (DBP, "            conn.execute('DELETE FROM model_ie_row_actual WHERE row_id=?', (_rid,))\n"
                    "            conn.execute('DELETE FROM model_ie_post_actual WHERE row_id=?', (_rid,))\n"
                    "        cur = conn.execute(\n            'DELETE FROM model_ie_process '",
               "            pass\n"
               "        cur = conn.execute(\n            'DELETE FROM model_ie_process '"),
}


def main(case):
    rel, a, b = CASES[case]
    src = io.open(os.path.join(H.tree(), rel), encoding='utf-8', newline='').read()
    if '\r\n' in src:                       # git archive 出來的樹複本行尾是 CRLF ⇒ 原句 / 改句照樹的行尾
        a, b = a.replace('\n', '\r\n'), b.replace('\n', '\r\n')
    H.PATCH[case] = (rel, a, b)
    out = os.path.join(H.BOX, 'b07_http_%s.json' % case)
    if os.path.exists(out):
        os.remove(out)
    sys.argv = [sys.argv[0], '--out', out, '--patch', case]
    return H.main()


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1]))
    except Exception:                      # 同 b07_http 自己的收尾:沒跑完就落半份(.crash.json),照實記
        import json
        import traceback
        if H._OUT.get('out') is not None:
            H._OUT['out']['程式錯(這一趟沒跑完)'] = traceback.format_exc()[-1500:]
            io.open(H._OUT['path'] + '.crash.json', 'w', encoding='utf-8').write(json.dumps(H._OUT['out'], ensure_ascii=False, indent=1, default=str))
            print('沒跑完,已落半份 %s.crash.json' % H._OUT['path'])
        raise
