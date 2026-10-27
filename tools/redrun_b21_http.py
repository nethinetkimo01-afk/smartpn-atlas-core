# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 21 批:HTTP 那一層的破壞趟(借 acc_032_recheck_b07_http.py 一字不改,只往它的 PATCH 表加本批的破壞)。

每一案 = HEAD 樹複本另拷一份、只改一處(red_tree 斷言原句恰好 1 處、改後 sha256 不同)⇒ 整趟 b07 HTTP 量表重跑一次 ⇒ 落 b07_http_<案>.json。
  NOLOCK          201 ①:_ie_row_write 的樂觀鎖比對拿掉(if cur != base_row_version ⇒ if False and …)⇒ A 用舊 version 存得進去
  ALWAYSLOCK      201 ① 對照:樂觀鎖恆擋(if True)⇒ A 改用新 version 也存不進去
  NOTXN           201 ②:fault_at 那一道炸之前先 commit ⇒ 前面幾道留下
  ALWAYSROLL      201 ② 對照:save_model_ie_rows 最後一步改成丟例外(恆回滾)⇒ 不帶 fault_at 也不是 +5
  EVER200         202 ②:刪版本拿掉【曾經鎖定過】那一層 ⇒ 曾鎖過的版刪得掉(200)
  NOEXIST200      202 ②:刪版本【不存在】那一層改回 ok:True ⇒ 不存在的版回 200
  OKFALSE200      202 ③:header 路刪版本回應碼一律 200(業務擋下也是 200 + ok:false)
  REJ_BLANK       202 ④:駁回原因只擋空字串、不 strip ⇒ 只有空白的原因回 200
  REJ_STORE_EMPTY 202 ④ 對照:填了原因回 200,但 reject_reason 落庫為空字串
  NOTE400         202 ⑤:header 路鎖定不帶 note ⇒ 400
  ROLE200         202 ②:header 路刪版本拿掉角色閘與分派閘 ⇒ 非 data_entry 不再是 403
  EDCALL          202 ⑥:駁回端點裡多一個 _require_editor() 呼叫點(活碼)
  DL_NOGATE       206 ①:/download/<path:filename> 拿掉 _require_manager
用法:python tools\\redrun_b21_http.py <案>
"""
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import acc_032_recheck_b07_http as H        # noqa: E402

DBP = 'flask_backend/database.py'
APP = 'flask_backend/app.py'
REJ_HEAD = ("    if err: return err\n    u = _auth_user()\n    d = request.get_json(force=True) or {}\n"
            "    # ★★C-681:★改走 `_ie_write_result`")
CASES = {
    'NOLOCK': (DBP, "        if cur != base_row_version:\n", "        if False and cur != base_row_version:\n"),
    'ALWAYSLOCK': (DBP, "        if cur != base_row_version:\n", "        if True:\n"),
    'NOTXN': (DBP, "                raise RuntimeError('模擬存檔中途斷線（第 %d 道）' % (i + 1))",
              "                conn.commit(); raise RuntimeError('模擬存檔中途斷線（第 %d 道）' % (i + 1))"),
    'ALWAYSROLL': (DBP, "        conn.commit()\n        return {'ok': True, 'model_id': model_id, 'saved': len(prepared), 'stage_id': sid}",
                   "        raise RuntimeError('B21 破壞:整批存檔恆回滾')\n        return {'ok': True, 'model_id': model_id, 'saved': len(prepared), 'stage_id': sid}"),
    'EVER200': (DBP, "        if ie_stage_ever_approved(stage_id, header_id, conn=conn):\n            return {'ok': False, 'code': 409, 'ever_approved': True,",
                "        if False and ie_stage_ever_approved(stage_id, header_id, conn=conn):\n            return {'ok': False, 'code': 409, 'ever_approved': True,"),
    'NOEXIST200': (DBP, "            return {'ok': False, 'code': 404, 'error': '版本不存在'}",
                   "            return {'ok': True, 'deleted_stage': stage_id}"),
    'OKFALSE200': (APP, "    res = db.delete_ie_stage(stage_id, header_id, u.get('username') if u else '')\n    return jsonify(res), (200 if res.get('ok') else int(res.get('code', 400)))",
                   "    res = db.delete_ie_stage(stage_id, header_id, u.get('username') if u else '')\n    return jsonify(res), 200"),
    'REJ_BLANK': (DBP, "    if not str(reason or '').strip():\n        return {'ok': False, 'error': '駁回原因必填'}",
                  "    if not str(reason or ''):\n        return {'ok': False, 'error': '駁回原因必填'}"),
    'REJ_STORE_EMPTY': (DBP, "reviewed_at=datetime('now'), reject_reason=? WHERE id=?\",\n            (reviewer, reason, review_id))",
                        "reviewed_at=datetime('now'), reject_reason=? WHERE id=?\",\n            (reviewer, '', review_id))"),
    'NOTE400': (APP, "    return jsonify(db.set_stage_approved(stage_id, header_id, set_by, d.get('note', '')))",
                "    if not d.get('note'): return jsonify({'ok': False, 'error': 'B21 破壞:鎖定備註必填'}), 400\n"
                "    return jsonify(db.set_stage_approved(stage_id, header_id, set_by, d.get('note', '')))"),
    'EDCALL': (APP, REJ_HEAD, REJ_HEAD.replace("    u = _auth_user()\n", "    _require_editor()\n    u = _auth_user()\n", 1)),
    'ROLE200': (APP, "    err = _require_stage_deleter()\n    if err: return err\n    err = _require_header_assigned(header_id, '刪版')",
                "    err = None      # B21 破壞:角色閘拿掉\n    if err: return err\n    err = None      # B21 破壞:分派閘拿掉"),
    'DL_NOGATE': (APP, "    err = _require_manager()          # GATE-C902：下載端點一律 manager+（10_SPEC 15-6a-1）",
                  "    err = None          # B21 破壞:GATE-C902 那一道拿掉"),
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
    if sys.argv[1] == '--check':            # 只驗每一案原句在 HEAD 樹恰好 1 處,不跑
        for k, (rel, a, b) in CASES.items():
            s = io.open(os.path.join(H.tree(), rel), encoding='utf-8', newline='').read().replace('\r\n', '\n')
            print(k, rel, s.count(a))
        sys.exit(0)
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
