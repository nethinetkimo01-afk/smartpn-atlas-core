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
STATUS_REPO = r'D:\smartpn-status'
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
MIRRORED = (
    # 【入口】★新視窗第一個讀的就是它；任何新檔上架必須同輪在它裡面加一行
    'INDEX.md',
    # 【IE】
    '00_FOUNDATION_LOCK.md', 'IE_標準格式.csv', 'QUEUE_48H.md',
    'IE_開發流程_JIM定版.md', 'PENDING_RULINGS.md', 'CURRENT_STATE.md',
    # 【編制表】
    'BIANZHI_BLOCKS.md',        # 14 區塊結構（Jim 定，主）
    'BIANZHI_SPEC.csv',         # 規格 75 欄
    'BIANZHI_GAP.csv',          # 差異表
    'BIANZHI_GAP_RULING.csv',   # 19 條預裁
    'BIANZHI_TEST_SCENARIO.md',  # 七幕期望值
    'SHARED_SPEC.md',           # IE×編制表共用（233／EOLR／MP／PPH／標時三套算法）
    'BIANZHI_開發流程.md',       # 十三步（八步＋五補＋A~H 系統面）
    # 【共用字典】
    '欄位字典.csv',              # 46 個相異欄位：中/系統名、性質、型別、值域、公式、用在哪
    # 【任務列表】
    'IE_任務列表.md',            # A 現行隊列 / B 出包前必補 / C 上線後補 / D 中樞的活
    'IE_進度總表.md',            # 一頁看完整條線（★會腐爛，來源戳由本支同輪重寫）
    # 【對帳基準】D-2 前置（Jim 2026-08-10）：中樞算對帳基準要讀的兩份。
    #   ★推之前逐檔預掃（詞庫 279 key）：**鞋型詞 0 命中、ART 形狀 0 命中** ⇒ 不需代號化
    #     （代號化本來就做了，只是資料格裡沒有鞋名／ART —— 那些只在真檔表頭列）。
    #     判生死的仍是 `data_leak_gate.py` 的 exit code，預掃只是先知道要不要代號化。
    #   ★兩份可由 `tools/ie_baseline_{extract,anchor}.py` 從真檔重跑產生，
    #     sha256 逐位元相同 ⇒ 鏡像上去的是可重現的基準，不是一次性快照。
    'IE_對帳基準_原始值.csv',      # 檔4：11 分區 / 358 道 / 1351 資料格（數值一格未改）
    'IE_對帳基準_彙總錨點.csv',
    # 【任務A 看板 + 錯誤紀錄】2026-08-10 已落地
    'DC_任務列表.md',            # 任務A（資料中心）的任務列表（F-183）
    '中樞快問亂答紀錄_投訴用.md',  # ★append-only：禁改、禁刪、禁軟化；沿用編號往下寫
    'B-4_書面測試計畫.md',       # Q8 的範圍判準（要驗／不驗／BLOCKED）
    'GATES.json',                # F-114 階段閘門：走到哪一階、有沒有跳階    # 段合計＋SUM.C2B／SUM_Stock 實得＋公式原文與自檢
    # 【中樞直推、本輪補登記】Jim 2026-08-10。這四份**已經在 repo 上**（中樞直推），
    #   但 MIRRORED 與 INDEX 都沒登記 —— 那等於「檔在架上卻沒人知道」，
    #   而 `test_index_matches_mirrored` 比對的是這兩邊，漏登記兩邊都看不出來。
    #   ★本輪同時把 repo 上的版本取回 `00_HANDOFF/` 當推送來源；不取回的話，
    #     下一次推送會用本機的舊版（或缺檔）去蓋掉 repo 上的新版。
    '3-1_版面規格.md',           # F-114 階段 3-1
    '1-2_三角色動線.md',         # F-114 階段 1-2
    'IE_規格書_初稿.md',         # F-114 階段 1-1
    'D-2_IE對帳基準.md',         # D-2 對帳基準本文（原列 MIRRORED_PENDING，已到檔）
    '2-1_模擬資料集.csv',        # 中樞直推（F-114 階段 2-1）
    '2-2_期望值與判準.md',       # 中樞直推（F-114 階段 2-2）
    # ★同一批：中樞在本輪推送進行中又直推三份，`ALLOWED` 當場中止（實得，本輪撞到）。
    #   照 Jim 同一條規則補登記；不登記的話**任何人都推不了 STATUS**。
    '1-3_衝擊面.md',             # 中樞直推（F-114 階段 1-3）
    'B-2_權限矩陣.md',           # 中樞直推
    '長跑前置確認.md',            # 中樞直推
    # 【Q7 六份真檔逐格填入】Jim 2026-08-10 指示上架。四份互相支撐，缺一份就看不出
    #   「那一格為什麼是這個判定」：清單給列與性質、對照給逐格判定、兩份落單清單
    #   給「兩邊各自多出什麼」。★真值已過 Masker（鞋名／ART 代號化，數值一格不改）。
    'IE_系統欄位清單.csv',       # 189 列 / 21 分區：分頁|分區|欄位|性質|型別|公式原文|來源參照
    'IE_真檔填入對照.csv',       # 4326 列 × 六份判定（值／OK／DIFF／FAIL／EMPTY／IN／NOT-IN／未查）
    'IE_缺欄清單.csv',           # 真檔有、系統沒有（22 筆）
    'IE_系統多出清單.csv',       # 系統有、六份都沒資料（89 筆）
    'IE_電腦針車九欄_多數決.csv',  # 九欄各在幾份出現（機械數）＋真檔公式原文
    # 【中樞直推第三批】Jim 2026-08-10 指示補登記。★取檔方式＝**raw URL 抓下來放進
    #   `00_HANDOFF/`**，不是拿本機舊版去蓋 repo（方向錯了就是靜默回滾，見下方 sha 守衛）。
    'SIM_完整IE表.csv',          # 模擬 IE 表 63 道（不含真鞋名／真 ART）
    'SIM_分區小計期望.csv',        # 各分區小計期望值
    'SIM_輸入判準.md',           # 輸入流程與第三節 12 條斷言
    'IE_差異表_真檔vs系統.csv',    # 真檔 vs 系統差異表
    'IE_規格書_v2.md',           # 規格書 v2
)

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
FIELDS = ['更新時間', '現在在跑', '進度', '上一項實得', '⛔紅燈', '下一項', '待裁事項']


def run(args, cwd, check=True):
    p = subprocess.run(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = p.stdout.decode('utf-8', 'replace').rstrip()
    if out:
        print(out)
    if check and p.returncode != 0:
        raise SystemExit(f'❌ 指令失敗（rc={p.returncode}）：{" ".join(args)}')
    return p.returncode, out


def build_status(vals):
    """七行，一行一欄，不多不少。"""
    lines = [f'{k}: {vals[k]}' for k in FIELDS]
    assert len(lines) == 7, f'必須七行，實得 {len(lines)}'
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
    ap.add_argument('--msg', default=None, help='commit message，預設用「現在在跑」')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()

    if not os.path.isdir(os.path.join(STATUS_REPO, '.git')):
        raise SystemExit(f'❌ 找不到 status repo：{STATUS_REPO}')

    now = datetime.now().astimezone()
    vals = {
        '更新時間': now.strftime('%Y-%m-%d %H:%M:%S %z') + '（UTC+07 Hanoi，本機時區實得）',
        '現在在跑': a.now,
        '進度': a.progress,
        '上一項實得': a.last,
        '⛔紅燈': a.red,
        '下一項': a.nxt,
        '待裁事項': a.pending,
    }
    text = build_status(vals)

    os.makedirs(os.path.dirname(STATUS_IN_WORK), exist_ok=True)
    with open(STATUS_IN_WORK, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    print(f'✅ 已產 {STATUS_IN_WORK}（{len(text.splitlines())} 行）')
    print('-' * 68)
    print(text.rstrip())
    print('-' * 68)

    shutil.copyfile(STATUS_IN_WORK, os.path.join(STATUS_REPO, 'STATUS.md'))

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
    conflicts = _sha_conflicts(a)
    if conflicts:
        print('\n❌ repo 端與本機端不一致 —— 中止，不以本機覆蓋：')
        for name, lsha, rsha, lb, rb, prefix in conflicts:
            print('   %s' % name)
            print('       本機 %s (%d B)  repo %s (%d B)' % (lsha[:12], lb, rsha[:12], rb))
            print('       本機是 repo 的嚴格前綴（＝repo 較新，append-only）：%s' % prefix)
        print('\n   處置：① repo 較新 → 先把 repo 版取回 00_HANDOFF/ 再推')
        print('         ② 確定要用本機版覆蓋 → 加 --accept-local %s'
              % ','.join(c[0] for c in conflicts))
        raise SystemExit('❌ 因 sha256 不一致而中止（%d 檔）' % len(conflicts))

    mirrored_now = list(MIRRORED)
    still_missing = []
    for name in MIRRORED + MIRRORED_PENDING:
        src = os.path.join(WORK_ROOT, '00_HANDOFF', name)
        if name in MIRRORED_PENDING and not os.path.isfile(src):
            still_missing.append(name)
            continue
        shutil.copyfile(src, os.path.join(STATUS_REPO, name))
        if name not in mirrored_now:
            mirrored_now.append(name)        # 已交付 → 這一輪就納入
    if still_missing:
        print(f'⚠️ 已宣告但尚未交進來，本輪未鏡像：{still_missing}')

    # ★鐵則①複驗：status repo 只准有這兩個檔（＋.git）。仍是「只放狀態與地基，不含程式碼」。
    actual = sorted(n for n in os.listdir(STATUS_REPO) if n != '.git')
    strays = [n for n in actual if n not in ALLOWED]
    if strays:
        raise SystemExit(f'❌ status repo 出現不該有的檔（違反「只放狀態」）：{strays}')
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
