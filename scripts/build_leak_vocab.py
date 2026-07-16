#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_leak_vocab.py — 從真庫「唯讀」抽敏感詞，產出 data_leak_gate 用的詞庫（入規27）。

★為什麼要有這支：
  舊版 data_leak_gate 直接在工作區裡找 atlas.db 當詞庫來源（DB_CANDIDATES 都在 repo 內），
  等於要求「真庫必須放進工作區」才驗得了 —— 為了證明沒外洩，先把真庫搬到最容易外洩的地方。
  改法：真庫永不進工作區。這支只用 sqlite URI 唯讀模式開真庫（零寫入、零複製），
  抽出敏感詞後寫到 **repo 外**的詞庫檔；閘門只讀那個檔，不需要真庫在場。

鐵則：
  1. 真庫只讀不寫：file:<path>?mode=ro + PRAGMA query_only=ON，不複製整檔。
  2. 詞庫輸出檔**不得落在任何 git 工作區**（本檔會往上找 .git，找到就拒寫）。
  3. 只印統計數字，絕不把抽出的詞印到 stdout / CI log。

用法：
  python scripts/build_leak_vocab.py                      # 用預設真庫候選 + 預設輸出
  python scripts/build_leak_vocab.py --db <真庫路徑> --out <詞庫路徑>
  環境變數：ATLAS_REAL_DB（真庫）、ATLAS_LEAK_VOCAB（詞庫輸出，閘門也讀同一個）
"""
import argparse
import io
import os
import re
import sqlite3
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

# 真庫候選：一律 repo 外。第一個存在的就用。
DB_CANDIDATES = [
    r'D:\smartpn-data\atlas.db',
    r'D:\smartpn-atlas-core\flask_backend\data\atlas.db',
]
DEFAULT_OUT = r'D:\smartpn-secrets\leak_vocab.txt'

# 「敏感詞」＝客戶名/品牌/型體…這類人可辨識的名稱欄位。
# 用欄位名探索（PRAGMA），不寫死表名 —— schema 長出新表也自動涵蓋。
# 註：ART 料號不放這裡，它由閘門的 L1「形狀」規則管（新料號也擋得住）。
SENSITIVE_COLS = {
    'model_name', 'model', 'factory', 'brand', 'customer', 'customer_name',
    'client', 'client_name', 'vendor', 'supplier',
}
MIN_LEN = 5     # 太短/太通用的詞會誤傷正常程式碼


def in_git_worktree(path):
    """往上找 .git —— 詞庫檔一旦落在 git 工作區，這支就從防洩漏變成洩漏源。"""
    d = os.path.abspath(os.path.dirname(path))
    while True:
        if os.path.exists(os.path.join(d, '.git')):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def normalize(v):
    """與 gate/ie_ver_recon 同法：去掉 'Target Output…' 尾巴 + 收斂空白 + 轉大寫。"""
    key = re.split(r'Target\s*Output', str(v), flags=re.I)[0]
    return re.sub(r'\s+', ' ', key).strip().upper()


def extract(db_path):
    """唯讀開真庫，回傳 (vocab set, 掃到的 欄位數)。全程不寫入、不複製。"""
    uri = 'file:' + db_path.replace('\\', '/') + '?mode=ro'
    conn = sqlite3.connect(uri, uri=True)
    try:
        conn.execute('PRAGMA query_only=ON')   # 連寫的可能性都關掉
        tables = [r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        vocab, scanned = set(), 0
        for t in tables:
            try:
                cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{t}")')]
            except sqlite3.Error:
                continue
            for c in cols:
                if c.lower() not in SENSITIVE_COLS:
                    continue
                scanned += 1
                try:
                    rows = conn.execute(f'SELECT DISTINCT "{c}" FROM "{t}" WHERE "{c}" IS NOT NULL')
                except sqlite3.Error:
                    continue
                for (v,) in rows:
                    key = normalize(v)
                    if len(key) >= MIN_LEN:
                        vocab.add(key)
        return vocab, scanned
    finally:
        conn.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=os.environ.get('ATLAS_REAL_DB'))
    ap.add_argument('--out', default=os.environ.get('ATLAS_LEAK_VOCAB') or DEFAULT_OUT)
    a = ap.parse_args()

    db = a.db
    if not db:
        db = next((p for p in DB_CANDIDATES if os.path.isfile(p)), None)
    if not db or not os.path.isfile(db):
        print('❌ 找不到真庫。用 --db 指定，或設 ATLAS_REAL_DB。')
        print('   候選：' + ' / '.join(DB_CANDIDATES))
        return 2

    wt = in_git_worktree(a.out)
    if wt:
        print(f'❌ 詞庫輸出路徑落在 git 工作區內（{wt}）→ 拒絕寫入。')
        print(f'   路徑：{a.out}')
        print('   入規27：真實生產資料永不進 git。請改指到 repo 外，例如 ' + DEFAULT_OUT)
        return 2

    vocab, scanned = extract(db)
    if not vocab:
        print(f'❌ 從真庫抽不到任何敏感詞（掃了 {scanned} 個欄位）→ 不產生空詞庫。')
        print('   空詞庫會讓閘門「看起來綠」但其實什麼都沒比對到。')
        return 2

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, 'w', encoding='utf-8') as f:
        f.write('\n'.join(sorted(vocab)) + '\n')

    # 只印統計，不印內容
    print('=' * 60)
    print('build_leak_vocab — 真庫唯讀抽詞（零寫入、零複製）')
    print('=' * 60)
    print(f'  真庫（唯讀 mode=ro）：{db}')
    print(f'  掃過敏感欄位：{scanned} 個')
    print(f'  產出敏感詞：{len(vocab)} 個（內容不印出）')
    print(f'  詞庫輸出（repo 外）：{a.out}')
    print(f'  提醒：詞庫檔含真實資料，永不進 git、不得複製進任何工作區。')
    print('=' * 60)
    return 0


if __name__ == '__main__':
    sys.exit(main())
