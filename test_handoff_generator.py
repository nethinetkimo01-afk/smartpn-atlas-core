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

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

import handoff as H

PASS = []
FAIL = []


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
    half = H.detect_machine(mm, r'X\user', r'C:\Users\jim')
    check('1d 🔴紅向：帳號對但 %USERPROFILE% 是別台 → 不算辨出', half is None, repr(half))

    # 前提斷言 + 紅向：台帳被抽掉（空檔）→ 一定辨不出。
    check('1e 🔴紅向：台帳空 → 辨機失敗', H.detect_machine('', ident['whoami'], ident['userprofile']) is None,
          'None')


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
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ══════════════════ 4. 環境驗身：詞庫缺席 fail-closed ══════════════════

def t_vocab():
    old = os.environ.get('ATLAS_LEAK_VOCAB')

    # 前提斷言：正常情況下它真的讀得到、且**詞數是實得的**（不寫死 279）。
    if old and os.path.isfile(old):
        v = H.vocab_facts()
        with open(old, encoding='utf-8') as f:
            manual = len({ln.strip().upper() for ln in f if len(ln.strip()) >= 2})
        check('4a 前提：詞庫在場，詞數＝實算（非寫死）', v['words'] == manual and v['words'] > 0,
              'vocab_facts=%s ｜ 獨立重算=%s' % (v['words'], manual))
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
        total, per = H.leak_scan_worktree([H.STATUS_PATH])
        check('4d 🔴紅向：詞庫缺席 → I2 回 None ＝ 擋下寫入（fail-closed）', total is None, repr(total))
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
    try:
        os.environ['ATLAS_RECON_DIR'] = os.path.join(tempfile.gettempdir(), 'no_such_recon_dir_xyz')
        check('5a 前提：指到的目錄真的不存在', not os.path.isdir(os.environ['ATLAS_RECON_DIR']),
              os.environ['ATLAS_RECON_DIR'])
        r = H.recon_facts()
        check('5b 🔴紅向：基準庫缺席 → 據實報「fail-closed」且 A0 不謊報綠',
              r['db_exists'] is False and r['a0_rc'] is None and 'fail-closed' in r['note'],
              'db_exists=%s a0_rc=%s' % (r['db_exists'], r['a0_rc']))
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

    # 🔴 紅向：**同名兩段** → 必須判歧義，不准替讀者猜（D-42／R25）。
    dup = st + '\n\n# PENDING_RELEASE（假的第二份）\n\n| # | x |\n|---|---|\n| P-99 | 假 |\n'
    d = H.open_items(dup)['PENDING_RELEASE']
    check('6e 🔴紅向：STATUS 有兩份同名 PENDING_RELEASE → 判歧義（不猜是哪一份）',
          isinstance(d, dict) and d.get('_ambiguous') == 2, repr(d))

    # 🔴 紅向：段落整個不見 → 回 None，不靜默回空清單（空清單會被讀成「沒有未結事項」）。
    gone = H.open_items('# 什麼都沒有\n')
    check('6f 🔴紅向：段落不存在 → 回 None（不靜默回空＝「沒有待放行」）',
          gone['PENDING_RELEASE'] is None and gone['JIM_QUESTIONS'] is None, repr(gone))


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
    check('7c 🔴紅向：STATUS 沒有標記 → 回 None（fail-closed，不猜位置亂插）',
          H.write_back('沒有標記的檔\n', 'X') is None, 'None')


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


for fn in (t_machine, t_behind, t_sha_reconcile, t_vocab, t_recon, t_parse, t_write_back, t_cp950, t_e2e):
    print('\n──── %s ────' % fn.__name__)
    fn()

print('\n══════ 總計：%d PASS / %d FAIL ══════' % (len(PASS), len(FAIL)))
if FAIL:
    print('FAIL 清單：%s' % FAIL)
sys.exit(0 if not FAIL else 1)
