# -*- coding: utf-8 -*-
r"""★S14 · ★裁定 6「電腦針車 IF ★照規格書作業」的 ★★D1 真畫面(C-660 第二段 / 任務清單 N1)。

★★為什麼還要這一支(★C-660 第一段已經 RC=0 了):
   ★第一段拿到的是【純函式層 + 規格書逐格】的證據 —— ★那證明「函式會算」。
   ★SKILL 八節 D1 逐字:「API 回 200 只證明【端點會動】;使用者要的是【他點得到、看得到、
     改得動】—— 那是三件不同的事」⇒ ★★本支要證的是【★編輯頁上那一格★真的顯示那個數】。

★★規格書那條 IF(`DC\M1_IE\IE規格書_Jim版.xlsx` 分頁「針車」G32,★儲存格原字串):
      =IF((C32+E32+F32)>D32,(C32+E32+F32)-D32,★(C33+D33+E33)-F33)
      C=換線芯時間 D=手工时间 E=换夹板 F=机器时间
   ⇒ ★FALSE 分支 = 【★下一列】的(換線芯+手工+換夾板) −【★下一列】的機器時間。

★★本支的判準(★每一條都要能被推翻)
   ★D4 基準  ① 一開始 電腦針車 ★0 列(★不先量就是恆綠)
             ② ★只填【第一列】存檔後,★那一格 = **0**(★沒有下一列 ⇒ 規格書指到空白的
                「分區合計」列 ⇒ 0+0+0−0)—— ★這是【基準】,★不是 0→0 的恆綠
   ★D1 主判準 ③ ★再填【第二列】之後,★★第一列那一格 ★由 **0** 變成 **−4**
                ⇒ ★★這一步本身就是最強的證據:★一列的值因為【★下一列被建出來】而改變,
                  ★那正是規格書那條 IF 的形狀;★一支【取不到下一列】的實作在這裡★必紅。
             ④ ★第二列走 TRUE 分支 = 88−60 = **28**(★對照組 —— ★不能「全部都 0」也算過)
             ⑤ ★連帶欄:標準時間 = 正常時間 ×(1+寬放/100);理論人數 = 標時 ÷(3600÷EOLR)
   ★D3 紅向  ⑥ ★★全部走真畫面,★不改任何檔:★把【第二列】的「手工时间」由 60 ★真打成 160
                ⇒ ★第一列那一格 ★−4 → **96**(★翻紅:原判準 −4 不再成立)
             ⑦ ★還原:★打回 60 ⇒ ★第一列回到 **−4**(★還原後逐格相同)
   ★D5 截圖  ★每一步拍一張,★同輪 sha256 相同必須 = 0(★等【值真的變了】的訊號,★不用固定 sleep)

★★不做的:★不碰 129 / main / release / port 5000;★不種資料(種子只准建帳號,
   ★鞋型/Model/ART/工序全部走真畫面);★不補 Jim 沒說的防呆。
"""
import sim7_env as E
import sim7_act2 as A2
from s14_roles import _shot_el

# ★★截圖檔名一律【只寫狀態,不寫結論】(C-658 記過的坑:★檔名是【拍之前就先寫好的結論】,
#   ★而實得正好相反)—— ★結論寫在 rec/SESSION,★不寫在檔名上。

ZONE = '電腦針車'
EOLR = 120                      # ★除數 = 3600/120 = 30

# ★★畫面上的 class ★不是欄名(★第一趟就是栽在這裡:六個欄全部「打不進去」、
#   存檔訊息「沒有要存的列」)—— ★D6:★先印 `cols_on_screen()` 拿【畫面真的有的 class】,
#   ★再照那個字打。★實得 class:
#   ['pn','s-bobbin_change_time','s-manual_time','s-clamp_change_time','s-machine_time',
#    'nt','ap','st-out','th-out','ac','s-machine_type','mq']
C_PN, C_BOB = 'pn', 's-bobbin_change_time'
C_MAN, C_CLAMP, C_MACH = 's-manual_time', 's-clamp_change_time', 's-machine_time'
# ★★D6 第二次工具先驗(★量測工具自己又錯一次,★據實記):★我原本讀 `:is(input,select).nt` ⇒ 讀到 None,
#   ★而【直接呼叫 `get_model_ie_sheet()`】拿到的是 `normal_time_calc = -4.0` ——
#   ★★∴ 錯的是【量法】不是【被測物】。★根因逐字在 `ie_model_edit.html` L996~997:
#   ★常駐空白新增列(isNew)沒有 `normal_time_calc` ⇒ 正常時間被畫成【手填源頭欄 `nt`】;
#   ★而【存過的列】有 calc ⇒ 畫成【衍生欄 `nt-out`】(★與 `st-out`/`th-out` 同族)。
#   ⇒ ★候選 class 依序試:先 `nt-out`(衍生)、再 `nt`(源頭)。
# ★★D6 第三次工具先驗（C-662，★據實記）：★候選 class 少列了【真正那一個】。
#   ★實查 `ie_model_edit.html` L790 `DER_CLASS = {standard_time:'st-out',
#     production_target:'tg-out', theory_operators:'th-out'}` —— ★裡面 **沒有** `normal_time`；
#   ★L1017 逐字 `derInput(DER_CLASS[c]||('d-'+c), ...)` ⇒ ★衜生的正常時間那一格
#   ★class 是 **`d-normal_time`**，★不是 `nt-out`（`nt-out` 根本不存在）。
#   ⇒ ★舊候選 `('nt-out','nt')` 對【存過的列】★一定讀不到 ⇒ ★錯的是量法。
C_NT = ('d-normal_time', 'nt-out', 'nt')
C_AP, C_ST, C_TH = 'ap', ('st-out', 'st'), ('th-out', 'th')

# ★第一列:機器側 4+8+76 = 88 ≤ 手工 200 ⇒ ★走 FALSE 分支
R1 = {C_PN: 'S4a', C_BOB: 4, C_MAN: 200, C_CLAMP: 8, C_MACH: 76, C_AP: 10}
# ★第二列:機器側 88 > 手工 60 ⇒ ★走 TRUE 分支(★對照組)
R2 = {C_PN: 'S4b', C_BOB: 4, C_MAN: 60, C_CLAMP: 8, C_MACH: 76, C_AP: 10}
V_BOB, V_MAN, V_CLAMP, V_MACH, V_AP = 4, 60, 8, 76, 10

READ = r"""(a) => {
  const t = document.querySelector('table.zt[data-zone="' + CSS.escape(a.z) + '"]');
  if (!t) return null;
  const out = [];
  t.querySelectorAll('tbody tr[data-seq]').forEach(tr => {
    if (tr.getAttribute('data-newrow') === '1') return;
    const o = {seq: tr.getAttribute('data-seq')};
    // ★★不是只收 <input> —— ★衍生欄有可能是【純文字的格】(★第二次栽在這裡)。
    //   ★一律收【任何帶 class 的元素】,值取 `value`(表單)或 `innerText`(文字)。
    tr.querySelectorAll('[class]').forEach(el => {
      const v = (el.value !== undefined && el.value !== null)
                ? el.value : (el.innerText || '');
      o['_' + el.className] = String(v).trim();
    });
    out.push(o);
  });
  return out;
}"""


def _cell(rows, seq, cls):
    """讀某一道的某一欄。★`cls` 可以是一組候選 class(★依序試)——
    ★同一個欄在【新增列】與【存過的列】用的是★不同的 class(見檔頭 D6 那一段)。"""
    cands = (cls,) if isinstance(cls, str) else tuple(cls)
    for r in rows or []:
        if str(r.get('seq')) != str(seq):
            continue
        for c in cands:
            for k, v in r.items():
                if not k.startswith('_'):
                    continue
                if c in k[1:].split():
                    n = A2.num(v)
                    if n is not None:
                        return n
    return None


def _read(pg):
    return pg.evaluate(READ, {'z': ZONE})


def _fill(pg, vals):
    """在常駐空白新增列真點真打一整列;★回【打不進去的欄】清單(★不吞)。"""
    row = A2.new_row(pg, ZONE)
    bad = []
    for k, v in vals.items():
        if not A2.type_into(pg, row, k, v):
            bad.append(k)
    return bad


def act33(br, rec):
    r"""★裁定 6 · D1 真畫面。"""
    import sim7_act1 as A1
    A1.REC = rec
    mid, _m2, _m3 = A1.run_act1(br)        # ★真畫面:manager 建 GD-M1 並分派給 editor

    ce = br.new_context(viewport={'width': 1900, 'height': 1000})
    pg = ce.new_page()
    E.login(pg, 'editor')
    A2.open_seg(pg, mid, 'stitching', eolr=EOLR)

    notes = []

    # ── ★D4 基準①:一開始 0 列 ────────────────────────────────────────────
    base0 = _read(pg)
    n0 = len(base0 or [])
    cols = A2.cols_on_screen(pg, ZONE)
    _shot_el(pg, 'table.zt[data-zone="%s"]' % ZONE, 'S14_C660_0_基準_電腦針車0列')
    notes.append('★D4 基準① 開頁時 %s ★%d 列;畫面上可填欄 %s' % (ZONE, n0, cols))

    # ── ★D4 基準②:只填第一列 ⇒ 沒有下一列 ⇒ 規格書算出 0 ────────────────
    bad1 = _fill(pg, R1)
    msg1 = A2.save(pg)
    pg.reload(wait_until='networkidle')
    pg.wait_for_timeout(900)
    r_one = _read(pg)
    nt_only = _cell(r_one, 1, C_NT)
    _shot_el(pg, 'table.zt[data-zone="%s"]' % ZONE,
             'S14_C660_1_只有第一列_存檔後')
    notes.append('★D4 基準② ★只有第一列(沒有下一列)⇒ 正常時間 = **%s**'
                 '(★規格書指到空白的「分區合計」列 ⇒ 0+0+0−0);打不進去的欄 %s;存檔訊息「%s」'
                 % (nt_only, bad1 or '無', msg1))

    # ── ★D1 主判準③④:再填第二列 ⇒ 第一列那一格【改變】 ──────────────────
    bad2 = _fill(pg, R2)
    msg2 = A2.save(pg)
    pg.reload(wait_until='networkidle')
    pg.wait_for_timeout(900)
    r_two = _read(pg)
    nt1 = _cell(r_two, 1, C_NT)
    nt2 = _cell(r_two, 2, C_NT)
    st1 = _cell(r_two, 1, C_ST)
    st2 = _cell(r_two, 2, C_ST)
    th1 = _cell(r_two, 1, C_TH)
    th2 = _cell(r_two, 2, C_TH)
    _shot_el(pg, 'table.zt[data-zone="%s"]' % ZONE,
             'S14_C660_2_兩列_存檔後')
    print('★DOM 逐格(第一列)= %s' % (r_two[0] if r_two else None))
    print('★DOM 逐格(第二列)= %s' % (r_two[1] if r_two and len(r_two) > 1 else None))
    # ★★C-662 ②：★先確認【頁面拿到的 payload】是不是同一支
    #   `get_model_ie_sheet` 的輸出（★這一條沒查完★不要假設）。
    probe = pg.evaluate("""() => {
      const S = (typeof SHEET === 'undefined') ? null : SHEET;   // ★let 不挂 window
      const zs = (S && S.zones) || [];
      const z = zs.find(x => x.zone === '電腦針車');
      if (!z) return {found:false, zones: zs.map(x=>x.zone)};
      return {found:true, std_source: z.std_source,
              model_id: (typeof MODEL_ID==='undefined')?null:MODEL_ID,
              seg: (typeof SEG==='undefined')?null:SEG,
              eolr: (typeof EOLR==='undefined')?null:EOLR,
              url_stage: (typeof STAGE_ID==='undefined')?null:STAGE_ID,
              sheet_stage: S.stage_id,
              rows: (z.rows||[]).map(r => ({seq:r.seq, ntc:r.normal_time_calc,
                                            bob:r.bobbin_change_time, man:r.manual_time,
                                            clp:r.clamp_change_time, mch:r.machine_time}))};
    }""")
    print('★★C-662 payload probe = %s' % (probe,))
    import sqlite3 as _sq
    _c = _sq.connect(E.DB); _c.row_factory = _sq.Row
    print('★★C-662 DB probe = %s' % ([dict(x) for x in _c.execute(
        'SELECT id,model_id,stage_id,eolr,segment,zone,seq,bobbin_change_time,manual_time,'
        'clamp_change_time,machine_time,normal_time FROM model_ie_process '
        "WHERE segment='stitching' ORDER BY model_id,zone,seq").fetchall()],))
    _c.close()

    # ★期望值:★照規格書算,★不是照系統回什麼
    want_nt1 = V_BOB + V_MAN + V_CLAMP - V_MACH                          # −4
    want_nt2 = (V_BOB + V_CLAMP + V_MACH) - V_MAN                        # 28
    want_st1 = want_nt1 * (1 + V_AP / 100.0)                             # −4.4
    want_st2 = want_nt2 * (1 + V_AP / 100.0)                             # 30.8
    div = 3600.0 / EOLR
    want_th1, want_th2 = want_st1 / div, want_st2 / div

    ok3 = A2.close(nt1, want_nt1) and (nt_only is not None) and not A2.close(nt_only, want_nt1)
    ok4 = A2.close(nt2, want_nt2)
    ok5 = (A2.close(st1, want_st1) and A2.close(st2, want_st2)
           and A2.close(th1, want_th1) and A2.close(th2, want_th2))
    notes.append('★D1 主判準③ 第二列建出來之後,★第一列正常時間 **%s → %s**'
                 '(★規格書 = %s)⇒ ★★一列的值因為【下一列被建出來】而改變 = %s'
                 % (nt_only, nt1, want_nt1, ok3))
    notes.append('★④ 對照組:第二列走 TRUE 分支 = %s(規格書 %s)= %s'
                 % (nt2, want_nt2, ok4))
    notes.append('★⑤ 連帶欄:標時 %s/%s(規格書 %s/%s)、理論人數 %s/%s(規格書 %s/%s)= %s'
                 % (st1, st2, round(want_st1, 4), round(want_st2, 4),
                    th1, th2, round(want_th1, 4), round(want_th2, 4), ok5))

    # ── ★D3 紅向⑥:★真畫面改【下一列】的手工时间 ⇒ 第一列必須跟著變 ───────
    row2 = pg.locator('table.zt[data-zone="%s"] tbody tr[data-seq="2"]' % ZONE).first
    hit_red = A2.type_into(pg, row2, C_MAN, 160)
    A2.save(pg)
    pg.reload(wait_until='networkidle')
    pg.wait_for_timeout(900)
    r_red = _read(pg)
    nt1_red = _cell(r_red, 1, C_NT)
    want_red = V_BOB + 160 + V_CLAMP - V_MACH                            # 96
    _shot_el(pg, 'table.zt[data-zone="%s"]' % ZONE,
             'S14_C660_3_紅向_下一列手工打成160後')
    ok6 = (hit_red and A2.close(nt1_red, want_red) and not A2.close(nt1_red, want_nt1))
    notes.append('★★D3 紅向⑥ ★真打【第二列】手工时间 60 → 160 ⇒ ★第一列 **%s → %s**'
                 '(規格書 %s)⇒ ★原判準 −4 ★不再成立 = 翻紅 %s'
                 % (nt1, nt1_red, want_red, ok6))

    # ── ★D3 還原⑦ ────────────────────────────────────────────────────────
    row2b = pg.locator('table.zt[data-zone="%s"] tbody tr[data-seq="2"]' % ZONE).first
    A2.type_into(pg, row2b, C_MAN, V_MAN)
    A2.save(pg)
    pg.reload(wait_until='networkidle')
    pg.wait_for_timeout(900)
    r_back = _read(pg)
    nt1_back = _cell(r_back, 1, C_NT)
    nt2_back = _cell(r_back, 2, C_NT)
    # ★★D5 逐字:「一張截圖要能證明【別的截圖證不了的事】,★否則不要拍」——
    #   ★還原之後的畫面與【第 2 張】是★同一個狀態(那正是「還原」的定義)
    #   ⇒ ★★這一步★不拍(★拍了就是同輪 sha256 相同,★而且它證明不了別的事);
    #   ★還原的證據 = ★下面 DOM 逐格讀回來的值(nt1_back / nt2_back)。
    ok7 = A2.close(nt1_back, want_nt1) and A2.close(nt2_back, want_nt2)
    notes.append('★D3 還原⑦ ★打回 60 ⇒ 第一列 **%s → %s**、第二列 **%s** ⇒ 逐格相同 %s'
                 % (nt1_red, nt1_back, nt2_back, ok7))

    ok = bool(n0 == 0 and not bad1 and not bad2
              and nt_only is not None and abs(nt_only) < 1e-9
              and ok3 and ok4 and ok5 and ok6 and ok7)

    rec.add('裁定6', 'C660-D1 電腦針車 IF 照規格書作業 · 真畫面',
            '過' if ok else '不過',
            '★★D1 真畫面(headed、真點真打、★禁種資料:鞋型/Model/ART/工序全走真畫面);'
            '★規格書 `IE規格書_Jim版.xlsx` 分頁「針車」G32 儲存格原字串 = '
            '`=IF((C32+E32+F32)>D32,(C32+E32+F32)-D32,(C33+D33+E33)-F33)` ⇒ '
            '★FALSE = 【下一列】的(換線芯+手工+換夾板) −【下一列】的機器時間。'
            + ';'.join(notes) +
            ';★★據實記:★第一列走 FALSE 算出【負數】−4 與【0】(只有一列時)——'
            '★★那是規格書算出來的,★不是缺陷;★裁定 6 說照規格書作業 ⇒ ★不夾 max(0,…)、★不補防呆。',
            '' if ok else '系統錯',
            'S14_C660_*.png')

    for n in notes:
        print(n)
    print('★★RC = %d' % (0 if ok else 1))
    ce.close()
    return 0 if ok else 1
