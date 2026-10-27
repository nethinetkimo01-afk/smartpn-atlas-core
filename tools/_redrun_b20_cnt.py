"""第 20 批:每一個 HTTP 破壞案的原句在 HEAD 產品檔裡出現幾次(要恰好 1)。只讀。"""
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import redrun_b20_http as B             # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for k, (rel, a, b) in B.CASES.items():
    s = io.open(os.path.join(ROOT, rel), encoding='utf-8', newline='').read().replace('\r\n', '\n')
    print(k, rel, s.count(a))
