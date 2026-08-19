# -*- coding: utf-8 -*-
"""C-707 · repo 根目錄的 conftest —— ★只做一件事:不讓 pytest 去 import 根目錄那 62 支腳本。

★`pytest.ini` 的 `testpaths` 只在【不帶路徑】時生效;
  ★而有人會打 `python -m pytest .`(帶一個點)—— 那時 testpaths 被覆蓋,
  pytest 會回頭把根目錄那 62 個 `test_*.py` 全部 import。

★那 62 支是 standalone 腳本(C-706 實得:頂層 def test* / class Test* = 0),
  ★它們頂層有 sys.stdout.reconfigure 8 次 + io.TextIOWrapper(sys.stdout…) 25 次
  ⇒ ★★會把 pytest 的 capture 換掉,害收工時噴
     `ValueError: I/O operation on closed file`,★★並把 collection error 的明細整段吃掉。

★★∴ 這裡把【本目錄底下】的 test_*.py 排除在收集之外。
  ★只影響 repo 根目錄這一層,★不影響 flask_backend/tests/。
  ★★它們照舊用 `python <檔名>.py` 單獨跑 —— 那條路一行都沒有動。

★理由與實得寫在資訊中心 DC\1_規格\08_環境與已知限制.md 第 7-1 節。
"""

collect_ignore_glob = ["test_*.py"]
