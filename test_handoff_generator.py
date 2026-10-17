# -*- coding: utf-8 -*-
"""
test_handoff_generator.py — R-00 換場器自測（R6：真跑真斷言 + 紅向實證 + 前提斷言）

★方法學（R6，逐條照做，不是口號）：
  - **真跑**：真的造臨時 git repo、真的 fetch、真的刪環境變數、真的餵壞的 STATUS。**不搜字串**。
  - **前提斷言**：測「X 情況下 Y」之前，**先斷言 X 真的發生了**（例：測「抓得到落後」之前，
    先斷言 origin 真的多了 3 顆而本地真的還沒有）。
  - **紅向實證**：抽掉修復必須變紅。本檔的核心紅向 ＝ **拿掉 `git fetch` → 換場器就瞎了**
    （behind 讀成 0）——**斷言若從未紅過，它可能根本沒在測東西**。

測試環境（R21，必須標明，否則「已測試」視同未測）：
  機器 A（`user` 機，`whoami` ＝ user）／本機 `sys.executable`／**零真庫零真資料**
  （全部用臨時 git repo 與合成文字）／**未碰 port 5000 的 serve.py、未碰 129、未碰正式庫**。

跑法：python test_handoff_generator.py
"""
import io
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

import handoff as H
sys.path.insert(0, os.path.join(os.path.abspath(os.path.dirname(__file__)), 'tools'))
import redframe as RF  # noqa: E402

PASS = []
FAIL = []
VERDICTS = []   # 紅向框架(工單 20261017 第十六項第 1 件)


def vd(name, target, base_row, red_row):
    """壞輸入式紅向:base_row = 被測函式對好輸入的 (id, 過, 實際回傳);red_row = 對壞輸入的。base_row 為 None = 正向取不到。"""
    v = RF.judge(name, target, RF.observations([base_row]) if base_row else {}, [red_row])
    VERDICTS.append(v)
    print('  ' + v.line())


def vinv(name, target, why):
    """恆等式紅向:被測程式根本沒跑 → 照實判無效。"""
    v = RF.Verdict(name, target, RF.INVALID, why)
    VERDICTS.append(v)
    print('  ' + v.line())


def check(name, cond, got):
    (PASS if cond else FAIL).append(name)
    print('%s %s ｜ 實得：%s' % ('🟢 PASS' if cond else '🔴 FAIL', name, got))


def sh(repo, *args):
    rc, out, err = H.run(['git', '-C', repo] + list(args))
    assert rc == 0, '%s → rc=%d %s' % (args, rc, err)
    return out


def make_repo(tmp):
    """真造一個 bare origin + 兩份 clone（不碰真 remote、不碰本工作區歷史）。"""
    origin = os.path.join(tmp, 'origin.git')
    H.run(['git', 'init', '--bare', '-b', 'main', origin])
    seed = os.path.join(tmp, 'seed')
    H.run(['git', 'clone', origin, seed])
    for k, v in (('user.name', 'T'), ('user.email', 't@t')):
        sh(seed, 'config', k, v)
    os.makedirs(os.path.join(seed, '00_HANDOFF'))
    with open(os.path.join(seed, 'f.txt'), 'w') as f:
        f.write('0')
    sh(seed, 'add', '-A')
    sh(seed, 'commit', '-m', 'c0')
    sh(seed, 'push', 'origin', 'main')
    sh(seed, 'branch', 'release')
    sh(seed, 'push', 'origin', 'release')
    work = os.path.join(tmp, 'work')
    H.run(['git', 'clone', origin, work])
    sh(work, 'config', 'user.name', 'T')
    sh(work, 'config', 'user.email', 't@t')
    sh(work, 'branch', 'release', 'origin/release')
    return origin, seed, work


def write_gate(repo, approved_commit):
    d = os.path.join(repo, '00_HANDOFF')
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, 'RELEASE_GATE.json'), 'w', encoding='utf-8') as f:
        f.write('{"approved_branch":"release","approved_commit":"%s","last_good_commit":"x"}'
                % approved_commit)


# ══════════════════ 1. 辨機（D-38／R21 第零步）══════════════════

_SYN_LEDGER = ('## 機器 X：`zzalpha` 機\n| `whoami` | `hostx\\zzalpha` |\n| 帳號名 | `zzalpha` |\n| `%USERPROFILE%` | `C:\\Users\\zzalpha` |\n\n'
               '## 機器 Y：`zzbeta` 機\n| `whoami` | `hosty\\zzbeta` |\n| 帳號名 | `zzbeta` |\n| `%USERPROFILE%` | `C:\\Users\\zzbeta` |\n')


def t_machine():
    with open(H.MACHINES_PATH, encoding='utf-8') as f:
        mm = f.read()

    # 前提斷言：台帳裡真的有可辨的機器段，否則下面兩測都在測空氣。
    secs = H.split_machines(mm)
    check('1a 前提：MACHINES.md 真的切得出機器段', len(secs) >= 2, '%d 段：%s'
          % (len(secs), [s[0][:12] for s in secs]))

    # 正向：本機（機器 A）真的辨得出來。
    ident = H.probe_identity()
    m = H.detect_machine(mm, ident['whoami'], ident['userprofile'])
    check('1b 本機辨得出（真跑 whoami + %USERPROFILE%）', m is not None and '機器 A' in m[0],
          '%s ← whoami=%s / %s' % (m[0][:20] if m else None, ident['whoami'], ident['userprofile']))

    # 🔴 紅向：不在台帳上的機器 → **必須辨不出來**，不准猜成 A 或 B。
    ghost = H.detect_machine(mm, r'GHOSTBOX\ghost', r'C:\Users\ghost')
    check('1c 🔴紅向：未入台帳的機器 → 辨機失敗（不猜）', ghost is None, repr(ghost))

    # 🔴 紅向：帳號對、家目錄卻是別台的 → 半吻合**不算辨出**（辨錯機＝同名路徑錯套）。
    #    (紅向修理隊 D:改用合成台帳——真台帳機器 B 段 MACHINES.md:116 也提到 `user`,舊輸入
    #     X\user + C:\Users\jim 在機器 B 上照 handoff.py:145-146 的判準恰好命中 B 段 → 本條在 B 機正向就紅。)
    half = H.detect_machine(_SYN_LEDGER, r'hostq\zzalpha', r'C:\Users\zzbeta')
    check('1d 🔴紅向：帳號對但 %USERPROFILE% 是別台 → 不算辨出', half is None, repr(half))

    # 前提斷言 + 紅向：台帳被抽掉（空檔）→ 一定辨不出。
    empty = H.detect_machine('', ident['whoami'], ident['userprofile'])
    check('1e 🔴紅向：台帳空 → 辨機失敗', empty is None,
          'None')
    # ── 紅向(紅向修理隊 D 重做):破壞下在【產品的 detect_machine】上,輸入不變 ──
    #   舊版只換輸入(ghost/空台帳),主控判:那只證明「不同輸入回不同答案」,沒證明是判定邏輯在擋。
    #   新版:同一份輸入,正向跑真 handoff.detect_machine,紅向跑「拿掉那道保護」的 detect_machine
    #   (handoff.py 原始碼 RF.replace_once 後在行程內載成獨立模組,不寫檔),被測 = 1c/1d/1e 各自那條。
    #   台帳用合成的兩段(明顯假的機器名),不依賴本機是哪台(舊 1d 的壞輸入在機器 B 上不成立:
    #   真台帳機器 B 段 MACHINES.md:116 提到「機器 A（`user`）」→ X\user + C:\Users\jim 照規則恰好命中 B 段,
    #   這是 handoff.py:145-146 寫明的判準本身的結果,不是產品回歸;見 _fix_report)。
    syn = _SYN_LEDGER
    src_h = open(H.__file__, encoding='utf-8').read()
    pos_x = H.detect_machine(syn, r'hostx\zzalpha', r'C:\Users\zzalpha')
    check('1f 前提:合成台帳兩段都切得出、且真 detect_machine 對機器 X 的真身分辨得出 X(證明合成台帳可辨,下面的 None 不是台帳壞)',
          len(H.split_machines(syn)) == 2 and pos_x is not None and pos_x[0].startswith('機器 X'),
          pos_x[0] if pos_x else None)
    cases = (
        # (名稱, 被測 id, 輸入, 破壞錨點, 破壞後, 拿掉的保護)
        ('1c 紅向:未入台帳的機器', '1c', (syn, r'GHOSTBOX\ghost', r'C:\Users\ghost'),
         "    return matched[0] if len(matched) == 1 else None",
         "    return matched[0] if len(matched) == 1 else (split_machines(machines_md) + [('猜的', '')])[0]",
         '0 段 / 多段 → None(不猜)'),
        ('1d 紅向:帳號對但家目錄是別台', '1d', (syn, r'hostq\zzalpha', r'C:\Users\zzbeta'),
         "if up in body.lower() and ('`%s`' % acct) in body.lower()]",
         "if ('`%s`' % acct) in body.lower()]",
         '家目錄也必須命中(AND)'),
        ('1e 紅向:台帳空', '1e', ('', r'hostx\zzalpha', r'C:\Users\zzalpha'),
         "    return matched[0] if len(matched) == 1 else None",
         "    return matched[0] if len(matched) == 1 else (split_machines(machines_md) + [('猜的', '')])[0]",
         '0 段 / 多段 → None(不猜)'),
    )
    import types as _types
    for nm_, fid_, args_, old_, new_, guard_ in cases:
        got0 = H.detect_machine(*args_)
        base_row = (fid_, got0 is None, got0[0] if got0 else None)
        try:
            bad_src = RF.replace_once(src_h, old_, new_)
        except RF.RedInvalid as ex:
            v = RF.judge(nm_, fid_, RF.observations([base_row]), [], str(ex))
            VERDICTS.append(v); print('  ' + v.line()); continue
        mod = _types.ModuleType('handoff_red_' + fid_)
        mod.__file__ = H.__file__
        exec(compile(bad_src, H.__file__, 'exec'), mod.__dict__)
        assert mod.detect_machine is not H.detect_machine
        got1 = mod.detect_machine(*args_)
        check('%s-red 🔴 拿掉「%s」後同一輸入 → 被猜出機器(證明 %s 擋的是這道保護)' % (fid_, guard_, fid_),
              got1 is not None, got1[0] if got1 else None)
        vd(nm_, fid_, base_row, (fid_, got1 is None, got1[0] if got1 else None))


# ══════════════════ 2. 本地落後 origin（★本批最貴的教訓）══════════════════

def t_behind():
    tmp = tempfile.mkdtemp(prefix='ho_behind_')
    try:
        origin, seed, work = make_repo(tmp)
        # 真的讓 origin 前進 3 顆（別人 push 了，我的 clone 還不知道）。
        for i in range(3):
            with open(os.path.join(seed, 'f.txt'), 'w') as f:
                f.write(str(i + 1))
            sh(seed, 'commit', '-am', 'c%d' % (i + 1))
        sh(seed, 'push', 'origin', 'main')

        # ★前提斷言：X 真的發生了 —— origin 真的有 4 顆，而本地 clone 真的還停在 1 顆。
        n_origin = int(sh(seed, 'rev-list', '--count', 'main'))
        n_local = int(sh(work, 'rev-list', '--count', 'main'))
        check('2a 前提：origin 真的前進了、本地真的還沒跟上',
              n_origin == 4 and n_local == 1, 'origin=%d 顆 / 本地 main=%d 顆' % (n_origin, n_local))

        # 🔴 紅向實證（**本檔的核心**）：抽掉 fetch → 換場器**瞎掉**，把 behind 讀成 0。
        blind = H.git_facts(work, fetch=False)
        check('2b 🔴紅向：抽掉 `git fetch` → 換場器讀到 0 behind（＝安靜地報「沒事」）',
              blind['main'] == (0, 0), 'main ahead/behind = %s' % (blind['main'],))

        # 正向：有 fetch → 真的抓得到落後 3 個 commit。
        seen = H.git_facts(work, fetch=True)
        check('2c fetch 之後真的抓到「本地落後 origin」', seen['main'] == (0, 3),
              'main ahead/behind = %s（期望 (0,3)）' % (seen['main'],))
        vd('2b 紅向:抽掉 git fetch', '2c', ('2c', seen['main'] == (0, 3), seen['main']),
           ('2c', blind['main'] == (0, 3), blind['main']))
        check('2d 渲染出來的字真的標紅了落後', '落後 3 個 commit' in H.render(
            ('m', ''), seen, {'env': None, 'exists': False, 'words': None, 'note': 'x'},
            {'db_exists': False, 'env': None, 'note': 'x', 'candidates': []},
            {}, {'whoami': 'u', 'userprofile': 'p', 'secrets_dir_listing': None}),
              '含「落後 3 個 commit」')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ══════════════════ 3. 三 sha 對帳 ══════════════════

def t_sha_reconcile():
    tmp = tempfile.mkdtemp(prefix='ho_sha_')
    try:
        origin, seed, work = make_repo(tmp)
        # 讓 origin/release 前進一顆（release 現在指向 r1，approved 卻停在 c0）。
        sh(seed, 'checkout', 'release')
        with open(os.path.join(seed, 'f.txt'), 'w') as f:
            f.write('r1')
        sh(seed, 'commit', '-am', 'r1')
        sh(seed, 'push', 'origin', 'release')
        sh(work, 'fetch', 'origin')
        tip = sh(work, 'rev-parse', '--short', 'origin/release')
        c0 = sh(work, 'rev-parse', '--short', 'origin/release~1')

        # ★前提斷言：兩顆 sha 真的不同，否則「不一致」測不出東西。
        check('3a 前提：origin/release 與舊 sha 真的不是同一顆', tip != c0, '%s vs %s' % (tip, c0))

        # 🔴 不一致：approved_commit 停在舊顆 → 必須明確標紅。
        write_gate(work, c0)
        bad = H.sha_reconcile(work, H.read_gate(os.path.join(work, '00_HANDOFF', 'RELEASE_GATE.json')))
        check('3b 🔴 三 sha 不一致 → 抓到並判紅', bad['ok'] is False, '%s ｜ %s' % (bad['ok'], bad['why']))

        # 正向（兩向驗證：只驗「會判紅」不夠，那可能是它永遠判紅）。
        write_gate(work, tip)
        good = H.sha_reconcile(work, H.read_gate(os.path.join(work, '00_HANDOFF', 'RELEASE_GATE.json')))
        check('3c 一致時判綠（證明不是永遠判紅）', good['ok'] is True, '%s ｜ %s' % (good['ok'], good['why']))

        # approved_commit 是垃圾 sha → 判紅，不當成「一致」。
        write_gate(work, 'deadbee')
        junk = H.sha_reconcile(work, H.read_gate(os.path.join(work, '00_HANDOFF', 'RELEASE_GATE.json')))
        check('3d 🔴 approved_commit 解析不到 → 判紅（不靜默放行）', junk['ok'] is False, junk['why'])
        sb = ('sha', good['ok'] is True, (good['ok'], good['why']))
        vd('3b 紅向:approved_commit 停在舊顆', 'sha', sb, ('sha', bad['ok'] is True, (bad['ok'], bad['why'])))
        vd('3d 紅向:approved_commit 是垃圾 sha', 'sha', sb, ('sha', junk['ok'] is True, (junk['ok'], junk['why'])))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ══════════════════ 4. 環境驗身：詞庫缺席 fail-closed ══════════════════

def t_vocab():
    old = os.environ.get('ATLAS_LEAK_VOCAB')
    vb = ib = None

    # 前提斷言：正常情況下它真的讀得到、且**詞數是實得的**（不寫死 279）。
    if old and os.path.isfile(old):
        v = H.vocab_facts()
        with open(old, encoding='utf-8') as f:
            manual = len({ln.strip().upper() for ln in f if len(ln.strip()) >= 2})
        check('4a 前提：詞庫在場，詞數＝實算（非寫死）', v['words'] == manual and v['words'] > 0,
              'vocab_facts=%s ｜ 獨立重算=%s' % (v['words'], manual))
        vb = ('vocab', v['words'] is not None, (v['exists'], v['words']))
        t0_, _ = H.leak_scan_worktree([H.STATUS_PATH])   # 4d 的正向基準:詞庫在場時 I2 的實際回傳
        ib = ('i2', t0_ is not None, t0_)
    else:
        check('4a 前提：詞庫在場', False, 'ATLAS_LEAK_VOCAB 未設 → 本機無法做正向前提')

    # 🔴 紅向：真的把環境變數拿掉 → 必須據實報缺席 + fail-closed，不准補一個假數字。
    try:
        os.environ.pop('ATLAS_LEAK_VOCAB', None)
        check('4b 前提：環境變數真的被拿掉了', 'ATLAS_LEAK_VOCAB' not in os.environ, '已 pop')
        v = H.vocab_facts()
        check('4c 🔴紅向：詞庫缺席 → 據實報缺席且 words=None（不編數字）',
              v['exists'] is False and v['words'] is None and 'fail-closed' in v['note'],
              '%s' % v)
        # 缺席時 I2 必須擋寫入（不能舉證乾淨 ≠ 乾淨）。
        vd('4c 紅向:拿掉 ATLAS_LEAK_VOCAB', 'vocab', vb, ('vocab', v['words'] is not None, (v['exists'], v['words'])))
        total, per = H.leak_scan_worktree([H.STATUS_PATH])
        check('4d 🔴紅向：詞庫缺席 → I2 回 None ＝ 擋下寫入（fail-closed）', total is None, repr(total))
        vd('4d 紅向:詞庫缺席時 I2', 'i2', ib, ('i2', total is not None, total))
    finally:
        if old is not None:
            os.environ['ATLAS_LEAK_VOCAB'] = old

    # 復原後要能再讀到（證明 4c/4d 的紅是「拿掉東西」造成的，不是壞掉了）。
    if old:
        check('4e 復原環境變數後又讀得到（證明紅是抽掉修復造成的）', H.vocab_facts()['words'] == manual,
              str(H.vocab_facts()['words']))


# ══════════════════ 5. 基準庫缺席 → 印候選探測 ══════════════════

def t_recon():
    old = os.environ.get('ATLAS_RECON_DIR')
    red5 = None
    try:
        os.environ['ATLAS_RECON_DIR'] = os.path.join(tempfile.gettempdir(), 'no_such_recon_dir_xyz')
        check('5a 前提：指到的目錄真的不存在', not os.path.isdir(os.environ['ATLAS_RECON_DIR']),
              os.environ['ATLAS_RECON_DIR'])
        r = H.recon_facts()
        check('5b 🔴紅向：基準庫缺席 → 據實報「fail-closed」且 A0 不謊報綠',
              r['db_exists'] is False and r['a0_rc'] is None and 'fail-closed' in r['note'],
              'db_exists=%s a0_rc=%s' % (r['db_exists'], r['a0_rc']))
        red5 = ('recon', bool(r['db_exists'] and r['a0_rc'] is not None), (r['db_exists'], r['a0_rc'] is None))
        # 「資產在別的位置」≠「資產不存在」→ 缺席時必須給候選探測結果。
        real_candidates = [c for c in H.CANDIDATE_RECON_DIRS if os.path.isdir(c)]
        check('5c 缺席時真的印出候選探測結果（＝本 repo 實得的那個形狀）',
              len(r['candidates']) == len(real_candidates),
              '候選命中 %d 個：%s' % (len(r['candidates']), [c for c, _ in r['candidates']]))
    finally:
        if old is not None:
            os.environ['ATLAS_RECON_DIR'] = old
        else:
            os.environ.pop('ATLAS_RECON_DIR', None)

    # 正向：復原後真的跑 A0 並取到 exit code（證明 5b 不是它永遠報缺席）。
    if old and os.path.isfile(os.path.join(old, 'atlas.db')):
        r = H.recon_facts()
        check('5d 基準庫在場 → 真跑 A0 並取得 exit code（證明不是永遠報缺席）',
              r['db_exists'] and r['a0_rc'] is not None, 'a0_rc=%s ｜ %s' % (r['a0_rc'], r['a0_tail'][:60]))
        b5 = ('recon', bool(r['db_exists'] and r['a0_rc'] is not None), (r['db_exists'], r['a0_rc'] is None))
    else:
        b5 = None   # 基準庫不在場 → 正向取不到 → 紅向判無效
    if red5 is not None:
        vd('5b 紅向:基準庫指到不存在的目錄', 'recon', b5, red5)


# ══════════════════ 6. STATUS 解析（未結事項）══════════════════

def t_parse():
    with open(H.STATUS_PATH, encoding='utf-8') as f:
        st = f.read()
    oi = H.open_items(st)
    p, j = oi['PENDING_RELEASE'], oi['JIM_QUESTIONS']
    check('6a 兩段都解析得出來（非歧義、非缺段）',
          isinstance(p, list) and isinstance(j, list),
          'P=%s J=%s' % (type(p).__name__, type(j).__name__))
    ids = [i['id'] for i in p] if isinstance(p, list) else []
    check('6b PENDING_RELEASE 解析到已知的真項目（P-05 阻斷級在列）', 'P-05🔥' in ids or 'P-05' in ids,
          str(ids))
    jids = [i['id'] for i in j] if isinstance(j, list) else []
    jopen = [i['id'] for i in j if not i['closed']] if isinstance(j, list) else []
    check('6c JIM_QUESTIONS：已結案的 J-04／J-05／J-06 真的被判為已結（不再列未結）',
          all(x not in jopen for x in ('J-04', 'J-05', 'J-06')) and 'J-04' in jids,
          '全部=%s ｜ 未結=%s' % (jids, jopen))
    check('6d JIM_QUESTIONS：未結的 J-07／J-08／J-09 真的還在未結清單',
          all(x in jopen for x in ('J-07', 'J-08', 'J-09')), str(jopen))

    def _sec(x):
        return ('sec', isinstance(x, list), ('list', len(x)) if isinstance(x, list) else x)
    sec_base = _sec(p)
    # 🔴 紅向：**同名兩段** → 必須判歧義，不准替讀者猜（D-42／R25）。
    dup = st + '\n\n# PENDING_RELEASE（假的第二份）\n\n| # | x |\n|---|---|\n| P-99 | 假 |\n'
    d = H.open_items(dup)['PENDING_RELEASE']
    check('6e 🔴紅向：STATUS 有兩份同名 PENDING_RELEASE → 判歧義（不猜是哪一份）',
          isinstance(d, dict) and d.get('_ambiguous') == 2, repr(d))

    # 🔴 紅向：段落整個不見 → 回 None，不靜默回空清單（空清單會被讀成「沒有未結事項」）。
    gone = H.open_items('# 什麼都沒有\n')
    check('6f 🔴紅向：段落不存在 → 回 None（不靜默回空＝「沒有待放行」）',
          gone['PENDING_RELEASE'] is None and gone['JIM_QUESTIONS'] is None, repr(gone))
    vd('6e 紅向:兩份同名 PENDING_RELEASE', 'sec', sec_base, _sec(d))
    vd('6f 紅向:段落不存在', 'sec', sec_base, _sec(gone['PENDING_RELEASE']))


# ══════════════════ 7. 整段重生（產生式，不是往上疊）══════════════════

def t_write_back():
    body = 'AAA\n%s\nOLD BLOCK\n%s\nBBB\n' % (H.BEGIN_MARK, H.END_MARK)
    new = H.write_back(body, H.BEGIN_MARK + '\nNEW\n' + H.END_MARK)
    check('7a 整段重生：舊內容被換掉（不是疊一段新的）',
          'OLD BLOCK' not in new and 'NEW' in new and new.startswith('AAA') and new.endswith('BBB\n'),
          repr(new))
    check('7b 冪等：重生兩次仍只有一對標記（不會愈疊愈多）',
          H.write_back(new, H.BEGIN_MARK + '\nNEW2\n' + H.END_MARK).count(H.BEGIN_MARK) == 1,
          '標記對數 = %d' % H.write_back(new, H.BEGIN_MARK + '\nNEW2\n' + H.END_MARK).count(H.BEGIN_MARK))
    nm = H.write_back('沒有標記的檔\n', 'X')
    check('7c 🔴紅向：STATUS 沒有標記 → 回 None（fail-closed，不猜位置亂插）',
          nm is None, 'None')
    vd('7c 紅向:STATUS 沒有標記', 'wb', ('wb', new is not None, new), ('wb', nm is not None, nm))


# ══════════════════ 8. R7 cp950：subprocess 真的擷取得到輸出 ══════════════════

def t_cp950():
    # ★真跑：叫一支 python 印中文，斷言我們**真的擷取到了**。
    # 這條在 129（繁中 Windows／cp950）是回滾錨點的生死線：text=True 的系統預設會讓
    # head_commit() 回**空字串**，而空字串會被當成「沒事」。
    rc, out, err = H.run([sys.executable, '-c',
                          'import sys;sys.stdout.reconfigure(encoding="utf-8");print("換場器中文測試")'])
    check('8a run() 真的擷取到 UTF-8 中文輸出（非空字串）',
          rc == 0 and '換場器中文測試' in out, 'rc=%d out=%r' % (rc, out))
    rc2, out2, _ = H.run(['definitely_no_such_exe_xyz'])
    check('8b 🔴紅向：指令不存在 → rc=127（不假裝成功）', rc2 == 127, 'rc=%d' % rc2)
    vd('8b 紅向:指令不存在', 'run', ('run', rc == 0, rc), ('run', rc2 == 0, rc2))
    # 8c ★按類別掃，不是按點名掃（R25）：全檔找**所有** subprocess 呼叫點，
    #    斷言沒有任何一個用 text=True 的系統預設。
    #    （文字敘述裡提到 `text=True` 是**規則原文**，不是呼叫點 → 掃呼叫點才是掃這個缺陷的形狀。）
    import re as _re
    src = open(H.__file__, encoding='utf-8').read()
    calls = _re.findall(r'subprocess\.(?:run|Popen)\((?:[^()]|\([^()]*\))*\)', src, _re.S)
    bad = [l for l in calls if 'text=True' in l]
    check('8c 全檔 subprocess 呼叫點零 `text=True`（類別掃，非點名掃）',
          len(calls) >= 1 and not bad, '呼叫點 %d 個，違規 %d 個' % (len(calls), len(bad)))
    check('8d 全檔 subprocess 呼叫點都帶 encoding=utf-8 + errors=replace',
          all("encoding='utf-8'" in l for l in calls), '%d/%d 帶 encoding' % (
              sum("encoding='utf-8'" in l for l in calls), len(calls)))

    # 8e ★真跑（**本檔自測當場逼出來的真 bug 的回歸測試**）：
    #    `data_leak_gate` 在 module level 換掉 sys.stdout → **import 它會丟掉還沒 flush 的輸出**。
    #    症狀是**印過的東西不見了，而程式一切「正常」** —— 換場器最不能有的就是這個
    #    （它整個價值就是「把事實印給下一棒看」）。
    #    做法：真的起一支 python，先 _emit 一行，再 import gate，斷言那一行**還在**。
    code = ('import sys;sys.path.insert(0,%r);import handoff as H;'
            'H._emit("BEFORE_GATE_IMPORT");H.import_gate();'
            'sys.stdout.write("AFTER\\n")' % H.ROOT)
    rc, out, err = H.run([sys.executable, '-c', code])
    check('8e 🔴回歸：import data_leak_gate 之前印的東西**不會被吞掉**（真跑子行程）',
          rc == 0 and 'BEFORE_GATE_IMPORT' in out and 'AFTER' in out,
          'rc=%d out=%r err=%r' % (rc, out[:80], err[:80]))

    # 8f 紅向實證：抽掉 flush（模擬修復前的寫法）→ 同一行**真的會消失**。
    #    ★沒有這一條，8e 可能只是在測「印得出來」而不是在測「不會被吞」。
    code_bad = ('import sys,io;sys.path.insert(0,%r);'
                'sys.stdout.write("BEFORE_GATE_IMPORT\\n");'          # 不 flush（＝修復前）
                'import data_leak_gate;'                              # 它在此換掉 sys.stdout
                'sys.stdout.write("AFTER\\n")' % H.ROOT)
    rc2, out2, _ = H.run([sys.executable, '-c', code_bad])
    check('8f 🔴紅向：不 flush 就 import gate → 那一行真的被吞掉（證明 8e 有在測東西）',
          rc2 == 0 and 'BEFORE_GATE_IMPORT' not in out2 and 'AFTER' in out2,
          'out=%r' % out2[:80])
    # 8f-框架(紅向修理隊 D 重做):破壞下在【真 handoff.py】上 —— 原始碼 RF.replace_once 拿掉 _emit 與
    #   import_gate 的兩處 flush,寫到暫存目錄的 handoff.py,子行程跑和 8e【同一段】呼叫碼(只差 import 的是哪份)。
    #   對照組:同暫存目錄放【未破壞】的原樣複本,8e 必須照綠(證明差異來自拿掉 flush,不是來自複本/路徑)。
    src8 = open(H.__file__, encoding='utf-8').read()
    obs8 = lambda rc_, out_: ('8e', rc_ == 0 and 'BEFORE_GATE_IMPORT' in out_ and 'AFTER' in out_,
                              (rc_, 'BEFORE_GATE_IMPORT' in out_, 'AFTER' in out_))
    base8 = obs8(rc, out)
    mech8 = None
    try:
        bad8 = RF.replace_once(src8, "decode('utf-8', 'replace') + '\\n')\n    try:\n        sys.stdout.flush()\n",
                               "decode('utf-8', 'replace') + '\\n')\n    try:\n        pass  # 紅向:拿掉 flush\n")
        bad8 = RF.replace_once(bad8, "見 _emit）。\"\"\"\n    try:\n        sys.stdout.flush()\n",
                               "見 _emit）。\"\"\"\n    try:\n        pass  # 紅向:拿掉 flush\n")
    except RF.RedInvalid as ex:
        mech8 = str(ex)
    if mech8:
        v = RF.judge('8f 紅向:真 handoff 拿掉 flush 再 import gate', '8e', RF.observations([base8]), [], mech8)
        VERDICTS.append(v); print('  ' + v.line())
    else:
        tmp8 = tempfile.mkdtemp(prefix='ho_flush_')
        try:
            rows = {}
            for tag, txt in (('ctl', src8), ('bad', bad8)):
                d = os.path.join(tmp8, tag)
                os.makedirs(d)
                with open(os.path.join(d, 'handoff.py'), 'w', encoding='utf-8') as f:
                    f.write(txt)
                code8 = ('import sys;sys.path.insert(0,%r);sys.path.append(%r);import handoff as H;'
                         'assert H.__file__.startswith(%r), H.__file__;'
                         'H._emit("BEFORE_GATE_IMPORT");H.import_gate();'
                         'sys.stdout.write("AFTER\\n")' % (d, H.ROOT, d))
                rows[tag] = H.run([sys.executable, '-c', code8])
            rc_c, out_c, err_c = rows['ctl']
            rc_b, out_b, err_b = rows['bad']
            check('8f-ctl 對照:未破壞的暫存複本跑 8e 同段呼叫 → 照綠(複本機制本身不吞輸出)',
                  obs8(rc_c, out_c)[1], 'rc=%d out=%r err=%r' % (rc_c, out_c[:80], err_c[-120:]))
            check('8f-red 🔴 真 handoff 拿掉兩處 flush → BEFORE 那一行真的被吞(8e 在擋這道保護)',
                  rc_b == 0 and 'BEFORE_GATE_IMPORT' not in out_b and 'AFTER' in out_b,
                  'rc=%d out=%r err=%r' % (rc_b, out_b[:80], err_b[-120:]))
            vd('8f 紅向:真 handoff 拿掉 flush 再 import gate', '8e', base8, obs8(rc_b, out_b))
        finally:
            shutil.rmtree(tmp8, ignore_errors=True)


# ══════════════════ 9. 端到端：真的產生一段、且零手寫 ══════════════════

def t_e2e():
    block, m = H.build(H.ROOT, fetch=False)
    check('9a 端到端真的產生出 HANDOFF 段（含頭尾標記）',
          block.startswith(H.BEGIN_MARK) and block.rstrip().endswith(H.END_MARK), '%d 字' % len(block))
    # 9b ★事實區（§2 git／§3 環境／§4 未結）**不得**出現任何手寫的舊 sha／舊路徑。
    #    口徑（R10）：抬頭的警語**刻意**引用「1a53e66」當**歷史教訓的舉例**（那是它的內容，不是宣稱現況），
    #    故只掃事實區，不掃警語 —— 但事實區出現任何一個就是本批徹底失敗。
    facts = block.split('## 2.')[1].split('## 5.')[0]
    rotten = [s for s in ('1a53e66', 'dd4ee0c', 'd80bfc3', r'C:\Users\jim\Desktop', 'fbc62ac')
              if s in facts]
    check('9b 事實區零手維快照（不含任何已腐爛的舊 sha／舊路徑）', not rotten, '殘留 = %s' % rotten)
    head = H.short(H.ROOT, 'HEAD')
    check('9c 產出的 sha ＝ 當場 `git rev-parse` 實得', head and ('`%s`' % head) in block,
          'HEAD=%s' % head)
    # 9d/9e ★真跑證明「詞數不是寫死的 279」：換一份**只有 3 個詞**的假詞庫（合成字串、零真資料、
    #    放 git 工作區外），換場器就必須報 3。**寫死的話它會固執地報 279。**
    old = os.environ.get('ATLAS_LEAK_VOCAB')
    tmp = tempfile.mkdtemp(prefix='ho_vocab_')
    try:
        fake = os.path.join(tmp, 'fake_vocab.txt')
        with open(fake, 'w', encoding='utf-8') as f:
            f.write('ZZTESTONE\nZZTESTTWO\nZZTESTTHREE\n')
        os.environ['ATLAS_LEAK_VOCAB'] = fake
        check('9d 前提：假詞庫真的只有 3 個詞、且不在 git 工作區內',
              len(open(fake, encoding='utf-8').read().split()) == 3 and '.git' not in fake, fake)
        v = H.vocab_facts()
        check('9e 換一份 3 詞的詞庫 → 換場器報 3（證明詞數當場讀，非寫死 279）',
              v['words'] == 3, 'words=%s' % v['words'])
    finally:
        if old is not None:
            os.environ['ATLAS_LEAK_VOCAB'] = old
        else:
            os.environ.pop('ATLAS_LEAK_VOCAB', None)
        shutil.rmtree(tmp, ignore_errors=True)


# ═════ 10. ★零損失：`--write` 之後，標記段**以外**的每一個 byte 必須與寫入前完全相同 ═════
#
# ★期望值來源（A4 明列，據實寫，不留白）：
#   本項的期望值 ＝ **STATUS.md 在動手之前的自身內容**（`_fingerprint_outside()` 在跑 `--write`
#   **之前**現場量，R14），**不是** repo 外基準庫。**理由（結構性，不是做不到）**：
#   本項的命題是「**這個檔案的非標記段沒有被這次寫入改動**」——它是一個**前後對照**命題，
#   其唯一正確的基準就是**同一個檔案寫入前的那一版**。
#   若改用 repo 外的 `baseline_expect.json` 之類外部基準，等於把「STATUS.md 該長什麼樣」
#   **抄第二份到 repo 外**：那份一旦與 STATUS.md 不同步就是 **D-42／R25 的第二份權威表述**
#   （而「重複即腐爛」），且它**根本測不到本項要測的東西**（外部快照過期時，兩邊不等會變成假紅；
#   兩邊都爛時會變成假綠）。
#   ★口徑對照：**R2 說的「期望值從 repo 外 `baseline_expect.json` 讀、不寫死在程式碼」，
#   其標的是資料遷移的三項基準**（`ie_process` 列數／actual-header 數／Σ`actual_operators`）——
#   那是**跨程序、跨時間的固定事實**，故必須外置。**本項不是那個形狀。**
#   R2 真正管到本項的是另兩條，且**本節逐條照做**：
#     「**逐格對舊欄，不只比總和**」→ 本節逐行（byte 級、含行尾）比，**不用單一 sha／不用總長度**
#       （*理由*：**總和相等可能兩邊互相抵消**）；
#     「**期望值不寫死在程式碼**」→ 本節零寫死：3311、281918 等數字**一個都不寫進斷言**，
#       全部由 `_fingerprint_outside()` 當場量（見 10a 前提斷言）。
#
# 測試環境（R21）：機器 A（`user` 機，whoami ＝ user）／本機 `sys.executable`／
#   真工作區 `D:\smartpn-core-clean\.claude\worktrees\agent-ac6e3d22676445dc2` 的**真 STATUS.md**／
#   詞庫 ＝ `ATLAS_LEAK_VOCAB`／**未碰 port 5000 的 serve.py、未碰 129、未碰正式庫、零真資料**。

def _fingerprint_outside(path):
    """★動手**之前**現場量（R14）：標記段**以外**的內容 → **逐行 byte 級指紋**（含行尾）。

    回 (head_lines, tail_lines)。★**不用總長度、不用單一 sha**——R2：**總和相等可能兩邊互相抵消**，
    **逐格比**才抓得到「這裡多一行、那裡少一行」。
    """
    raw = open(path, 'rb').read()
    bm, em = H.BEGIN_MARK.encode('utf-8'), H.END_MARK.encode('utf-8')
    b, e = raw.index(bm), raw.index(em) + len(em)
    return raw[:b].splitlines(keepends=True), raw[e:].splitlines(keepends=True)


def _diff_cells(a, b):
    """逐格比對 → 回**所有**不同的格 [(格號, 前, 後)]。相等 ＝ 零損失。"""
    return [(i, a[i] if i < len(a) else None, b[i] if i < len(b) else None)
            for i in range(max(len(a), len(b)))
            if (a[i] if i < len(a) else None) != (b[i] if i < len(b) else None)]


def _run_write(*extra):
    return H.run([sys.executable, os.path.join(H.ROOT, 'handoff.py'), '--write', '--no-fetch']
                 + list(extra), cwd=H.ROOT)


def t_zero_loss():
    S = H.STATUS_PATH
    before_raw = open(S, 'rb').read()

    # ── 10a 前提斷言（R6：測「X 情況下 Y」之前先斷言 X 真的發生了）──
    #    沒這條，10c 可能只是在一個「本來就沒有 CRLF」的檔上空轉綠燈。
    crlf_before = before_raw.count(b'\r\n')
    lf_before = before_raw.count(b'\n') - crlf_before
    check('10a 前提：真 STATUS.md 存在、有標記、且行尾型態當場量得（不寫死）',
          H.BEGIN_MARK.encode('utf-8') in before_raw and H.END_MARK.encode('utf-8') in before_raw
          and (crlf_before + lf_before) > 0,
          '%d bytes｜CRLF=%d 行、bare LF=%d 行（實得，非寫死）' % (
              len(before_raw), crlf_before, lf_before))

    # ★動手之前取指紋（R14）——期望值就是這一份。
    head0, tail0 = _fingerprint_outside(S)

    try:
        # ── 10b/10c 真跑 `--write`（真起子行程，非搜字串）──
        rc, out, err = _run_write()
        after_raw = open(S, 'rb').read()
        check('10b 前提：`--write` 真的跑完且真的重生了 HANDOFF 段（否則 10c 是空轉）',
              rc == 0 and 'HANDOFF 段已整段重生' in out, 'rc=%d｜%s' % (rc, (out + err).strip()[-90:]))

        head1, tail1 = _fingerprint_outside(S)
        dh, dt = _diff_cells(head0, head1), _diff_cells(tail0, tail1)
        check('10c ★零損失：`--write` 後標記段**以外**逐行 byte 全等（頭 %d 行＋尾 %d 行，逐格比）'
              % (len(head0), len(tail0)),
              not dh and not dt,
              '不同的格：頭 %d 格、尾 %d 格｜首個差異 = %r' % (
                  len(dh), len(dt), (dh + dt)[0] if (dh + dt) else None))

        crlf_after = after_raw.count(b'\r\n')
        check('10d ★行尾未被改（CRLF 行數不變＝整本帳沒被偷偷換行尾）',
              crlf_after == crlf_before,
              'CRLF：前 %d → 後 %d（差 %d）' % (crlf_before, crlf_after, crlf_after - crlf_before))

        # ── 10e 冪等：再跑一次，標記段以外仍逐格全等 ──
        _run_write()
        head2, tail2 = _fingerprint_outside(S)
        check('10e 冪等：連跑兩次 `--write`，標記段以外仍逐格全等（不會每跑一次啃掉一點）',
              not _diff_cells(head0, head2) and not _diff_cells(tail0, tail2),
              '不同的格：頭 %d、尾 %d' % (len(_diff_cells(head0, head2)), len(_diff_cells(tail0, tail2))))

        # ── 10f 🔴紅向（本節核心）：**抽掉修復** → 斷言必須變紅 ──
        #    這正是修紅前的真寫法：universal-newline 讀 ＋ newline='\n' 寫。
        #    ★沒有這一條，10c/10d 可能只是「調成永遠綠燈」。
        with open(S, encoding='utf-8') as f:          # ← 舊寫法：universal newline（吃掉 \r）
            st_bad = f.read()
        bad = st_bad[:st_bad.index(H.BEGIN_MARK)] + H.BEGIN_MARK + '\nX\n' + H.END_MARK \
            + st_bad[st_bad.index(H.END_MARK) + len(H.END_MARK):]
        bad_path = S + '.redtest'
        with open(bad_path, 'w', encoding='utf-8', newline='\n') as f:   # ← 舊寫法：強制 LF
            f.write(bad)
        try:
            hb, tb = _fingerprint_outside(bad_path)
            n_bad = len(_diff_cells(head0, hb)) + len(_diff_cells(tail0, tb))
            # ★口徑（R10）：只算**標記段以外**的 byte 差，**不把段內縮水算進來**
            #   （段內本來就允許變＝那是它的工作；混在一起報會把數字灌水）。
            out_before = sum(map(len, head0)) + sum(map(len, tail0))
            out_bad = sum(map(len, hb)) + sum(map(len, tb))
            check('10f 🔴紅向：還原成修紅前的寫法（universal 讀＋newline=\'\\n\' 寫）→ 斷言**真的變紅**',
                  n_bad > 0,
                  '舊寫法弄髒標記段**以外** %d 行／共 %d 行，該區短 %d bytes'
                  '（＝每行的 \\r 全被吃掉；這就是被修掉的真 bug）' % (
                      n_bad, len(head0) + len(tail0), out_before - out_bad))
        finally:
            os.remove(bad_path)

        # ── 10g/10h 🔴紅向：故意多刪一行／少留一行 → 斷言必須變紅（證明它抓得到增刪）──
        check('10g 🔴紅向：故意**刪掉**標記段外一行 → 逐格比對真的抓到（不是永遠綠）',
              len(_diff_cells(head0, head0[:-1])) > 0, '抓到 %d 格' % len(_diff_cells(head0, head0[:-1])))
        check('10h 🔴紅向：故意**多留**一行 → 逐格比對真的抓到',
              len(_diff_cells(head0, head0 + [b'EXTRA\r\n'])) > 0,
              '抓到 %d 格' % len(_diff_cells(head0, head0 + [b'EXTRA\r\n'])))
        # 10i ★證明「逐格」不是裝飾：一個**總長度相等**的互相抵消（R2：總和相等可能互相抵消）。
        swapped = list(head0)
        if len(swapped) >= 2:
            swapped[0], swapped[1] = swapped[1], swapped[0]
        check('10i 🔴紅向：兩行互換（**總長度／總和完全相等**）→ 逐格比對仍抓到＝總和比抓不到的那種',
              sum(map(len, swapped)) == sum(map(len, head0)) and len(_diff_cells(head0, swapped)) > 0,
              '總長度相等 = %s，逐格抓到 %d 格' % (
                  sum(map(len, swapped)) == sum(map(len, head0)), len(_diff_cells(head0, swapped))))
        # ↑ 10f~10i 只驗「比對器 _diff_cells 抓得到」(比對器自測,不計紅向)。
        # ── 10f~10i 紅向框架(紅向修理隊 D 重做):破壞下在【真 handoff.py】上,在暫存沙箱真跑 `--write` ──
        #   沙箱 = 暫存目錄放 handoff.py(原樣或 RF.replace_once 破壞後)+ 00_HANDOFF/MACHINES.md + STATUS.md 的 byte 複本;
        #   產品的 STATUS_PATH = 自己目錄的 STATUS.md → 寫的是沙箱,worktree 的 STATUS.md 不被紅向碰到。
        #   被測 = 10c(標記段外逐格全等);基準 = 上面真跑的 10c;對照組 = 未破壞複本在沙箱也必須 0 格差。
        base10 = ('10c', not dh and not dt, (len(dh), len(dt)))
        src10 = open(H.__file__, encoding='utf-8').read()
        RET = "    return status_text[:b] + body + status_text[e + len(END_MARK):]"
        reds10 = (
            ('ctl', None, []),
            ('10f 紅向:產品退回修紅前寫法(universal 讀＋newline=\'\\n\' 寫)', '舊寫法',
             [("with open(STATUS_PATH, encoding='utf-8', newline='') as f:", "with open(STATUS_PATH, encoding='utf-8') as f:"),
              ("with open(tmp, 'w', encoding='utf-8', newline='') as f:", "with open(tmp, 'w', encoding='utf-8', newline='\\n') as f:")]),
            ('10g 紅向:產品 write_back 刪掉標記段外一行', '刪一行',
             [(RET, "    return status_text[:b].split(eol, 1)[1] + body + status_text[e + len(END_MARK):]")]),
            ('10h 紅向:產品 write_back 多留一行', '多一行',
             [(RET, "    return status_text[:b] + 'EXTRA' + eol + body + status_text[e + len(END_MARK):]")]),
            ('10i 紅向:產品 write_back 兩行互換(總長不變)', '兩行互換',
             [(RET, "    _h = status_text[:b].split(eol, 2)\n    return eol.join([_h[1], _h[0], _h[2]]) + body + status_text[e + len(END_MARK):]")]),
        )
        env10 = dict(os.environ)
        env10['PYTHONPATH'] = H.ROOT          # 子行程(本測自己起的)找得到 data_leak_gate;不動使用者層環境變數
        env10.pop('ATLAS_RECON_DIR', None)    # 沙箱不跑 A0(與零損失無關,省時)
        sb_root = tempfile.mkdtemp(prefix='ho_sb10_')
        try:
            for nm_, tag_, edits_ in reds10:
                txt = src10
                mech = None
                try:
                    for o_, n_ in edits_:
                        txt = RF.replace_once(txt, o_, n_)
                except RF.RedInvalid as ex:
                    mech = str(ex)
                if mech:
                    v = RF.judge(nm_, '10c', RF.observations([base10]), [], mech)
                    VERDICTS.append(v); print('  ' + v.line()); continue
                d = os.path.join(sb_root, 'ctl' if tag_ is None else 'r%d' % reds10.index((nm_, tag_, edits_)))
                os.makedirs(os.path.join(d, '00_HANDOFF'))
                with open(os.path.join(d, 'handoff.py'), 'w', encoding='utf-8') as f:
                    f.write(txt)
                shutil.copyfile(H.MACHINES_PATH, os.path.join(d, '00_HANDOFF', 'MACHINES.md'))
                sp = os.path.join(d, 'STATUS.md')
                with open(sp, 'wb') as f:
                    f.write(before_raw)
                hs0, ts0 = _fingerprint_outside(sp)
                p = subprocess.run([sys.executable, os.path.join(d, 'handoff.py'), '--write', '--no-fetch'],
                                   cwd=d, env=env10, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   encoding='utf-8', errors='replace', timeout=600)
                wrote = p.returncode == 0 and 'HANDOFF 段已整段重生' in (p.stdout or '') and sp in (p.stdout or '')
                hs1, ts1 = _fingerprint_outside(sp)
                dh_, dt_ = _diff_cells(hs0, hs1), _diff_cells(ts0, ts1)
                row = ('10c', not dh_ and not dt_, (len(dh_), len(dt_)))
                if tag_ is None:
                    check('10c-ctl 對照:未破壞的 handoff 複本在沙箱真跑 --write → 寫的是沙箱 STATUS 且標記段外 0 格差',
                          wrote and row[1], 'rc=%d 寫了=%s 差 頭%d/尾%d｜%s' % (
                              p.returncode, wrote, len(dh_), len(dt_), ((p.stdout or '') + (p.stderr or '')).strip()[-120:]))
                    continue
                extra = ''
                ok_red = wrote and not row[1]
                if tag_ == '兩行互換':
                    same_len = sum(map(len, hs1)) == sum(map(len, hs0)) and len(hs1) == len(hs0)
                    ok_red = ok_red and same_len and len(dh_) == 2
                    extra = '｜總長相等=%s' % same_len
                check('%s-red 🔴 真 handoff %s 後在沙箱 --write → 10c 逐格比對真的抓到' % (nm_[:3], tag_),
                      ok_red, 'rc=%d 寫了=%s 差 頭%d/尾%d%s' % (p.returncode, wrote, len(dh_), len(dt_), extra))
                vd(nm_, '10c', base10, row)
        finally:
            shutil.rmtree(sb_root, ignore_errors=True)

    finally:
        # 真 STATUS.md 一律還原成動手前那一份（本測不留痕）。
        with open(S, 'wb') as f:
            f.write(before_raw)
    check('10j 收尾：真 STATUS.md 已還原成動手前的 byte（本測零殘留）',
          open(S, 'rb').read() == before_raw, '%d bytes' % len(before_raw))


# ═════ 11. 邊界情境真測（D-31 第 3 條）：這支工具的失敗模式是**吃掉整本帳** ═════

def t_boundaries():
    body = 'AAA\nBBB\n%s\nOLD\n%s\nCCC\nDDD\n'

    good11 = H.write_back(body % (H.BEGIN_MARK, H.END_MARK), 'NEW')   # 11b/11c 的正向基準:單一對、順序正確
    base11 = ('wb11', good11 is not None, good11)
    # 11a 無標記 → fail-closed（不猜位置亂插；亂插會生出第二份 HANDOFF）
    check('11a 無標記 → 回 None（fail-closed，不猜位置）',
          H.write_back('完全沒有標記的帳本\nAAA\n', 'NEW') is None, 'None')

    # 11b 標記重複 → 歧義不猜（同 FINDING-1「兩份 PENDING_RELEASE」的形狀）
    dup = (body % (H.BEGIN_MARK, H.END_MARK)) + (body % (H.BEGIN_MARK, H.END_MARK))
    check('11b 🔴標記**重複**（兩對）→ 回 None（歧義不猜；舊寫法會只換第一對、留下第二份 HANDOFF）',
          H.write_back(dup, 'NEW') is None,
          'BEGIN 出現 %d 次 → %r' % (dup.count(H.BEGIN_MARK), H.write_back(dup, 'NEW')))
    gd = H.write_back(dup, 'NEW')
    vd('11b 紅向:標記重複兩對', 'wb11', base11, ('wb11', gd is not None, gd))

    # 11c 標記**順序顛倒**（END 在 BEGIN 之前）→ 回 None，且**不得丟未捕捉的例外**
    rev = 'AAA\n%s\n中間\n%s\nBBB\n' % (H.END_MARK, H.BEGIN_MARK)
    try:
        got = H.write_back(rev, 'NEW')
        ok, why = got is None, repr(got)
    except Exception as ex:                     # 舊寫法在這裡丟 ValueError（未捕捉）
        ok, why = False, '丟例外 %s: %s' % (type(ex).__name__, ex)
    check('11c 🔴標記**順序顛倒** → 回 None 且不丟未捕捉例外', ok, why)
    vd('11c 紅向:標記順序顛倒', 'wb11', base11, ('wb11', (not ok) and not why.startswith('丟例外') and got is not None, got if not why.startswith('丟例外') else why))

    # 11d 檔尾無換行 → 標記段外的「無換行」原樣保留（不得偷加一個 \n）
    tail_no_nl = 'AAA\n%s\nOLD\n%s\n檔尾沒有換行' % (H.BEGIN_MARK, H.END_MARK)
    out = H.write_back(tail_no_nl, H.BEGIN_MARK + '\nNEW\n' + H.END_MARK)
    check('11d 檔尾**無換行** → 原樣保留（沒被偷加 \\n，也沒被吃掉）',
          out.endswith('檔尾沒有換行') and not out.endswith('\n'), repr(out[-14:]))

    # 11e CRLF 檔 → 標記段外**每一個 \r\n 原封不動**，且產生的段落跟著用 CRLF（不混行尾）
    crlf = ('AAA\r\nBBB\r\n%s\r\nOLD\r\n%s\r\nCCC\r\nDDD\r\n' % (H.BEGIN_MARK, H.END_MARK))
    o = H.write_back(crlf, H.BEGIN_MARK + '\nNEW\n' + H.END_MARK)
    outside_ok = o.startswith('AAA\r\nBBB\r\n') and o.endswith('\r\nCCC\r\nDDD\r\n')
    check('11e ★CRLF 檔 → 標記段外 \\r\\n 原封不動，且新段落跟著用 CRLF（不混行尾）',
          outside_ok and '\r\nNEW\r\n' in o and o.count('\n') == o.count('\r\n'),
          '外圍保住=%s｜段內 CRLF=%s｜孤兒 LF=%d' % (
              outside_ok, '\r\nNEW\r\n' in o, o.count('\n') - o.count('\r\n')))

    # 11f LF 檔 → 保持 LF（**不得**反過來被強制成 CRLF；修復不能矯枉過正）
    lf = 'AAA\nBBB\n%s\nOLD\n%s\nCCC\n' % (H.BEGIN_MARK, H.END_MARK)
    o2 = H.write_back(lf, H.BEGIN_MARK + '\nNEW\n' + H.END_MARK)
    check('11f LF 檔 → 仍是 LF（修復沒有反過來把 LF 檔強制成 CRLF）',
          '\r' not in o2 and o2.startswith('AAA\nBBB\n') and o2.endswith('\nCCC\n'), repr(o2[:12]))

    # 11g ★寫入中途**真殺進程**（D-31 第 3 條「真殺進程」）→ **絕不可毀掉 STATUS.md**
    #     做法：真起 `handoff.py --write` 子行程，在**橫跨整個寫入時窗**的各時點真的 kill 它，
    #     每次都斷言真 STATUS.md **標記段外與動手前逐格全等**（os.replace 原子 → 要嘛舊、要嘛整份新）。
    #
    # ★★ 本條的**假綠事故**（本次修紅當場逼出來的，留檔警惕 R6「綠燈不等於證據」）：
    #    初版用 `stdout=subprocess.PIPE` **卻從不讀那個 pipe** → 子行程印到一半**卡在滿掉的
    #    pipe buffer 上**，`--write` **根本沒跑到寫入那一步**就被殺。結果是 **6/6「完整」全綠**，
    #    但它測到的是「一個卡住的行程不會寫檔」——**這不是寫入中被殺，是根本沒開始寫**。
    #    實測 `--write` 全程僅 **0.79s**，而初版連 **1.2s** 的那次都還「沒跑完」＝ 破綻。
    #    修正：stdout → DEVNULL（不製造 pipe 死結）＋ **前提斷言**（下方 11g-pre）強制證明
    #    這一輪**真的橫跨了寫入時點**：必須**同時**觀察到「被殺」與「跑完」兩種結局，
    #    否則本條判紅——**不准再用一個沒跑到寫入的迴圈換綠燈**。
    #    ★11g-pre 加上去之後**當場又抓到第二次假綠**：改用 DEVNULL 後仍 12/12「被殺」、0 次跑完
    #    （掃到 0.95s 都沒跑完）＝ 迴圈**還是**沒摸到寫入那一刻 → 前提斷言判紅、拒絕給分。
    #    故 kill 時點**不寫死秒數**（寫死的秒數換一台機就爛，且那是寫死期望值）：
    #    **當場先實測一次全程耗時 T，再以 T 的比例掃 0.1T～1.3T** → 結構上保證橫跨寫入時點。
    S = H.STATUS_PATH
    snap = open(S, 'rb').read()
    snap_path = S + '.snapshot'
    try:
        with open(snap_path, 'wb') as f:
            f.write(snap)
        hs, ts = _fingerprint_outside(snap_path)      # 動手前的期望值（R14）

        # ★當場實測全程耗時 T（不寫死秒數；換機自動跟著變）。
        #   取**兩次的最大值**：單次取樣會被快取／機器負載騙（實得：校準跑 0.88s，
        #   但迴圈內每次都要 ~1.3s → 掃到 1.3T 竟仍 0 次跑完 ＝ 前提斷言第三次抓到空轉）。
        cal = []
        for _ in range(2):
            t0 = time.time()
            subprocess.Popen([sys.executable, os.path.join(H.ROOT, 'handoff.py'), '--write', '--no-fetch'],
                             cwd=H.ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).wait()
            cal.append(time.time() - t0)
        T = max(cal)

        survived, killed_n, done_n, details = 0, 0, 0, []
        delays = [round(T * k, 3) for k in
                  (0.15, 0.3, 0.45, 0.6, 0.75, 0.9, 1.05, 1.2, 1.5, 1.9, 2.4, 3.0)]
        for delay in delays:
            p = subprocess.Popen([sys.executable, os.path.join(H.ROOT, 'handoff.py'),
                                  '--write', '--no-fetch'],
                                 cwd=H.ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                p.wait(timeout=delay)
                killed = False
                done_n += 1
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
                killed = True
                killed_n += 1
            cur = open(S, 'rb').read()
            # 判準：檔案必須**完整**（頭尾標記都在、非空、非截斷），且標記段外與動手前**逐格全等**。
            intact = (H.BEGIN_MARK.encode('utf-8') in cur and H.END_MARK.encode('utf-8') in cur
                      and len(cur) > 0)
            if intact:
                h0, t0 = _fingerprint_outside(S)
                intact = not _diff_cells(hs, h0) and not _diff_cells(ts, t0)
            survived += bool(intact)
            details.append('%.2fs:%s%s' % (delay, '完整' if intact else '**毀了**',
                                           '(殺)' if killed else '(跑完)'))
        # 11g-pre ★前提斷言（R6）：先證明這一輪**真的橫跨了寫入時點**，否則 11g 是空轉。
        check('11g-pre 前提：kill 時點**真的橫跨寫入時窗**（同時觀察到「被殺」與「跑完」兩種結局）',
              killed_n > 0 and done_n > 0,
              '實測全程 T=%.2fs（當場量，非寫死）→ 掃 %.2f～%.2fs：被殺 %d 次、跑完 %d 次'
              '（各 >0 才代表掃過了寫入那一刻）｜%s' % (
                  T, delays[0], delays[-1], killed_n, done_n, '、'.join(details)))
        check('11g ★寫入中途**真殺進程** %d 次 → STATUS.md 每次都完整、標記段外零損失（絕不吃掉整本帳）'
              % len(delays),
              survived == len(delays), '%d/%d 完整' % (survived, len(delays)))
    finally:
        with open(S, 'wb') as f:
            f.write(snap)
        for junk in (S + '.handoff.tmp', snap_path):
            if os.path.exists(junk):
                os.remove(junk)
    check('11h 收尾：真殺進程測完，STATUS.md 已還原且無殘留 tmp',
          open(S, 'rb').read() == snap and not os.path.exists(S + '.handoff.tmp'), 'OK')


for fn in (t_machine, t_behind, t_sha_reconcile, t_vocab, t_recon, t_parse, t_write_back, t_cp950,
           t_e2e, t_zero_loss, t_boundaries):
    print('\n──── %s ────' % fn.__name__)
    fn()

print('\n══════ 總計：%d PASS / %d FAIL ══════' % (len(PASS), len(FAIL)))
print('紅向框架:' + RF.summary(VERDICTS))
if FAIL:
    print('FAIL 清單：%s' % FAIL)
sys.exit(0 if not FAIL else 1)
