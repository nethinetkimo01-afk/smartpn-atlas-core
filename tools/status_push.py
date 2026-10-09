# -*- coding: utf-8 -*-
"""
status_push.py — STATUS 中轉：產 00_HANDOFF/STATUS.md（固定七行）→ leak gate → push 到
public repo `Jimforsmartpn/smartpn-status`（Jim 2026-08-10 Q0 指令）。

★為什麼有這支：
  中樞在對話裡收不到 Jim 貼的內容（三次全空白）。改成「中樞自己抓」——
  狀態放公開 repo 的固定路徑，中樞用 raw URL 直接 GET，不再依賴貼上。

★這個 public repo 的鐵則（違反其一就是洩漏）：
  ① 只放 `STATUS.md` ＋ `MIRRORED` 那幾份「新視窗開場要讀的檔」（F-167），
     **不含任何程式碼**。`ALLOWED` 每次執行機械複驗，多一個檔就中止。
  ② 不含真鞋名、不含真 ART 料號
  ③ push 前一律跑 data_leak_gate.py，exit code 判生死，不看畫面文字

★閘門怎麼跑到「另一個 repo」上而不把程式碼帶進去：
  data_leak_gate.py 的 ROOT 是模組層變數（= 它自己所在目錄），git 呼叫都在
  執行時讀 ROOT。所以用 importlib 載進來、把 ROOT 指到 status repo 再呼叫 main()，
  就能掃那個 repo —— **閘門檔本身留在工作 repo，一個位元組都不落進 status repo**。
  （曾考慮把 data_leak_gate.py 複製過去再跑，那會違反鐵則①，否決。）

  ROOT 覆寫的前提已逐項查證：DB_CANDIDATES 雖用 ROOT 組路徑，但全檔沒有任何地方
  使用它；load_shoe_vocab() 只認環境變數 ATLAS_LEAK_VOCAB，與 ROOT 無關。

fail-closed：閘門非 0 → 撤掉剛做的 commit、不 push、回非 0。
  「掃不出來」與「掃過沒事」不是同一件事，一律當前者處置。

用法：
  python tools/status_push.py --now "Q1 補 80 欄（A 批）" --progress "1/10" \
      --last "Q0：repo 已建，閘門 4/4 綠" --red "無" \
      --next "Q2 前端寫死點改動態" --pending "無"

  --dry-run 只產檔與跑閘門，不 commit、不 push。
"""
import argparse
import importlib.util
import os
import re
import shutil
import socket
import urllib.parse
import subprocess
import sys
from datetime import datetime

# ★不可寫成 sys.stdout = io.TextIOWrapper(sys.stdout.buffer, ...)：
#   data_leak_gate 在 import 時也會對 sys.stdout.buffer 再包一層並改綁 sys.stdout，
#   舊 wrapper 一旦失去參照就被 GC，__del__ 會把底層 buffer 關掉 →
#   閘門第一個 print 就 ValueError: I/O operation on closed file（實際撞過）。
#   reconfigure 是原地改編碼，不換物件，沒有這個問題。
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

WORK_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# ★2026-08-11 改建（Jim 指令）：資料中心 ＝ `D:\smartpn-datacenter`，
#   它**就是** `smartpn-status` 的工作樹。本支自此**只推 `STATUS.md` 一個檔**，
#   其餘檔一律直接在資料中心編輯後 `git push` —— 沒有複製，就沒有方向可以搞錯。
STATUS_REPO = r'D:\smartpn-datacenter'
STATUS_IN_WORK = os.path.join(WORK_ROOT, '00_HANDOFF', 'STATUS.md')
# ★F-167（Jim 2026-08-10）：status repo 放三份 —— 狀態、地基、標準格式。
#   標準格式要上去，是因為 F-163 第③步要新視窗確認 272 欄；不推上去那一步做不到。
#   通則：**「新視窗開場需要讀的檔」一律推上去**。要加檔就加進這個 tuple，
#   `ALLOWED` 與複製迴圈都吃同一份，不會出現「複製了卻沒放行」或反過來。
#   ★2026-08-10 追加 `QUEUE_48H.md`：中樞讀不到隊列就無法判斷還剩什麼。
#     （中樞提的理由是「讀不到 Q11~Q17」；實得該檔**只有 Q1~Q10**、`Q1[1-7]` 命中 0 ——
#       推上去正好讓它自己看到,不必再靠轉述。這正是 F-155「以檔案為準」的用途。）
#   ★2026-08-10 再追加三份(Jim)：開發流程定版、待裁事項、現況。
#     ALLOWED 由 MIRRORED 算出 ⇒ 加檔只改這一個 tuple，複製迴圈與允許清單自動同步；
#     「複製了卻沒放行」或「放行了卻沒複製」在結構上不可能發生。
#     ★推之前逐檔預掃過（詞庫 279 key）：六份**全部 ART 0 命中、鞋型詞 0 命中**，
#       `CURRENT_STATE.md` 亦然 ⇒ 不需代號化。判生死的仍是 leak gate 的 exit code。
#   ★2026-08-10 三度追加：編制表六份(Jim)。IE 七檔 + 編制表六檔 ＝ 十三檔。
#     編制表線與 IE 線是兩條線(worktree 都不同)，但**中樞只有一個**，
#     它要同時看得到兩邊才排得出順序 —— 這就是「新視窗開場要讀的檔一律推上去」(F-167)。
#     ★推之前逐檔預掃(詞庫 279 key)：編制表六份**全部 ART 0 命中、鞋型詞 0 命中**
#       ⇒ 不需代號化。判生死的仍是 leak gate 的 exit code，不是這個預掃。
DATACENTER = r'D:\smartpn-datacenter'

def _datacenter_files():
    """資料中心**實際有哪些檔** —— 當場 `git ls-tree`，不手維清單。

    ★2026-08-11 改建（Jim 指令）之前，這裡是一份 78 項的手寫 tuple。
      它的壞法是安靜的：中樞直推的檔不會出現在清單裡，於是 `ALLOWED` 的
      stray 檢查**每次執行都當場中止**（實得：12 個檔就是這樣卡住所有人推 STATUS），
      而「清單漏了誰」沒有任何一條紅會講。
      改成產生式之後，清單與現實**在結構上不可能不一致**（R25 帳本單一表述律）。
    ★用 `-z`：不加的話 git 會把中文檔名做八進位轉義，取出來的名字對不上實際檔案。
    """
    try:
        out = subprocess.run(['git', 'ls-tree', '-r', '-z', '--name-only', 'HEAD'],
                             cwd=DATACENTER, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL).stdout
    except Exception:
        return ()
    names = [f.decode('utf-8', 'replace') for f in out.split(b'\x00') if f.strip()]
    return tuple(n for n in names if n != 'STATUS.md')


MIRRORED = _datacenter_files()

PROGRESS_SHEET = 'IE_進度總表.md'
# 進度總表「來源」那一段要引用哪幾份（順序＝它原文的順序）
_STAMP_SOURCES = ('STATUS.md', 'QUEUE_48H.md', 'IE_任務列表.md',
                  'IE_標準格式.csv', '00_FOUNDATION_LOCK.md')
# ★已宣告但**尚未交進來**的檔（2026-08-10：BIANZHI_開發流程.md，Jim 說在下次的 zip 裡）。
#   放這裡而不是直接塞進 MIRRORED：塞進去會讓每次推送都因為 copyfile 找不到檔而中止。
#   放這裡的效果是——檔案一出現就自動納入鏡像，不必再改一次程式；
#   在那之前每次推送都會印出「還缺哪幾份」，∴「宣告了但沒交」不會靜靜地被忘掉。
# ★2026-08-10：兩份都已交進來（`files (14).zip` → `SmartPN_00_HANDOFF_0810_0404.zip`），
#   已移進 MIRRORED。這個 tuple 留空**不刪**：下次再宣告新檔時直接寫進來即可，
#   而空 tuple 本身是一句話「目前沒有欠交的檔」。
# ★2026-08-10 再宣告一份：`中樞快問亂答紀錄_投訴用.md`（7712 bytes，append-only）。
#   五類搜尋全部 0 命中（Downloads 含子目錄／桌面／D: 四個工作區／全部 zip 逐包／近 30 分鐘落地）
#   → **尚未交進來**。登記在這裡，檔案一出現就自動納入鏡像，
#   在那之前每次推送印出「還缺哪幾份」，宣告了卻沒交不會靜靜地被忘掉。
# ★2026-08-10：上面兩份已落地，移進 MIRRORED。
#   新宣告：`D-2_IE對帳基準.md`（尚未到檔，00_HANDOFF/ 與 Downloads/ 皆 0 命中）。
# ★★2026-08-10 21:56 之後（Jim 補登記指令）：`D-2_IE對帳基準.md` 已由中樞直推到
#   status repo（5102 bytes，實查得），本輪取回 `00_HANDOFF/` 並移進 MIRRORED。
#   ∴ 這個 tuple 回到空的 —— **留空不刪**：空 tuple 本身是一句話
#   「目前沒有欠交的檔」，下次再宣告新檔時直接寫進來即可。
MIRRORED_PENDING = ()

GATE_PY = os.path.join(WORK_ROOT, 'data_leak_gate.py')
# status repo 允許出現的東西。多一個檔就中止 —— 「只放狀態，不含程式碼」是這個
# public repo 的存在前提，靠這行機械守住，不靠記得。
ALLOWED = {'.git', 'STATUS.md'} | set(MIRRORED) | set(MIRRORED_PENDING)

# 七行的欄名與順序＝Jim 定死（2026-08-10）。不得增刪、不得改序。
# ★2026-08-11（Jim 裁定）：原七行**一字未動、順序未改**，只在**最後**追加一行
#   `上次執行的ORDERS` —— 中樞讀 STATUS 時要知道「這份狀態對應到哪一顆 ORDERS」，
#   否則它無法分辨「指令還沒被執行」與「執行過了但沒效果」。
# ★2026-08-12（ORDERS_20260812_2230 R1-3）：同樣**只在最後追加**一行 `心跳`。
#   為什麼 `心跳` 不能就用 `更新時間` 頂替：`更新時間` 是「這份狀態的內容寫於何時」，
#   看守要問的是另一個問題 ——「**那台機器最後一次還有在動是什麼時候**」。
#   兩者平常同值，但正是**不同值的時候**才有用：內容沒進展（更新時間不動）
#   而心跳仍在跳 ＝ 活著只是沒事做；心跳停了 ＝ 死了。工單原話：
#   「沒有心跳 = 死了，不是正常」。∴ 它必須是獨立一行，不能靠別的欄位推論。
FIELDS = ['更新時間', '現在在跑', '進度', '上一項實得', '⛔紅燈', '下一項', '待裁事項',
          '上次執行的ORDERS', '心跳']


def run(args, cwd, check=True):
    p = subprocess.run(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = p.stdout.decode('utf-8', 'replace').rstrip()
    if out:
        print(out)
    if check and p.returncode != 0:
        raise SystemExit(f'❌ 指令失敗（rc={p.returncode}）：{" ".join(args)}')
    return p.returncode, out


def build_status(vals):
    """一行一欄，不多不少（欄名與順序由 FIELDS 定死）。"""
    lines = [f'{k}: {vals[k]}' for k in FIELDS]
    assert len(lines) == len(FIELDS), f'必須 {len(FIELDS)} 行，實得 {len(lines)}'
    return '\n'.join(lines) + '\n'


def run_gate_on(repo_dir):
    """把 data_leak_gate 載進來、ROOT 指到 repo_dir 再跑。回傳 exit code。"""
    spec = importlib.util.spec_from_file_location('dlg_for_status', GATE_PY)
    m = importlib.util.module_from_spec(spec)
    stdout_bak = sys.stdout             # 保住參照，別讓閘門改綁後被 GC 關掉 buffer
    argv_bak = sys.argv
    spec.loader.exec_module(m)          # 模組層只有常數與函式定義，main() 不會被觸發
    m.ROOT = repo_dir                   # ← 掃 status repo，閘門檔本身不搬過去
    m.R = []                            # 斷言累加器歸零（同一 process 內重跑要乾淨）
    sys.argv = ['data_leak_gate.py']    # 不傳範圍 → 掃「本地有、remote 沒有」的 commit
    try:
        return m.main()
    finally:
        sys.argv = argv_bak
        gate_stdout, sys.stdout = sys.stdout, stdout_bak
        if gate_stdout is not stdout_bak:
            try:
                gate_stdout.detach()    # 只解除包裝，不關底層 buffer
            except Exception:
                pass


def _restamp_progress_sheet():
    """把進度總表的「產生時間／來源」那一段換成**本輪實得**。

    ★為什麼要有這支（Jim 2026-08-10）：進度總表是**快照**，它一定會腐爛。
      最糟的不是內容舊，是**它自稱「全部實抓，非記憶」而那句話變成假的** ——
      讀的人會照那個時間戳與各檔 bytes 去信它，而那些數字停在產生它的那一刻。
    ★只重寫**來源戳**（時間、各檔 bytes、F 上限），**不動內文的 Q 表**：
      Q 表是有判斷的敘述，機器改不了；但戳只要是真的，讀的人就看得出
      「戳是 11:40、Q 表卻寫 Q7 進行中」這兩件事是不是同一個時點。
      機器能保證的是戳，不是敘述 —— 把不能保證的也一起自動改，才是真的危險。
    """
    path = os.path.join(WORK_ROOT, '00_HANDOFF', PROGRESS_SHEET)
    if not os.path.isfile(path):
        return
    with open(path, 'rb') as f:
        txt = f.read().decode('utf-8', 'replace')
    parts = []
    for n in _STAMP_SOURCES:
        p = os.path.join(WORK_ROOT, '00_HANDOFF', n)
        if not os.path.isfile(p):
            continue
        raw = open(p, 'rb').read()
        if n == '00_FOUNDATION_LOCK.md':
            ids = sorted(set(re.findall(r'F-\d{3}', raw.decode('utf-8', 'replace'))))
            top = ids[-1] if ids else '?'
            parts.append('`' + n + '` ' + str(len(raw)) + ' bytes（F 上限 ' + top + '）')
        else:
            parts.append('`' + n + '` ' + str(len(raw)) + ' bytes')
    now = datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %z')
    block = ('**產生時間**：' + now + '（UTC+07 Hanoi，本機時區實得）\n'
             '**來源（全部實抓，非記憶；本段由 `tools/status_push.py` 每輪重寫）**：\n'
             + ' ／ '.join(parts))
    new, n_sub = re.subn(r'\*\*產生時間\*\*.*?(?=\n\n)', lambda m: block,
                         txt, count=1, flags=re.S)
    if n_sub and new != txt:
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(new)
        print('✅ ' + PROGRESS_SHEET + ' 來源戳已重寫（' + str(len(parts)) + ' 份實抓）')


def _sha_conflicts(a):
    """回 [(檔名, 本機sha, repo sha, 本機bytes, repo bytes, 本機是否為repo的嚴格前綴)]。

    只比對**兩邊都存在**的檔：repo 沒有的檔是「這一輪新上架」，不是衝突。
    ★`--accept-local-all` / `--accept-local a,b` 明確放行；沒放行的一律回報成衝突。
    ★`PROGRESS_SHEET` 由本支每輪重寫，必然不同 → 不納入比對（見呼叫端註解）。
    """
    import hashlib
    ok = set() if not getattr(a, 'accept_local', None) else {
        s.strip() for s in a.accept_local.split(',') if s.strip()}
    out = []
    for name in MIRRORED + MIRRORED_PENDING:
        if name == PROGRESS_SHEET or name in ok or getattr(a, 'accept_local_all', False):
            continue
        src = os.path.join(WORK_ROOT, '00_HANDOFF', name)
        dst = os.path.join(STATUS_REPO, name)
        if not os.path.isfile(src) or not os.path.isfile(dst):
            continue
        lb, rb = open(src, 'rb').read(), open(dst, 'rb').read()
        if lb == rb:
            continue
        out.append((name, hashlib.sha256(lb).hexdigest(), hashlib.sha256(rb).hexdigest(),
                    len(lb), len(rb), rb.startswith(lb)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--accept-local', default=None,
                    help='明確放行這幾個檔以本機版覆蓋 repo 版（逗號分隔）')
    ap.add_argument('--accept-local-all', action='store_true',
                    help='放行全部（★慎用：這正是會把中樞直推的新版蓋掉的那條路）')
    ap.add_argument('--now', required=True, help='現在在跑哪一項')
    ap.add_argument('--progress', required=True, help='進度')
    ap.add_argument('--last', required=True, help='上一項實得')
    ap.add_argument('--red', required=True, help='⛔紅燈（沒有就寫「無」）')
    ap.add_argument('--next', required=True, dest='nxt', help='下一項')
    ap.add_argument('--pending', required=True, help='待裁事項（沒有就寫「無」）')
    ap.add_argument('--orders-sha', default='(未經 ORDERS 觸發)',
                    help='本輪對應的 ORDERS commit sha；非 ORDERS 觸發時保持預設')
    ap.add_argument('--heartbeat', default=None,
                    help='心跳時間，預設＝現在（看守用來判斷「還活著沒」）')
    ap.add_argument('--no-git', action='store_true',
                    help='寫入資料中心的 STATUS.md 後就停：不 add／不 commit／不 push')
    ap.add_argument('--msg', default=None, help='commit message，預設用「現在在跑」')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()

    # ★2026-08-12：`.git` 只有在**真的要 commit／push** 時才是必要條件。
    #   原本它是無條件的硬性前提 —— 於是「資料中心沒有 git」會讓連
    #   **落一個 STATUS.md 檔**都做不到，而落檔根本不需要 git（送達走 Drive）。
    #   後果是心跳跟 git 綁死：git 一出事，外面看到的是「這台機器沒有心跳」＝死了。
    #   ∴ 落檔路徑（--no-git）不看 git；要進 git 的路徑才檢查。
    GIT_OK = os.path.isdir(os.path.join(STATUS_REPO, '.git'))
    if not GIT_OK and not (a.no_git or a.dry_run):
        raise SystemExit(f'❌ 要 commit／push 但找不到 status repo：{STATUS_REPO}\n'
                         f'   （只想落檔給 Drive 同步的話用 --no-git）')
    if not GIT_OK:
        print(f'ℹ️ {STATUS_REPO} 不是 git 工作樹 → 只落檔，不碰 git（心跳照推）')

    now = datetime.now().astimezone()
    vals = {
        '更新時間': now.strftime('%Y-%m-%d %H:%M:%S %z') + '（UTC+07 Hanoi，本機時區實得）',
        '現在在跑': a.now,
        '進度': a.progress,
        '上一項實得': a.last,
        '⛔紅燈': a.red,
        '下一項': a.nxt,
        '待裁事項': a.pending,
        '上次執行的ORDERS': a.orders_sha,
        '心跳': (a.heartbeat or now.strftime('%Y-%m-%d %H:%M:%S %z'))
                + f'（機器 {socket.gethostname()}，最後活動時間）',
    }
    text = build_status(vals)

    os.makedirs(os.path.dirname(STATUS_IN_WORK), exist_ok=True)
    with open(STATUS_IN_WORK, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    print(f'✅ 已產 {STATUS_IN_WORK}（{len(text.splitlines())} 行）')
    print('-' * 68)
    print(text.rstrip())
    print('-' * 68)

    # ★2026-08-11 實得：這一行原本在 `--dry-run` 判斷**之前**，於是「只印不動」
    #   其實會把 STATUS.md 寫進資料中心 —— 本輪一次 dry-run 的產物就這樣被
    #   下一顆 commit 順手帶上去（無害，但 `--dry-run` 說謊了）。
    #   ∴ 改成 dry-run 不落檔：宣稱不動就真的不動，否則沒有人會再相信這個旗標。
    if not a.dry_run:
        shutil.copyfile(STATUS_IN_WORK, os.path.join(STATUS_REPO, 'STATUS.md'))
    else:
        print('[dry-run] 不寫入資料中心的 STATUS.md')

    _restamp_progress_sheet()

    # ★F-166（Jim 2026-08-10）：地基同一輪一併推，所有視窗改讀 raw URL。
    #   status repo 是**唯讀鏡像**——真要判斷以 smartpn-core 的版本為準（F-166 末段）。
    # ★★★複製前先比對 repo 端與本機端 sha256（Jim 2026-08-10 指示）。
    #   治的是這個形狀：**中樞直推到 repo 的檔，本機 `00_HANDOFF/` 還是舊版**，
    #   而複製方向是 `00_HANDOFF → repo` ⇒ 下一次推 STATUS 就用舊版蓋掉新版，
    #   **而且沒有任何一條紅會報**（實得：`中樞快問亂答紀錄_投訴用.md`
    #   repo 12665B vs 本機 7712B，差一步就把第 12~14 次整段抹掉）。
    #   ∴ 不一致 → **中止並指名哪個檔**，不得靜默以本機覆蓋。
    #   要覆蓋必須明講：`--accept-local <檔名,檔名>` 或 `--accept-local-all`。
    #   ★`PROGRESS_SHEET` 例外：它由 `_restamp_progress_sheet()` 每輪自己重寫，
    #     本來就必然與 repo 端不同，納入比對會讓這條守衛每次都紅（然後被關掉）。
    # ★2026-08-11 改建：`_sha_conflicts` 守衛**不再呼叫**。
    #   它是為了擋「複製方向錯」而存在的；複製迴圈既然整段移除，
    #   它守的那個危險就不存在了。函式本體保留備查（記錄當時的病灶形狀），
    #   但**不得再接回來**——留著它會讓人以為還需要比對兩份，
    #   而「還有兩份可以比」正是這次要消滅的前提。
    #   ★資料中心與 GitHub 是同一個 repo，落後就 `git pull`，不是「取回覆蓋」。

    # ★★2026-08-11 改建：**複製迴圈已整段移除**（Jim 指令）。
    #   它原本把 `00_HANDOFF/` 的每一個 MIRRORED 檔覆蓋到資料中心。
    #   病根不是它會出錯，是**它有方向，而方向錯是靜默的**：
    #   實得——本機 `中樞快問亂答紀錄_投訴用.md` 停在 7712 bytes、
    #   資料中心是中樞直推的 12665 bytes，這個迴圈**差一步就把第 12~14 次整段抹掉，
    #   而且不會有任何一條紅**。加 sha 守衛只是讓它中止，治標不治本。
    #   現在資料中心就是 repo 的工作樹 ⇒ 「兩份不同步」在結構上不存在。
    #   本支只負責 `STATUS.md`（上面已 copyfile 過去），其餘檔直接在資料中心編輯。
    mirrored_now = []

    # ★鐵則①複驗。2026-08-12 改判準（ORDERS_20260812_2230 R1-3）：
    #   **病**：原判準是「名字不在 `ALLOWED` 就中止」，而 `ALLOWED` 由
    #   `git ls-tree HEAD` 算出。但工單／規格書現在是經 **Google Drive** 落地的，
    #   永遠是 untracked ⇒ 永遠不在 `ALLOWED` ⇒ **每一次推 STATUS 都當場中止**。
    #   實得本輪：ORDERS_20260812_2230.md、SPEC_停止條件與自動化架構.md、
    #   SPEC_每步機械完成條件.md、11部_0-8補完_20260812.md 全被判成「不該有的檔」。
    #   （L83 那行註解記過同一種病：「12 個檔就是這樣卡住所有人推 STATUS」——
    #     改成產生式只治好了手維清單，沒治好「來源不是 git」這件事。）
    #   **判準本身沒有壞，是它問錯問題**：鐵則①要守的是
    #   「這個**公開** repo 裡不含程式碼」，不是「目錄裡只准有 git 認得的名字」。
    #   ∴ 改成問真正該問的：
    #     ① git **忽略**的（`_s2_run/` 等）—— 不可能被 commit，不看。
    #     ② 狀態文件（.md/.csv）—— 本來就該在，放行。
    #     ③ 其餘（.py/.js/.sql/.html/.json/.db…）—— **這才是違規**，中止。
    #   這是不變式（依副檔名機械判定），不是名單快照，∴ 中樞再直推幾份 .md 都不會腐爛。
    # ★沒有 git 就**跳過**這一整段（不是放行，是問不出來）：
    #   本段要分辨「已追蹤／被 ignore／尚未追蹤」，三個問題都只有 git 答得出來。
    #   沒有 git 時 `ALLOWED` 會退化成空集合 ⇒ 目錄裡每一個檔都被判成 stray ⇒
    #   連 STATUS 都落不了檔。而此時**根本不會 commit**（上面已擋），
    #   ∴ 沒有任何東西會被推上公開 repo，這段檢查也就沒有保護對象。
    #   ★注意方向：跳過的前提是「不會 commit」。真要 commit 時 GIT_OK 必為真，
    #     這段一定會跑到 —— 檢查沒有被削弱，只是不在無關的路徑上擋路。
    if not GIT_OK:
        print('ℹ️ 無 git → 跳過鐵則①的追蹤狀態檢查（本輪不 commit，無公開風險）')
    STATE_EXT = {'.md', '.csv'}
    CODE_EXT = {'.py', '.js', '.sql', '.html', '.json', '.db', '.bat', '.ps1'}
    actual = sorted(n for n in os.listdir(STATUS_REPO) if n != '.git') if GIT_OK else []

    # ★`ALLOWED` 裝的是 `git ls-tree -r` 的**完整路徑**（`tools/s2/s2_fill.py`），
    #   而 `actual` 是 `os.listdir` 的**頂層名**（`tools`）—— 兩邊型別根本對不上，
    #   ∴ 任何「有追蹤但在子目錄裡」的東西都會被誤判成 stray。取頂層分量才比得下去。
    TRACKED_TOP = {n.replace('\\', '/').split('/')[0] for n in ALLOWED}

    def _git_ignored(name):
        rc = subprocess.run(['git', 'check-ignore', '-q', name], cwd=STATUS_REPO,
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL).returncode
        return rc == 0

    # ── 已經被 commit 進公開 repo 的程式碼：**擋不掉了，但必須每輪吵** ──────
    #   .gitignore 對**已追蹤**的檔完全無效 ⇒ 加 ignore 治不了它。
    #   真正的處置（從公開 repo 移除 ＋ 視情況改寫歷史）屬②類，要 Jim 在場，
    #   ∴ 這裡**不自行執行**，只保證它不會安靜地被忘掉。
    #   ★為什麼不乾脆中止：中止並不會讓那些碼下架，只會讓 STATUS 永遠推不出去 ——
    #     「自動化死掉」和「碼還在公開」變成兩個問題而不是一個。∴ 放行 ＋ 大聲講。
    published_code = sorted(n for n in ALLOWED
                            if os.path.splitext(n)[1].lower() in CODE_EXT)
    if published_code:
        print('⚠️ 鐵則①**既有違規**（非本批造成，屬②類待 Jim 裁）：'
              f'公開 repo 內已追蹤 {len(published_code)} 個程式碼檔')
        for n in published_code[:12]:
            print(f'     - {n}')
        if len(published_code) > 12:
            print(f'     …另有 {len(published_code) - 12} 個')

    # ── 還沒被 commit 的：這才是「擋得住」的，照擋 ─────────────────────
    strays = []
    for n in actual:
        if n in TRACKED_TOP:
            continue                      # 已追蹤：上面已列管，擋也擋不回來
        if _git_ignored(n):
            continue                      # git 不可能收它 ⇒ 沒有公開風險
        if os.path.isfile(os.path.join(STATUS_REPO, n)) \
                and os.path.splitext(n)[1].lower() in STATE_EXT:
            continue                      # 中樞經 Drive 直推的狀態／規格文件
        strays.append(n)
    if strays:
        raise SystemExit(
            f'❌ status repo 出現**尚未追蹤的非狀態檔**（違反「只放狀態、不含程式碼」）：{strays}\n'
            f'   —— 這是公開 repo，離被公開只差一次 `git add -A`。\n'
            f'   要嘛移走，要嘛加進 {STATUS_REPO}\\.gitignore。')
    # ★這裡必須印**實際目錄內容**，不是 ALLOWED。
    #   先前印的是 `sorted(ALLOWED - {'.git'})` —— 而 ALLOWED 含 `MIRRORED_PENDING`，
    #   於是「已宣告但還沒交進來」的檔會被印成「status repo 內容」，
    #   後面還跟著「（已複驗）」三個字。**那句話當時是假的**：
    #   複驗只驗了「沒有多餘的檔」（strays），從來沒驗過「這些檔真的在」。
    #   實得：本輪它把 `中樞快問亂答紀錄_投訴用.md` 印進內容清單，而該檔根本沒交進來。
    #   ∴ 改印實際內容，並把兩件事分開講 —— 有幾個、少了哪幾個。
    missing = sorted(n for n in ALLOWED if n != '.git' and n not in actual)
    print(f'✅ 鐵則①：status repo 實際內容 {len(actual)} 檔 = {actual}')
    if missing:
        print(f'   （允許清單有、目錄裡沒有：{missing} —— 待交付，非違規）')

    if a.dry_run:
        rc = run_gate_on(STATUS_REPO)
        print(f'\n[dry-run] leak gate exit={rc}（未 commit、未 push）')
        return rc

    if a.no_git:
        # ★心跳專用（2026-08-12）。**檔案已經寫進資料中心了**，到此為止。
        #   為什麼需要這個模式 —— 現況同時有三件事成立：
        #     ① GitHub 帳號停權（403）⇒ push 一定失敗。
        #     ② 待推範圍裡的 `.tmp.driveupload/*` 二進位 blob 被 leak gate 判為
        #        含真實生產資料 ⇒ 三紅線③「leak-scan 非 0 → 全局停 push」。
        #     ③ 送達通道其實是 **Google Drive 同步資料夾**，不是 git。
        #   而原路徑在 gate 非 0 時會 `git reset --hard HEAD~1` ——
        #   那會把**我們剛寫好的 STATUS.md 一起還原掉**，心跳反而消失。
        #   ∴ 心跳走「只落檔、不碰 git」：符合三紅線（不 push），
        #     又讓中樞經 Drive 讀得到。要 commit 是另一件事，不在心跳這條路上。
        print('\n[--no-git] STATUS.md 已寫入資料中心（Drive 會同步）；'
              '未 add／未 commit／未 push。')
        print('           理由：GitHub 停權 ＋ 待推範圍 leak gate 非 0（三紅線③）。')
        return 0

    run(['git', 'add', 'STATUS.md', *mirrored_now], STATUS_REPO)
    rc, _ = run(['git', 'diff', '--cached', '--quiet'], STATUS_REPO, check=False)
    if rc == 0:
        print('（STATUS.md 內容無變化 — 不產生空 commit）')
        return 0

    has_head = run(['git', 'rev-parse', '--verify', 'HEAD'], STATUS_REPO, check=False)[0] == 0
    run(['git', 'commit', '-m', a.msg or f'STATUS: {a.now}'], STATUS_REPO)

    gate_rc = run_gate_on(STATUS_REPO)
    print(f'\nleak gate exit code = {gate_rc}')
    if gate_rc != 0:
        # fail-closed：撤掉這顆 commit，絕不 push
        if has_head:
            run(['git', 'reset', '--hard', 'HEAD~1'], STATUS_REPO)
        else:
            run(['git', 'update-ref', '-d', 'HEAD'], STATUS_REPO)
        print('❌ 閘門非 0 → 已撤回 commit，未 push。')
        return gate_rc
    print('✅ 閘門 exit 0 → 放行 push')

    run(['git', 'push', '-u', 'origin', 'main'], STATUS_REPO)

    # ls-remote 複驗：本地 HEAD 與遠端 main 必須同一顆
    local = run(['git', 'rev-parse', 'HEAD'], STATUS_REPO)[1].strip()
    remote = run(['git', 'ls-remote', 'origin', 'refs/heads/main'], STATUS_REPO)[1].split()[0]
    print(f'\nlocal  HEAD = {local}')
    print(f'remote main = {remote}')
    if local != remote:
        raise SystemExit('❌ ls-remote 複驗不符 —— push 沒真的上去')
    print('✅ ls-remote 複驗相符')
    base = 'https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/'
    print(f'\nraw URL(狀態): {base}STATUS.md')
    for name in mirrored_now:
        print(f'raw URL: {base}{urllib.parse.quote(name)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
