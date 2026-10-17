# -*- coding: utf-8 -*-
"""紅向框架(工單 20261017 第十六項第 1 件;00_中樞必讀 第 12 條啟用)。

起因:「破壞沒下成功而安靜不紅」同一天出現第二次(上午 preflight 第 7 項、下午編制表 R8)。
個案修補(在單一紅向裡自己 assert 錨點)= 假閘,拆掉;改成每個紅向都必須過的框架級兩道:

  ① 機制層 replace_once():字串替換式的破壞,錨點必須恰好出現一次、替換後文字必須真的變了;
     不符 → 丟 RedInvalid(紅向無效),不准安靜地「替換了零處」。
  ② 行為層 judge():被測斷言在正向那一輪必須是綠的(正向就紅 = 無效,談不上翻紅);
     紅向執行時,先比對「被測斷言的觀測值」—— 破壞後 ≠ 正向(沒破壞)。
     相同 = 破壞沒有改變被測行為 → 該紅向【無效】,不計入通過(即使它碰巧因別的原因紅了)。
     觀測值取不到(中斷、斷言沒跑到)→ 也是無效。
     有變、而且被測斷言不過 → 有效翻紅;有變、但被測斷言仍過 → 沒紅(測試不夠敏感,照實紅)。

用法(ck 形式的測試):
    res = run(mode)                         # res: [(fid, ok, got), ...] —— got = 該斷言的觀測值
    base = redframe.observations(res_pos)   # 正向那一輪
    v = redframe.judge(name, target, base, res_red)
    v.state in ('有效', '無效', '沒紅')
"""
import json

VALID, INVALID, NOT_RED = '有效', '無效', '沒紅'


class RedInvalid(Exception):
    """破壞沒下成功(機制層)。"""


def replace_once(text, old, new):
    n = text.count(old)
    if n != 1:
        raise RedInvalid('破壞沒下成功:錨點出現 %d 次(要恰好 1 次)「%s」' % (n, old[:80]))
    out = text.replace(old, new)
    if out == text:
        raise RedInvalid('破壞沒下成功:替換後文字沒變「%s」' % old[:80])
    return out


def replace_n(text, old, new, n):
    """要剛好命中 n 處(n ≥ 1)的替換;例:四處搜尋一起拿掉正規化。"""
    k = text.count(old)
    if n < 1 or k != n:
        raise RedInvalid('破壞沒下成功:錨點出現 %d 次(要恰好 %d 次)「%s」' % (k, n, old[:80]))
    out = text.replace(old, new)
    if out == text:
        raise RedInvalid('破壞沒下成功:替換後文字沒變「%s」' % old[:80])
    return out


def _row(r):
    """結果列 → (fid, ok, got)。認兩種形狀:(fid, ok, got) 與 (fid, name, ok, got)。"""
    if len(r) >= 4:
        return r[0], bool(r[2]), r[3]
    return r[0], bool(r[1]), (r[2] if len(r) > 2 else None)


def _norm(v):
    try:
        return json.dumps(v, ensure_ascii=False, sort_keys=True, default=str)
    except Exception:
        return repr(v)


def observations(res):
    """[(fid, ok, got), ...] → {fid: 觀測值(正規化字串)};同一 fid 多筆時串起來。"""
    out = {}
    for row in res:
        fid, ok, got = _row(row)
        out[fid] = out.get(fid, '') + _norm(got)
        out[('__ok__', fid)] = out.get(('__ok__', fid), True) and ok   # 正向那一輪這條是不是綠的(judge 要用)
    return out


class Verdict:
    def __init__(self, name, target, state, why):
        self.name, self.target, self.state, self.why = name, target, state, why

    @property
    def counted(self):
        return self.state == VALID

    def line(self):
        return '%s %s(被測 %s):%s' % ({VALID: '[有效翻紅]', INVALID: '[無效]', NOT_RED: '[沒紅]'}[self.state], self.name, self.target, self.why)


def judge(name, target, base_obs, red_res, mech_error=None):
    """target:被測斷言 id(可為 tuple/list,任一個都算被測);base_obs:正向 observations();red_res:紅向那一輪的 [(fid, ok, got)]。"""
    targets = list(target) if isinstance(target, (list, tuple, set)) else [target]
    if mech_error:
        return Verdict(name, target, INVALID, '機制層:%s' % mech_error)
    red_obs = observations(red_res)
    fails = {_row(r)[0] for r in red_res if not _row(r)[1]}
    changed, failed = [], []
    for t in targets:
        if t not in base_obs:
            return Verdict(name, target, INVALID, '正向那一輪沒有 %s 的觀測值(基準取不到)' % t)
        if base_obs.get(('__ok__', t)) is False:
            # C 組代理抓到的缺口:正向就已經紅,紅向那一輪再紅也談不上「翻紅」(紅向在借正向的紅)
            return Verdict(name, target, INVALID, '正向那一輪 %s 本來就紅,談不上翻紅' % t)
        if t not in red_obs:
            return Verdict(name, target, INVALID, '紅向那一輪 %s 沒跑到(中斷或沒觀測到),無法證明破壞改變了被測行為' % t)
        if red_obs[t] != base_obs[t]:
            changed.append(t)
            if t in fails:
                failed.append(t)
    if not changed:
        return Verdict(name, target, INVALID, '破壞後被測觀測值與正向完全相同 —— 破壞沒改變被測行為')
    if not failed:
        return Verdict(name, target, NOT_RED, '觀測值變了(%s)但被測斷言仍過 —— 測試不夠敏感' % changed)
    return Verdict(name, target, VALID, '觀測值變了且被測斷言翻紅(%s)' % failed)


def summary(verdicts):
    n = {VALID: 0, INVALID: 0, NOT_RED: 0}
    for v in verdicts:
        n[v.state] += 1
    return '紅向 %d 個:有效 %d / 無效 %d / 沒紅 %d' % (len(verdicts), n[VALID], n[INVALID], n[NOT_RED])
