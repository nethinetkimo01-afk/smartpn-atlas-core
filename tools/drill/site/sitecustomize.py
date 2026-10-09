# -*- coding: utf-8 -*-
"""演練用:① 斷網(對外連線一律拒絕並記帳;本機與本機 IP 放行)② 把『現在』往後撥 N 天(測每日備份)。
由 PYTHONPATH 帶進【內附的 Python】與它起的所有子行程;真正的 129 沒有這個檔。"""
import datetime as _dt
import os
import socket

_LOG = os.environ.get('DRILL_NETLOG')
_orig_connect = socket.socket.connect
_orig_connect_ex = socket.socket.connect_ex
_mine = {'127.0.0.1', '::1', 'localhost', '0.0.0.0'}
try:
    _mine |= {x[4][0] for x in socket.getaddrinfo(socket.gethostname(), None)}
    _mine.add(socket.gethostname().lower())
except Exception:
    pass


def _check(addr):
    try:
        host = addr[0]
    except Exception:
        return True
    if isinstance(host, str) and (host in _mine or host.lower() in _mine or host.startswith('127.')):
        return True
    if _LOG:
        with open(_LOG, 'a', encoding='utf-8') as f:
            f.write('BLOCKED connect to %r\n' % (addr,))
    return False


def _connect(self, addr):
    if not _check(addr):
        raise OSError(10051, 'rehearsal: network is unreachable (offline)')
    return _orig_connect(self, addr)


def _connect_ex(self, addr):
    if not _check(addr):
        return 10051
    return _orig_connect_ex(self, addr)


socket.socket.connect = _connect
socket.socket.connect_ex = _connect_ex

_off = int(os.environ.get('DRILL_DAY_OFFSET') or 0)
if _off:
    _Real = _dt.datetime

    class _Fake(_Real):
        @classmethod
        def now(cls, tz=None):
            return _Real.now(tz) + _dt.timedelta(days=_off)

        @classmethod
        def utcnow(cls):
            return _Real.utcnow() + _dt.timedelta(days=_off)
    _dt.datetime = _Fake
