# -*- coding: utf-8 -*-
r"""階段閘門守衛：F-114 七階段**有沒有按順序走完**（Jim 2026-08-10）。

★**這支不驗程式對不對，只驗有沒有按順序走**。
  十一支現有守衛沒有一支在做這件事 —— 它們全都在驗「這一步做得對不對」，
  沒有一支在問「這一步該不該現在做」。∴ F-112 被跳過時**沒有任何紅燈**，
  而跳階本身正是 F-114 開宗明義說「跳階即缺陷，回退重來」的那件事。

四條判準（Jim 指定）：
  ① 任一階段 `done=true` 但 `evidence` 為空 → 紅
  ② `0-4` `done=true` 但 `confirmed_at` 沒有 Jim 確認時間點 → 紅（同 F-182 署名規則）
  ③ 後段 `done=true` 而前段 `done=false` → 紅，**指名跳了哪一階**
  ④ Q8 相關測試在 `0-4` 未通過時被執行 → 紅

★階段順序**從 `GATES.json` 的鍵順序讀**，不在程式裡寫死一份 ——
  寫死就會有兩份順序表，改一份另一份腐爛（D-42）。JSON 保序（Python 3.7+ dict）。

★`4_實作` 目前標 `false`，而 Q1~Q7 那批**確實已經做了**。
  那是既成事實，`GATES.json` 的 `_既成事實` 欄記著。
  **不把它標 done** —— 標了就是用閘門追認跳階，
  那會讓這個檔從「擋跳階」變成「幫跳階背書」，比沒有這個檔更糟。
"""
import json
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GATES = os.path.join(ROOT, '00_HANDOFF', 'GATES.json')
TESTS_DIR = os.path.join(ROOT, 'flask_backend', 'tests')
# Q8＝逐格驗收，屬階段 5。`0-4` 沒過就不該有 Q8 的測試存在並被跑。
Q8_TEST_PAT = re.compile(r'^test_q8[_\W]', re.I)
CONFIRM_GATES = ('0-4_Jim確認差異表', '3-2_Jim點頭')


def gates():
    with open(GATES, 'rb') as f:
        d = json.loads(f.read().decode('utf-8-sig'))
    # `_` 開頭的是說明欄，不是階段
    return {k: v for k, v in d.items() if not k.startswith('_')}


class TestStageGatePassed(unittest.TestCase):

    def test_gates_file_is_parseable(self):
        """前提：閘門檔讀得出來且有階段，否則下面全是空綠。"""
        g = gates()
        self.assertTrue(g, 'GATES.json 一個階段都沒有')
        for k, v in g.items():
            self.assertIn('done', v, f'{k} 沒有 done 欄')
            self.assertIn('evidence', v, f'{k} 沒有 evidence 欄')

    def test_1_done_requires_evidence(self):
        """① `done=true` 必須有 `evidence`。

        空證據的 done 就是一句「我說做完了」—— 那正是 F-161 那條
        「沒有附命令輸出的『已完成』一律視為未驗證」在講的東西。
        """
        bad = [k for k, v in gates().items()
               if v.get('done') and not str(v.get('evidence', '')).strip()]
        self.assertEqual(bad, [], f'這些階段標了 done 卻沒有證據：{bad}')

    def test_2_confirmation_gate_needs_timestamp(self):
        """② 需要 Jim 確認的閘門，`done=true` 時必須有 `confirmed_at`（F-182）。"""
        g = gates()
        bad = []
        for k in CONFIRM_GATES:
            v = g.get(k)
            if v and v.get('done') and not str(v.get('confirmed_at', '')).strip():
                bad.append(k)
        self.assertEqual(bad, [], f'這些閘門標了 done 但沒有 Jim 確認時間點：{bad}')

    def test_3_no_stage_skipped(self):
        """③ 後段 `done=true` 而前段 `done=false` → 指名跳了哪一階。"""
        items = list(gates().items())
        bad = []
        for i, (name, v) in enumerate(items):
            if not v.get('done'):
                continue
            for prev_name, prev_v in items[:i]:
                if not prev_v.get('done'):
                    bad.append(f'{name} 標了 done，但前一階 {prev_name} 還是 false')
        self.assertEqual(bad, [], '跳階：' + '；'.join(bad))

    def test_4_q8_tests_absent_until_gate_0_4(self):
        """④ `0-4` 未過時，不得有 Q8 的測試存在（存在就會被跑）。

        ★判準是「檔案在不在」，不是「有沒有被執行」：測試檔一旦放進去，
          任何一次全跑都會執行它 —— 「我沒特地去跑它」不是保證。
        """
        g = gates()
        gate = g.get('0-4_Jim確認差異表', {})
        if gate.get('done'):
            self.skipTest('0-4 已通過，Q8 測試可以存在')
        found = sorted(n for n in os.listdir(TESTS_DIR) if Q8_TEST_PAT.match(n))
        self.assertEqual(
            found, [],
            f'0-4（Jim 確認差異表）尚未通過，卻已有 Q8 測試：{found} —— '
            f'F-114：未確認差異表，以下全部不得開始')

    def test_gates_are_in_f114_order(self):
        """★階段鍵必須照 F-114 的順序排 —— ③ 的判準完全靠這個順序。

        順序亂了，「前段/後段」就沒有意義，而 ③ 會安靜地失效（照樣全綠）。
        """
        keys = list(gates())
        def sort_key(k):
            m = re.match(r'(\d+)(?:-(\d+))?', k)
            return (int(m.group(1)), int(m.group(2) or 0))
        self.assertEqual(keys, sorted(keys, key=sort_key),
                         'GATES.json 的階段鍵沒有照 F-114 順序排')


if __name__ == '__main__':
    unittest.main(verbosity=2)
