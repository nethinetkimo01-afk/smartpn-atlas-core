# -*- coding: utf-8 -*-
r"""兩份看板 vs STATUS 一致性守衛（Jim 2026-08-10）。

涵蓋 ① `IE_進度總表.md` ② `IE_任務列表.md` 第二節 A 段。
斷言：兩份的 Q 項狀態 == `STATUS.md` 的「進度」行與「現在在跑」行。
不一致 → 紅，訊息**指名哪一份、哪一項、兩邊各是什麼**。

★**不自動改寫**（Jim 明令）：Q 表是敘述，機器改不了。本檔只 fail-loud 逼人更新。
  能自動改的只有來源戳（`status_push._restamp_progress_sheet`）——
  把不能保證的也一起自動改，會產生一份**看起來同步、實際沒人看過**的看板。

★出處說明：中樞的指令寫「`test_progress_board_matches_status` 改名為本檔」。
  實查 `flask_backend/tests/` **沒有那一支**（`board|progress` 0 命中）——
  ∴ 本檔是**新建**，不是改名。記在這裡免得下一棒去找那個不存在的前身。

★同時守兩條「指向不存在的東西」的過期（機械可驗，不是判斷）：
  · 不得寫死地基條目上限（`F-155~F-179` 這種）—— 條目一直在長，寫死的數字
    沒有任何測試會發現它過期（F-158 同理）。
  · 不得引用 `PENDING_RULINGS` 裡不存在的條目 —— 指向不存在的出處**比沒有出處更糟**：
    讀的人會去找一份不存在的裁定，找不到還會以為是自己漏看。
"""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
H = os.path.join(ROOT, '00_HANDOFF')
STATUS = os.path.join(H, 'STATUS.md')
# ★F-183：兩條任務線各有一份任務列表。`DC_任務列表.md`（任務A＝資料中心）
#   **到檔才納入** —— 它還在 `MIRRORED_PENDING`，檔案不存在時把它算進去會讓本檔
#   永遠紅，而永遠紅的守衛幾天後就會被關掉（同 `test_index_urls_reachable`
#   對待交付段的處理）。
#   ★但「不存在就跳過」本身是個後門，∴ 另有一條斷言：它必須真的在
#     `MIRRORED_PENDING` 裡才准缺席（見 `test_missing_board_is_really_pending`）。
_ALL_BOARDS = ('IE_進度總表.md', 'IE_任務列表.md', 'DC_任務列表.md')
BOARDS = {n: os.path.join(H, n) for n in _ALL_BOARDS if os.path.isfile(os.path.join(H, n))}
RULINGS = os.path.join(H, 'PENDING_RULINGS.md')

DONE, RUNNING, TODO = '✅', '🔄', '⬜'


def read(p):
    with open(p, 'rb') as f:
        return f.read().decode('utf-8', 'replace')


def status_lines():
    """回 (現在在跑那一行, 進度那一行)。"""
    cur = prog = None
    for ln in read(STATUS).split('\n'):
        if ln.startswith('現在在跑:'):
            cur = ln.split(':', 1)[1].strip()
        elif ln.startswith('進度:'):
            prog = ln.split(':', 1)[1].strip()
    return cur, prog


def status_current_item():
    """STATUS 說現在在跑哪一項（回 'Q7'／'A-0' 這種代號）。"""
    cur, _ = status_lines()
    m = re.search(r'\b(Q\d+(?:\.\d+)?|A-\d+)\b', cur or '')
    return m.group(1) if m else None


def status_done_items():
    """STATUS 的「進度」行說哪些已完成。支援 `Q0~Q6 ✅` 這種區間寫法。"""
    _, prog = status_lines()
    done = set()
    if not prog:
        return done
    for m in re.finditer(r'Q(\d+)\s*[~～-]\s*Q(\d+)\s*✅', prog):
        done |= {f'Q{i}' for i in range(int(m.group(1)), int(m.group(2)) + 1)}
    for m in re.finditer(r'\b(Q\d+(?:\.\d+)?|A-\d+)\s*✅', prog):
        done.add(m.group(1))
    return done


def board_states(text):
    """從表格列抽 {代號: 狀態符號}。只認同一列裡同時有代號與狀態符號的。"""
    out = {}
    for ln in text.split('\n'):
        if not ln.lstrip().startswith('|'):
            continue
        m = re.search(r'\|\s*\**\s*(Q\d+(?:\.\d+)?|A-\d+)\s*\**\s*\|', ln)
        if not m:
            continue
        marks = [c for c in (DONE, RUNNING, TODO) if c in ln]
        if len(marks) == 1:
            out[m.group(1)] = marks[0]
    return out


class TestBoardsMatchStatus(unittest.TestCase):

    def test_status_is_parseable(self):
        """前提：STATUS 讀得出「現在在跑」與「進度」，否則下面全是空綠。"""
        cur, prog = status_lines()
        self.assertTrue(cur, 'STATUS 沒有「現在在跑」行')
        self.assertTrue(prog, 'STATUS 沒有「進度」行')
        self.assertIsNotNone(status_current_item(),
                             f'「現在在跑」行抽不出代號：{cur!r}')

    def test_running_item_matches_status(self):
        """① 兩份看板標 🔄 的那一項，必須就是 STATUS 說的「現在在跑」。"""
        cur = status_current_item()
        for name, path in BOARDS.items():
            st = board_states(read(path))
            running = sorted(k for k, v in st.items() if v == RUNNING)
            self.assertEqual(
                running, [cur],
                f'{name}：標 🔄 的是 {running}，STATUS 說現在在跑 {cur}')

    def test_done_items_match_status(self):
        """② STATUS 說完成的，兩份看板都不得還標 🔄／⬜。"""
        done = status_done_items()
        self.assertTrue(done, 'STATUS 的「進度」行抽不出任何已完成項')
        for name, path in BOARDS.items():
            st = board_states(read(path))
            bad = [f'{k}（{name} 標 {st[k]}、STATUS 說 ✅）'
                   for k in sorted(done) if k in st and st[k] != DONE]
            self.assertEqual(bad, [], '；'.join(bad))

    def test_boards_agree_with_each_other(self):
        """③ 兩份看板彼此也要一致 —— 兩份都對得上 STATUS 卻互相矛盾是可能的
        （某一份漏列某項時）。指名哪一項、兩邊各是什麼。"""
        a, b = list(BOARDS)
        sa, sb = board_states(read(BOARDS[a])), board_states(read(BOARDS[b]))
        bad = [f'{k}（{a}={sa[k]}、{b}={sb[k]}）'
               for k in sorted(set(sa) & set(sb)) if sa[k] != sb[k]]
        self.assertEqual(bad, [], '兩份看板不一致：' + '；'.join(bad))

    def test_missing_board_is_really_pending(self):
        """★缺席的看板必須真的在 `MIRRORED_PENDING` 裡。

        少了這條，「檔案不存在就跳過」會變成後門：任何人只要把一份看板刪掉，
        上面所有斷言就都不管它了 —— 而刪掉一份看板正是最該被擋下來的事。
        """
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            'sp_for_boards', os.path.join(ROOT, 'tools', 'status_push.py'))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        for n in _ALL_BOARDS:
            if n in BOARDS:
                continue
            self.assertIn(n, m.MIRRORED_PENDING,
                          f'{n} 不在 00_HANDOFF/ 也不在 MIRRORED_PENDING —— 它是被刪掉的，不是待交付')

    def test_no_hardcoded_foundation_ceiling(self):
        """④ 不得寫死地基條目上限（`F-155~F-179` 這種）。條目一直在長。"""
        bad = []
        for name, path in BOARDS.items():
            for i, ln in enumerate(read(path).split('\n'), 1):
                if re.search(r'F-\d{3}\s*[~～-]\s*F-\d{3}', ln) and '不寫死' not in ln:
                    bad.append(f'{name}:{i} {ln.strip()[:70]}')
        self.assertEqual(bad, [], '這些地方寫死了地基條目上限：' + '；'.join(bad))

    def test_no_reference_to_missing_ruling(self):
        """⑤ 引用的 `PENDING_RULINGS` 條目必須真的存在。

        指向不存在的出處**比沒有出處更糟**：讀的人會去找一份不存在的裁定。
        """
        rul = read(RULINGS)
        bad = []
        for name, path in BOARDS.items():
            txt = read(path)
            for m in re.finditer(r'PENDING_RULINGS[^\n]{0,20}?(PR-[A-Za-z0-9]+)', txt):
                tag = m.group(1)
                line = txt[:m.start()].count('\n') + 1
                if tag not in rul and '0 命中' not in txt.split('\n')[line - 1]:
                    bad.append(f'{name}:{line} 引用了 {tag}，但 PENDING_RULINGS 裡沒有')
        self.assertEqual(bad, [], '；'.join(bad))


if __name__ == '__main__':
    unittest.main(verbosity=2)
