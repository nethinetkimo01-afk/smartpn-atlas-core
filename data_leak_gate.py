# -*- coding: utf-8 -*-
"""
data_leak_gate.py — 真實生產資料外洩閘門（入規27，中樞裁決 2026-07-15；hub_ci 常設閘門15）。

★為什麼有這支：
  2026-07-15 發現 f9126aa / fa0906e 把 IE-VER 對帳報告（real_db_for_recon/*.md）commit 進 dev-iever。
  報告內含鞋型、ART 料號、標時、實際人數、工序明細＝客戶真實生產資料。
  當時 .gitignore 明文寫「DB 檔不進 git（報告 .md 要追蹤）」——**擋住了大檔，卻放行了真資料本身**。
  根因：防護對象抓錯，防的是「檔案大小/格式」，該防的是「資料是不是真的」。
  入規27：真實生產資料永不進 git，不論 repo 公開或私有；報告留本機靠檔案傳遞。

斷言（對「本次 push 會送出去的新 blob」）：
  L1 ART 料號樣式  2碼大寫英文＋4碼數字（真庫實測 140/140 皆為此形）
  L2 鞋型清單      執行時從本機真庫即時取出（**絕不寫死在本檔**，見下方鐵則）
  L3 路徑政策      real_db_for_recon/ 底下任何檔案都不得進入任何 commit
  L4 DB 副檔名      .db/.sqlite/.sqlite3 等資料庫檔一律絕對擋（不分新舊內容）

★L1 一律嚴格（形狀命中就紅），不因「這顆不在真庫裡」而放行：
  真庫只有本機這份，ME129/未來新料號不在裡面——「不在真庫」不等於「不是真料號」。
  代價：規格/程式碼**不得出現符合 ART 形狀的字串**，示例一律寫「2碼英文+4碼數字」。
  這代價是划算的：少寫一個假料號範例，換到「新料號也擋得住」。
  （本檔自己就是實例：docstring 原本寫了形狀範例 → 被自己的閘門擋下 → 改成文字敘述。）

★掃「範圍內所有 commit」，不是只掃 HEAD：
  HEAD 乾淨、但中間某顆 commit 有真資料 → push 上去歷史裡照樣有，git 永遠記得。
  f9126aa 正是這情形（後續 commit 沒動它，HEAD 也還在）。

★鐵則：鞋型清單不得寫死在本檔。
  寫死＝這支「防洩漏的閘門」自己把真鞋型 commit 進 git，變成洩漏源本身。
  一律執行時從真庫（gitignored，不在 repo 內）讀，讀完只存在記憶體。

★裁3（增量化，中樞裁決）——判紅口徑改為「本次真正新增/修改的內容」：
  背景：只要編輯一個「本來就含既有污染」的治理檔（例如 HUB_PROTOCOL.md 早已含某真名，
  且該行早在 origin/main、已公開），整個檔變成新 blob → 舊污染被算進本次 push → 誤擋。
  中樞裁定：閘門不得豁免任何檔類型（豁免＝閘門失效），但可以把「判紅範圍」從
  「整個新 blob」收斂成「這次真的新增/改動的那些行」。
  做法：對每個待 push 的新 blob，取它與 origin/main 上「同路徑檔案」的 unified diff，
  只在**新增行（+ 行，不含 +++ 標頭）**裡找命中：
    - 新增行裡命中 → 判紅擋 push（這是本次真正引入的）。
    - 只存在於未變動（context）行裡的命中 → 不擋，改列入「雜訊清單」
      （blob hash＋檔路徑＋命中類型＋次數，不印真名內容），標記「待消毒」。
    - 該檔在 origin/main 不存在（全新檔）→ 視為整檔皆新增，命中一律判紅（不留後門）。
  L3（real_db_for_recon/ 路徑）與 L4（DB 副檔名）不適用增量豁免——那是「檔案本身
  不該進 git」的政策，不分新舊內容，維持絕對擋。

fail-closed：讀不到真庫 → exit 2 擋 push（無法舉證乾淨 ≠ 乾淨）。

用法：
  python data_leak_gate.py                   掃「本地有、origin 沒有」的所有 commit（預設）
  python data_leak_gate.py <base>..<head>    掃指定範圍

退出碼語義：
  0   全綠（可能仍有「雜訊清單」既有命中待消毒，但不擋 push）
  1   本次新增/修改內容命中 L1/L2，或 L3/L4 命中 → 擋 push
  2   讀不到詞庫 / 詞庫落在工作區內（fail-closed，環境未備妥）
"""
import difflib
import io
import os
import re
import sys
import sqlite3
import subprocess
import zipfile              # ★PR-113②：OOXML 要拆開逐 part 掃，不得對二進位給綠燈

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.abspath(__file__))

# 真庫候選（皆為 gitignored / repo 外；只讀，不寫）。找到第一個能用的就用。
DB_CANDIDATES = [
    os.path.join(ROOT, 'real_db_for_recon', 'atlas.db'),
    os.path.join(ROOT, 'flask_backend', 'data', 'atlas.db'),
    os.path.join(ROOT, 'flask_backend', 'atlas.db'),
]

# ART 料號的「形狀」＝2碼大寫英文＋4碼數字（真庫實測 140/140 皆此形）。
# 形狀不是真資料本身，可以寫死；真料號清單則絕不寫死（見 load_shoe_vocab 的鐵則）。
#
# ★★2026-08-11 修正（Jim 批准）：原本寫 `\b[A-Z]{2}\d{4}\b`，**漏掉底線前綴的料號**。
#   `\b` 是「詞字元與非詞字元的交界」，而 `_` 在 regex 裡**算詞字元** ⇒
#   `_` 與後面那個字母之間根本沒有邊界，於是：
#       舊 ART_RE.findall('工序名_<2碼英文+4碼數字>')  →  []   ← 命中 0，閘門全綠
#       舊 ART_RE.findall('<2碼英文+4碼數字>')        →  抓得到
#   實得代價：公開 repo 上三個檔帶真 ART，其中**兩個是閘門完全看不見的**
#   （一個是「工序名_料號」，一個是「..._料號.xlsx」的檔名）。
#   ★本註解刻意**不寫出那兩個料號本身** —— 見本檔開頭第 20 行的鐵則：
#     「規格/程式碼不得出現符合 ART 形狀的字串，示例一律寫『2碼英文+4碼數字』」。
#     本次修正的第一版就是因為在這裡舉了真料號當例子而**被閘門自己擋下**（實得）。
#   改用明確的「前後不得是英數」lookaround —— 它**不依賴詞邊界的定義**，
#   底線、中文、標點相鄰時一律照樣命中。
#   ★這是**放寬偵測面、收緊判準**：能抓到的變多，放行條件一字未鬆。
#   紅向實證見 `_leakgate_redproof_art.py`：形狀行為用虛構 token 測，
#   Jim 指定的**真值**案例存 repo 外（`D:\smartpn-secrets\leakgate_redproof_cases.txt`）
#   由該檔 `test_06` 載入實跑 —— 與詞庫、基準庫同一個處置。
ART_RE = re.compile(r'(?<![A-Za-z0-9])[A-Z]{2}\d{4}(?![A-Za-z0-9])')

# 二進位/非文字類：不掃內容（截圖等），但仍受 L3 路徑政策管。
# ★中樞 2026-08-05 裁定 PR-113②：**不得對二進位檔給綠燈**。
#   修之前這裡是一張「看到副檔名就跳過」的清單，`.xlsx`／`.png` 都在裡面
#   —— 那才是真正的靜默放行點（比 classify_blob 裡的 `\x00` 判斷**更早**）。
#   實得：含真 ART 19,589／真鞋名 186 的 xlsx 進來，閘門判 4/4 ALL GREEN。
#
#   ★現在只剩「結構上不可能夾帶文字內容」的字型與位元碼還在跳過清單裡。
#     其餘一律送進 `classify_blob()`，由它決定：
#       OOXML → 拆開逐 part 掃；拆不開 → 紅
#       其他二進位 → 紅，除非在 `BINARY_ATTESTATION.md` 被具名為合成資料
#   ★`.db` 系列不放這裡：它們由 **L4 絕對擋**（下面另有分支），不是跳過。
SKIP_EXT = {'.pyc', '.woff', '.woff2', '.ttf', '.ico'}

# 鞋型清單的雜訊過濾：太短或太通用的 key 會誤傷正常程式碼。
MIN_SHOE_LEN = 5

R = []


def rec(name, ok, detail=''):
    R.append((name, ok))
    print(f'  {"✅" if ok else "❌"} {name}' + (f' — {detail}' if detail else ''), flush=True)


def git(*args):
    return subprocess.run(['git'] + list(args), cwd=ROOT, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE).stdout


VOCAB_ENV = 'ATLAS_LEAK_VOCAB'


def load_shoe_vocab():
    """讀詞庫檔（由 scripts/build_leak_vocab.py 從真庫唯讀抽出、放 repo 外）。
    回傳 (vocab, 路徑)；讀不到回 (None, path)、詞庫落在工作區內回 ('IN_WORKTREE', path) → fail-closed。
    ★真庫不再需要在場：閘門只依賴這個 repo 外的詞庫檔，真庫永不進工作區。"""
    path = os.environ.get(VOCAB_ENV)
    if not path or not os.path.isfile(path):
        return None, path
    # 詞庫檔本身含真實資料 → 一旦落在 git 工作區就是洩漏源，拒用。
    d = os.path.abspath(os.path.dirname(path))
    while True:
        if os.path.exists(os.path.join(d, '.git')):
            return 'IN_WORKTREE', path
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    try:
        with open(path, encoding='utf-8') as f:
            vocab = {ln.strip().upper() for ln in f if len(ln.strip()) >= MIN_SHOE_LEN}
    except OSError:
        return None, path
    return (vocab or None), path


# 資料庫檔副檔名：任何一個進本次 push ＝紅（整顆真庫或其片段最容易這樣外洩）。
DB_FILE_EXT = {'.db', '.sqlite', '.sqlite3', '.db-wal', '.db-shm'}


def staged_db_files(rng):
    """本次 push 會送出的新 blob 裡，副檔名屬 DB_FILE_EXT 的路徑清單。"""
    return [p for p, _ in new_objects(rng)
            if os.path.splitext(p)[1].lower() in DB_FILE_EXT]


def push_range():
    if len(sys.argv) > 1 and '..' in sys.argv[1]:
        return sys.argv[1]
    # 本地有、任何 remote 都沒有的 commit ＝ 這次 push 會送出去的東西
    return None


def commits_in_range(rng):
    if rng:
        out = git('rev-list', rng)
    else:
        out = git('rev-list', 'HEAD', '--not', '--remotes')
    return [l for l in out.decode('utf-8', 'replace').split() if l]


def new_objects(rng):
    """這次 push 會**真的送出去的新 blob**：(path, blob_sha)。

    語意＝「remote 還沒有的物件」，用 rev-list --objects ... --not --remotes 求差集。
    為什麼不是「每顆 commit 的整棵樹」：
      整棵樹掃會把 remote 早就有的舊 blob 也算成本次 push 的罪狀（見下方「既有污染」段），
      那會讓每一次 push 都紅、閘門變成永遠擋著的假警報，最後被人繞過。
    為什麼不是「只掃 HEAD」：
      HEAD 乾淨、中間某顆 commit 有真資料 → 那些 blob 仍是 remote 沒有的新物件，
      仍會被本函式抓到（f9126aa 的報告檔正是此例，已實測會紅）。
    """
    args = ['rev-list', '--objects']
    args += [rng] if rng else ['HEAD']
    args += ['--not', '--remotes']
    out = git(*args).decode('utf-8', 'replace')
    cand = []
    for line in out.splitlines():
        sha, _, path = line.partition(' ')
        path = path.strip().strip('"')
        if path:  # 沒 path 的是 commit 物件
            cand.append((path, sha))
    if not cand:
        return []
    # rev-list --objects 連 tree（目錄）也會列出來，會把目錄誤算成檔案 → 只留 blob
    probe = subprocess.run(['git', 'cat-file', '--batch-check'], cwd=ROOT,
                           input='\n'.join(s for _, s in cand).encode(),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    types = {}
    for line in probe.stdout.decode('utf-8', 'replace').splitlines():
        p = line.split()
        if len(p) >= 2:
            types[p[0]] = p[1]
    return [(p, s) for p, s in cand if types.get(s) == 'blob']


_BASE_REF = 'origin/main'


def origin_main_content(path):
    """回傳 origin/main 上這個路徑*目前*的內容（bytes）；該路徑在 origin/main 不存在回 None
    （＝全新檔，整檔內容都算本次新增）。"""
    p = subprocess.run(['git', 'cat-file', '-p', f'{_BASE_REF}:{path}'], cwd=ROOT,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode != 0:
        return None
    return p.stdout


def added_lines_text(old_text, new_text):
    """回傳 new_text 相對 old_text 的 unified diff「新增行」（+ 行，去掉 +++ 標頭與前綴的 +），
    逐行以 \\n 接回。這就是裁3定義的「本次真正新增/修改的內容」——閘門判紅只看這裡，
    未變動的 context 行（原樣保留、只是恰好同檔）不算數。"""
    old_lines = old_text.splitlines()
    new_lines = new_text.splitlines()
    diff = difflib.unified_diff(old_lines, new_lines, lineterm='')
    added = [line[1:] for line in diff if line.startswith('+') and not line.startswith('+++')]
    return '\n'.join(added)


OOXML_EXT = ('.xlsx', '.xlsm', '.xltx', '.docx', '.dotx', '.pptx', '.potx')

# 具名為「合成資料」的二進位白名單檔（受追蹤、進 repo、可被 review）
ATTEST_PATH = '00_HANDOFF/BINARY_ATTESTATION.md'
_ATTEST_CACHE = {}


def attested_synthetic(path):
    """該二進位路徑有沒有在 `BINARY_ATTESTATION.md` 裡被**具名**為合成資料。

    ★為什麼要有這個機制（PR-113② 的落地）：
      PNG 截圖是二進位，gate **看不到圖上畫了什麼**。
      本輪實得：歷史上 115 個 PNG 文字掃描全部 0 命中，
      但其中 `321/322/323_legacy_*`、`202~206_c_*` 是**跑在 129 真形狀複本上拍的**
      —— 畫面上就有真鞋名與真 ART，而**掃描器永遠看不到像素**。
      ∴ 「0 命中」對 PNG 而言**本來就不構成證據**（R6 的又一個實例）。
    ★所以白名單不是「gate 猜哪些安全」，是**人簽的字**：
      要把二進位放進 repo，就得在那份檔裡具名寫「這個路徑是合成資料」。
      沒寫 ＝ 紅。寫錯 ＝ 有署名可追（D-39 provenance）。
    """
    if not _ATTEST_CACHE:
        _ATTEST_CACHE['paths'] = set()
        try:
            with open(ATTEST_PATH, 'r', encoding='utf-8') as f:
                for ln in f:
                    ln = ln.strip()
                    # 具名格式：行首反引號包住路徑，例如  `00_HANDOFF/screenshots/I-A/01_x.png`
                    if ln.startswith('`') and ln.count('`') >= 2:
                        _ATTEST_CACHE['paths'].add(ln.split('`')[1].strip())
        except OSError:
            pass
    return path in _ATTEST_CACHE['paths']


def classify_blob(path, blob_sha, vocab):
    """把一個新 blob（本次 push 會送出去的物件）的命中拆成兩類（裁3 增量化核心）：

      new_hits      —— 只出現在「本次新增/修改的行」裡的命中 → 判紅擋 push。
      existing_hits —— 只出現在「未變動、原樣沿用 origin/main 的行」裡的命中
                        → 不擋，但列入雜訊清單（待消毒），不准悄悄過去。

    判法：拿 blob 內容與 origin/main 同路徑內容的 diff，新增行(+) 與整體內容分別掃描，
    「新增行掃到的次數」算新，「整體命中減去新增命中的餘數」算既有。
    origin/main 沒有這個路徑（全新檔）→ old_text 視為空字串，整檔都算新增行，
    命中一律判紅（新檔本身就是本次真正引入的，不留後門）。

    回傳 (new_hits, existing_hits)，皆為 [(類型, 次數)] 的清單。"""
    raw = git('cat-file', '-p', blob_sha)
    if not raw:
        return [], []

    # ══ 二進位處理（中樞 2026-08-05 裁定 PR-113②，本段依該裁定新增）═════════════
    #
    # ★修之前這裡是：`if b'\x00' in raw[:8000]: return [], []` —— **靜默給綠燈**。
    #   實得（2026-08-05）：把含 **真 ART 19,589 個／真鞋名 186 個** 的 xlsx commit 進來，
    #   本閘門判 **4/4 ALL GREEN**。那不是「這個檔安全」，是**閘門看不到它**。
    #   ★連中樞自己標榜「合成」的 `GOLDEN_DATASET.xlsx` 都含真鞋名 4 個、真 ART 8 個。
    #
    # 裁定原文：「偵測到 .xlsx/.docx/.pptx 等 OOXML 一律拆開 XML 逐 part 掃，
    #            **不得對二進位檔給綠燈**。改不了就【一律判紅】，禁止靜默放行。」
    #
    # ∴ 三條路，**沒有一條是靜默通過**：
    #   ① OOXML → 拆開逐 part 解成文字後，走**與文字檔完全相同**的判準
    #   ② OOXML 拆不開 → **判紅**（不是「就當它沒事」）
    #   ③ 其他二進位 → **判紅**，除非該路徑在 `BINARY_ATTESTATION.md` 裡
    #      被**明示具名**為合成資料。沒具名 ＝ 紅。**白名單是人簽的字，不是猜的**。
    if b'\x00' in raw[:8000]:
        low = path.lower()
        if low.endswith(OOXML_EXT):
            try:
                zf = zipfile.ZipFile(io.BytesIO(raw))
                parts = [zf.read(n) for n in zf.namelist()
                         if n.endswith('.xml') or n.endswith('.rels')]
                new_text = '\n'.join(p.decode('utf-8', 'replace') for p in parts)
            except Exception as e:
                # 拆不開就判紅：不知道裡面有什麼 ≠ 裡面沒東西
                return [('OOXML拆不開(%s)' % type(e).__name__, 1)], []
            # OOXML 沒有「未變動的 context 行」這種概念（整包是二進位）
            # → 整份內容一律算本次新增，命中即紅。不留後門。
            arts = len(ART_RE.findall(new_text))
            shoes = {s for s in vocab if s in new_text.upper()}
            hits = []
            if arts:
                hits.append(('ART料號', arts))
            if shoes:
                hits.append(('鞋型', len(shoes)))
            return hits, []
        if attested_synthetic(path):
            return [], []
        return [('二進位·未具名為合成資料', 1)], []
    # ══ 二進位處理結束 ════════════════════════════════════════════════════════

    if len(raw) > 8 * 1024 * 1024:
        # 超大文字檔：一樣不靜默放行
        return [('檔案過大未掃(>8MB)', 1)], []
    new_text = raw.decode('utf-8', 'replace')

    origin_raw = origin_main_content(path)
    old_text = origin_raw.decode('utf-8', 'replace') if origin_raw is not None else ''

    added_text = added_lines_text(old_text, new_text)

    art_added = len(ART_RE.findall(added_text))
    art_total = len(ART_RE.findall(new_text))
    art_existing = max(art_total - art_added, 0)

    shoes_added = {s for s in vocab if s in added_text.upper()}
    shoes_total = {s for s in vocab if s in new_text.upper()}
    shoes_existing = shoes_total - shoes_added

    new_hits, existing_hits = [], []
    if art_added:
        new_hits.append(('ART料號', art_added))
    if shoes_added:
        new_hits.append(('鞋型', len(shoes_added)))
    if art_existing:
        existing_hits.append(('ART料號', art_existing))
    if shoes_existing:
        existing_hits.append(('鞋型', len(shoes_existing)))
    return new_hits, existing_hits


def preexisting_leak(vocab):
    """既有污染（origin 早就有的）：不擋本次 push，但一定要講出來。
    擋不擋是中樞的決定（清 main 歷史＝改寫已 push 的分支），閘門的責任是不讓它悄悄過去。"""
    out = git('ls-tree', '-r', '--name-only', 'origin/main').decode('utf-8', 'replace')
    hit = []
    for path in out.splitlines():
        path = path.strip().strip('"')
        if not path or os.path.splitext(path)[1].lower() in SKIP_EXT:
            continue
        raw = git('cat-file', '-p', f'origin/main:{path}')
        if not raw or b'\x00' in raw[:8000] or len(raw) > 8 * 1024 * 1024:
            continue
        if scan_text(raw.decode('utf-8', 'replace'), vocab):
            hit.append(path)
    return hit


def scan_text(text, vocab):
    """回傳命中清單 [(類型, 樣本)]。樣本只印遮蔽後的形狀，不把真資料印進 CI log。"""
    hits = []
    arts = ART_RE.findall(text)
    if arts:
        hits.append(('ART料號', f'{len(arts)} 處（如 {arts[0][:2]}****）'))
    up = text.upper()
    shoes = [s for s in vocab if s in up]
    if shoes:
        hits.append(('鞋型', f'{len(shoes)} 個（如 {shoes[0][:3]}***）'))
    return hits


def _mask(v):
    """遮罩:前2後2、中間星號;長度 <=4 全星號。★不得印完整命中字串(報告會進資料中心)。"""
    return '*' * len(v) if len(v) <= 4 else v[:2] + '*' * (len(v) - 4) + v[-2:]


def hit_details(path, blob_sha, vocab):
    """只供輸出:列出『本次新增行』的命中位置 [(行號, 規則編號, 長度, 遮罩值)]。
    ★不改任何判準:規則仍是 ART_RE 與詞庫子字串,與 classify_blob 同一組;本函式不影響 pass/fail。"""
    raw = git('cat-file', '-p', blob_sha)
    if not raw or b'\x00' in raw[:8000]:
        return []
    new_text = raw.decode('utf-8', 'replace')
    o = origin_main_content(path)
    old_lines = set((o.decode('utf-8', 'replace') if o is not None else '').splitlines())
    out = []
    for i, ln in enumerate(new_text.splitlines(), 1):
        if ln in old_lines:
            continue
        for m in ART_RE.finditer(ln):
            out.append((i, 'L1-ART', len(m.group(0)), _mask(m.group(0))))
        up = ln.upper()
        for sv in vocab:
            if sv in up:
                out.append((i, 'L2-鞋型', len(sv), _mask(sv)))
    return out


def _history_main():
    print('=' * 68)
    print('data_leak_gate — 真實生產資料外洩閘門（入規27；hub_ci 閘門15）')
    print('=' * 68)

    vocab, path = load_shoe_vocab()
    if vocab == 'IN_WORKTREE':
        print(f'❌ 詞庫檔落在 git 工作區內 → 拒用（{path}）')
        print(f'   詞庫含真實資料，放進工作區就是洩漏源。請移到 repo 外再設 {VOCAB_ENV}。')
        return 2
    if not vocab:
        # fail-closed：沒有詞庫就無法比對鞋型 → 不准 push（真庫永不進工作區，改由詞庫檔舉證）
        print(f'❌ 讀不到詞庫檔（{VOCAB_ENV}={path or "未設"}）→ 擋 push')
        print('   先跑：python scripts/build_leak_vocab.py   （從真庫唯讀抽詞、輸出到 repo 外）')
        print('   入規27 fail-closed：無法舉證「不含真實資料」≠「不含真實資料」')
        return 2
    print(f'鞋型/敏感詞來源（repo 外詞庫檔）：{path}')
    print(f'敏感詞 key：{len(vocab)} 個（只在記憶體，不印出內容）')

    rng = push_range()
    shas = commits_in_range(rng)
    if not shas:
        print('\n（push 範圍內沒有 commit — 沒東西要送）')
        rec('L0 push 範圍可判定', True, '範圍為空')
        print('\n  data_leak_gate: 1/1 → ✅ ALL GREEN')
        return 0
    print(f'待 push commit：{len(shas)} 顆 → {", ".join(s[:7] for s in shas)}')
    print()

    objs = new_objects(rng)
    print(f'本次 push 送出的新 blob：{len(objs)} 個（remote 已有的舊物件不算本次罪狀，另見文末）')
    print()

    # ★裁3：判紅口徑收斂成「本次真正新增/修改的內容」——見 classify_blob docstring。
    # 除錯逃生門（僅供紅向實證用，正式路徑絕不可設）：DISABLE_INCREMENTAL=1 時退回舊行為
    # （整個新 blob 都算，既有污染也判紅），用來證明「增量邏輯真的在生效」而非調成永遠綠燈。
    incremental = os.environ.get('DISABLE_INCREMENTAL') != '1'

    bad_path, bad_content, noise_list = [], [], []
    for path, blob in objs:
        if 'real_db_for_recon' in path.replace('\\', '/'):
            bad_path.append(path)
            continue
        if os.path.splitext(path)[1].lower() in SKIP_EXT:
            continue
        if os.path.splitext(path)[1].lower() in DB_FILE_EXT:
            continue  # L4 另外絕對擋，不重複掃內容

        if incremental:
            new_hits, existing_hits = classify_blob(path, blob, vocab)
        else:
            raw = git('cat-file', '-p', blob)
            if not raw or b'\x00' in raw[:8000] or len(raw) > 8 * 1024 * 1024:
                continue
            up = raw.decode('utf-8', 'replace')
            arts = ART_RE.findall(up)
            shoes = [s for s in vocab if s in up.upper()]
            new_hits = ([('ART料號', len(arts))] if arts else []) + \
                       ([('鞋型', len(shoes))] if shoes else [])
            existing_hits = []

        if new_hits:
            bad_content.append((path, blob, new_hits))
        if existing_hits:
            noise_list.append((path, blob, existing_hits))

    rec('L3 無 real_db_for_recon/ 檔案進入任何待 push commit', not bad_path,
        '' if not bad_path else f'{len(bad_path)} 個檔案')
    for p in bad_path[:10]:
        print(f'       {p}')

    db_files = [p for p, _ in objs if os.path.splitext(p)[1].lower() in DB_FILE_EXT]
    rec('L4 無 .db/.sqlite/.sqlite3 資料庫檔進入本次 push', not db_files,
        '' if not db_files else f'{len(db_files)} 個 DB 檔')
    for p in db_files[:10]:
        print(f'       {p}')

    art_bad = [b for b in bad_content if any(h[0] == 'ART料號' for h in b[2])]
    shoe_bad = [b for b in bad_content if any(h[0] == '鞋型' for h in b[2])]
    rec('L1 無新增 ART 料號樣式（2碼英文+4碼數字，僅計本次新增/修改內容）', not art_bad,
        '' if not art_bad else f'{len(art_bad)} 個新 blob')
    rec('L2 無新增真庫鞋型名稱（僅計本次新增/修改內容）', not shoe_bad,
        '' if not shoe_bad else f'{len(shoe_bad)} 個新 blob')

    # ★L5（中樞 2026-08-05 裁定 PR-113②）：**掃不動的東西不准悄悄過去**。
    #   ★本輪實得的教訓就在這裡：`classify_blob` 已經正確回報
    #     「二進位·未具名為合成資料」，`bad_content` 也收到了、畫面也印出來了 ——
    #     但 L1/L2 只數 `ART料號` 與 `鞋型` 兩種命中，
    #     於是 **偵測到了卻照樣判 ALL GREEN**。
    #   「有印出來」不等於「有擋下來」（同型於 R6：綠燈不等於證據）。
    UNSCANNABLE = ('二進位·未具名為合成資料', 'OOXML拆不開', '檔案過大未掃')
    bin_bad = [b for b in bad_content
               if any(h[0].startswith(UNSCANNABLE) for h in b[2])]
    bin_bad_list = bin_bad
    rec('L5 無「掃不動又沒具名」的檔進入本次 push（OOXML 拆開掃／其餘需具名切結）',
        not bin_bad,
        '' if not bin_bad else f'{len(bin_bad)} 個新 blob（見上；具名寫進 {ATTEST_PATH}）')
    for path, blob, hits in bad_content[:10]:
        print(f'       {path} (blob={blob[:12]}) — ' + '；'.join(f'{t}:{c}' for t, c in hits))
    # 輸出補強(只改輸出,不改判準):L1/L2 命中全部列出,逐行印 檔名/行號/規則/長度/遮罩值(不印完整命中字串)
    print('  ── L1/L2 命中明細(遮罩) ──')
    for path, blob, hits in bad_content:
        if not any(h[0] in ('ART料號', '鞋型') for h in hits):
            continue
        print(f'     {path} (blob={blob[:12]})')
        for ln_no, rule, n_len, masked in hit_details(path, blob, vocab)[:60]:
            print(f'         行{ln_no} 規則={rule} 長度={n_len} 遮罩值={masked}')
    print('  ── L5 全部路徑(blob) ──')
    for path, blob, hits in bin_bad_list:
        print(f'     {path} (blob={blob[:12]})')

    # ── 雜訊清單：本次 push 的檔案裡，命中只出現在未變動（沿用 origin/main）的行 ──
    # 不擋 push，但不准悄悄過去——每條釘 blob hash + 檔路徑 + 類型 + 次數，不印真名內容。
    if noise_list:
        print()
        print(f'  ⚠️ 雜訊清單（既有內容，非本次新增/修改，不擋 push，待消毒）：{len(noise_list)} 條')
        for path, blob, hits in noise_list[:20]:
            detail = '；'.join(f'{t}:{c}' for t, c in hits)
            print(f'       blob={blob[:12]} path={path} — {detail}')
        print('     消毒後（該樣式從 origin/main 該檔消失）此條下次執行自動歸零。')

    # ── 既有污染：不擋本次 push，但不准悄悄過去 ──────────────────────────────
    if '--skip-preexisting' not in sys.argv:
        pre = preexisting_leak(vocab)
        if pre:
            print()
            print('  ⚠️ 既有污染（origin/main 早就有，非本次 push 造成，本閘門不擋）：')
            print(f'     {len(pre)} 個已 push 的檔案含真實生產資料樣式，例如：')
            for p in pre[:8]:
                print(f'       {p}')
            print('     ＝入規27 在本批之前就已被違反，且**已經在 GitHub 上**。')
            print('     清除需改寫已 push 的 main 歷史 → 屬中樞決定，非閘門/開發者可自行處置。')

    npass = sum(1 for _, ok in R if ok)
    allgreen = npass == len(R) and len(R) >= 3
    print('\n' + '=' * 68)
    print(f'  掃過 {len(objs)} 個新 blob（push 範圍 {len(shas)} 顆 commit）'
          f'；雜訊清單（既有、待消毒）{len(noise_list)} 條')
    print(f'  data_leak_gate: {npass}/{len(R)} → '
          f'{"✅ ALL GREEN" if allgreen else "❌ 歷史層有紅（照報不照擋；見 LEAK_HISTORY_NOTICE.md）"}')
    if not allgreen:
        print('  處置：歷史不改寫、不推送(LEAK_HISTORY_NOTICE.md)；日後對外交付只能 git archive HEAD 另開新 repo。')
    elif noise_list:
        print('  放行，但雜訊清單非空 → 待消毒（清除既有樣式後下次執行自動歸零，不阻塞本次 push）。')
    print('=' * 68)
    return 0 if allgreen else 1


THIS_R = []


def _this_rec(name, ok, detail=''):
    THIS_R.append((name, ok))
    print(f'  {"✅" if ok else "❌"} {name}' + (f' — {detail}' if detail else ''), flush=True)


def staged_entries():
    """本次 commit 要新增/修改的 blob(index 內相對 HEAD 的 A/C/M/R,不含刪除)。回傳 [(path, blob_sha)]。"""
    out = git('diff', '--cached', '--name-only', '--diff-filter=ACMR', '-z')
    paths = [x for x in out.decode('utf-8', 'replace').split('\x00') if x]
    res = []
    for pth in paths:
        ls = git('ls-files', '-s', '--', pth).decode('utf-8', 'replace').split('\n')[0].split()
        if len(ls) >= 2:
            res.append((pth, ls[1]))
    return res


def this_layer(vocab):
    """本次層:本次 commit 要新增/修改的 blob(staged)。一律擋。判準與歷史層同一組(classify_blob / L3 / L4),
    只是『新增行』的比對基準改成 HEAD(本次變更相對上一個 commit)。"""
    global _BASE_REF
    _BASE_REF = 'HEAD'
    try:
        ents = staged_entries()
        print(f'[本次層] 本次 commit 要新增/修改的 blob：{len(ents)} 個')
        bad_path, db_files, bad = [], [], []
        for pth, blob in ents:
            ext = os.path.splitext(pth)[1].lower()
            if 'real_db_for_recon' in pth.replace('\\', '/'):
                bad_path.append(pth); continue
            if ext in DB_FILE_EXT:
                db_files.append(pth); continue
            if ext in SKIP_EXT:
                continue
            nh, _ = classify_blob(pth, blob, vocab)
            if nh:
                bad.append((pth, blob, nh))
        _this_rec('T-L3 本次無 real_db_for_recon/ 檔案', not bad_path, '' if not bad_path else f'{len(bad_path)} 個')
        _this_rec('T-L4 本次無 .db/.sqlite 資料庫檔', not db_files, '' if not db_files else f'{len(db_files)} 個')
        art = [b for b in bad if any(h[0] == 'ART料號' for h in b[2])]
        shoe = [b for b in bad if any(h[0] == '鞋型' for h in b[2])]
        unsc = [b for b in bad if any(h[0].startswith(('二進位·未具名為合成資料', 'OOXML拆不開', '檔案過大未掃')) for h in b[2])]
        _this_rec('T-L1 本次無 ART 料號樣式', not art, '' if not art else f'{len(art)} 個 blob')
        _this_rec('T-L2 本次無真庫鞋型名', not shoe, '' if not shoe else f'{len(shoe)} 個 blob')
        _this_rec('T-L5 本次無掃不動又沒具名的二進位', not unsc, '' if not unsc else f'{len(unsc)} 個 blob')
        for pth, blob, hits in bad:
            print(f'       {pth} (blob={blob[:12]}) — ' + '；'.join(f'{t}:{c}' for t, c in hits))
            for ln_no, rule, n_len, masked in hit_details(pth, blob, vocab)[:40]:
                print(f'         行{ln_no} 規則={rule} 長度={n_len} 遮罩值={masked}')
        for pth in bad_path + db_files:
            print(f'       {pth}')
    finally:
        _BASE_REF = 'origin/main'
    return all(ok for _, ok in THIS_R)


def main():
    print('=' * 68)
    print('data_leak_gate — 三層：推送層(無條件擋) / 本次層(一律擋) / 歷史層(照報不照擋)')
    print('=' * 68)
    # ── 推送層:任何 push 動作無條件擋(本 repo 不得推送,與紅綠無關)──
    if '--push' in sys.argv or (len(sys.argv) > 1 and '..' in sys.argv[1]):
        print('❌ [推送層] 本 repo 永久不得推送任何遠端(LEAK_HISTORY_NOTICE.md)。無條件擋，exit 1。')
        return 1
    vocab, path = load_shoe_vocab()
    if vocab == 'IN_WORKTREE':
        print(f'❌ 詞庫檔落在 git 工作區內 → 拒用（{path}）')
        return 2
    if not vocab:
        print(f'❌ 讀不到詞庫檔（{VOCAB_ENV}={path or "未設"}）→ fail-closed')
        return 2
    if '--selftest' in sys.argv:
        return selftest()
    ok_this = this_layer(vocab)
    print(f'[本次層] {"✅ 0 命中，可 commit" if ok_this else "❌ 有命中 → 一律擋，不得 commit，exit 1"}')
    if '--this-only' not in sys.argv:
        print()
        print('[歷史層] 本次變更之前已存在的 commit —— 照報不照擋（見 LEAK_HISTORY_NOTICE.md）')
        global R
        R = []
        try:
            _history_main()
        except Exception as e:
            print(f'[歷史層] 掃描例外 {type(e).__name__}: {e}（歷史層不影響 exit code）')
    else:
        print('[歷史層] 略過(--this-only)')
    return 0 if ok_this else 1


def selftest():
    """自證:塞一個假料號(2 大寫+4 數字)進本次變更(staged),本次層必須 exit 1;移除後必須回 0。"""
    fn = '_gate_selftest_tmp.txt'
    fp = os.path.join(ROOT, fn)
    rc_bad = rc_good = None
    try:
        with open(fp, 'w', encoding='utf-8') as f:
            f.write('selftest 假料號 ' + 'AB' + '1234' + chr(10))
        git('add', '-f', '--', fn)
        rc_bad = subprocess.run([sys.executable, os.path.abspath(__file__), '--this-only'], cwd=ROOT,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT).returncode
    finally:
        subprocess.run(['git', 'rm', '--cached', '-q', '-f', '--', fn], cwd=ROOT)
        if os.path.exists(fp):
            os.remove(fp)
    rc_good = subprocess.run([sys.executable, os.path.abspath(__file__), '--this-only'], cwd=ROOT,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT).returncode
    print(f'自證:塞入假料號 → exit {rc_bad}(期望 1)；移除後 → exit {rc_good}(期望 0 或本批其他命中)')
    return 0 if rc_bad == 1 else 1


if __name__ == '__main__':
    sys.exit(main())
