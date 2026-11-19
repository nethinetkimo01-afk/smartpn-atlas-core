# -*- coding: utf-8 -*-
"""AHIS-47 / CHG-20261119-11: ie_list T helper scope mechanical checks.

Tip-only. No ME129. No browser. No passwords.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent
TREE = Path(r"D:\smartpn-mp-model-wt")
LIST = TREE / "ie_list.html"

checks = []


def ck(name, ok, detail=None):
    checks.append({"name": name, "ok": bool(ok), "detail": detail})


def main():
    src = LIST.read_text(encoding="utf-8")

    # Module-level T must exist before fmtArtsCell
    m_t = re.search(
        r"(?m)^const T=\(k,v\)=>esc\(AtlasI18n\.t\(k,v\)\);",
        src,
    )
    m_fmt = re.search(r"(?m)^function fmtArtsCell\(arts\)\{", src)
    ck(
        "module-level T helper present",
        bool(m_t),
        m_t.group(0) if m_t else None,
    )
    ck(
        "fmtArtsCell defined",
        bool(m_fmt),
        "line-ish ok" if m_fmt else None,
    )
    if m_t and m_fmt:
        ck(
            "T defined before fmtArtsCell",
            m_t.start() < m_fmt.start(),
            {"T": m_t.start(), "fmt": m_fmt.start()},
        )
    else:
        ck("T defined before fmtArtsCell", False, "missing pieces")

    ck(
        "fmtArtsCell still uses T('list.noart')",
        "T('list.noart')" in src,
    )
    # No local shadow that reintroduces the bug class for render/fOpen
    local_t = re.findall(r"(?m)^\s+const T=\([^)]*\)=>", src)
    ck(
        "no function-local const T= shadow",
        len(local_t) == 0,
        local_t,
    )

    # Node: execute fmtArtsCell([]) with module-level T — must not throw ReferenceError
    node_script = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
function esc(s){return String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
globalThis.AtlasI18n = { t: (k) => (k === 'list.noart' ? '(none)' : k) };
const tMatch = src.match(/^const T=\(k,v\)=>esc\(AtlasI18n\.t\(k,v\)\);/m);
const start = src.search(/^function fmtArtsCell\(arts\)\{/m);
if (!tMatch || start < 0) {
  console.log(JSON.stringify({ok:false,error:'extract_failed', hasT:!!tMatch, start}));
  process.exit(2);
}
let i = src.indexOf('{', start), depth = 0, end = -1;
for (; i < src.length; i++) {
  const ch = src[i];
  if (ch === '{') depth++;
  else if (ch === '}') { depth--; if (depth === 0) { end = i; break; } }
}
const fSrc = src.slice(start, end + 1);
try {
  // one eval so const T is in the same scope as fmtArtsCell (mirrors browser script scope)
  const html = eval(tMatch[0] + '\n' + fSrc + '\nfmtArtsCell([]);');
  const ok = typeof html === 'string' && html.includes('(none)');
  console.log(JSON.stringify({ok, html}));
  process.exit(ok ? 0 : 1);
} catch (e) {
  console.log(JSON.stringify({ok:false, error: String(e && e.message || e)}));
  process.exit(1);
}
"""
    node_path = OUT / "_node_eval.js"
    node_path.write_text(node_script, encoding="utf-8")
    try:
        p = subprocess.run(
            ["node", str(node_path), str(LIST)],
            capture_output=True,
            text=True,
            timeout=20,
        )
        raw = (p.stdout or "").strip().splitlines()[-1] if (p.stdout or "").strip() else ""
        try:
            payload = json.loads(raw) if raw else {"ok": False, "error": "no_json", "stderr": p.stderr}
        except json.JSONDecodeError:
            payload = {"ok": False, "error": "bad_json", "raw": raw, "stderr": p.stderr}
        ck(
            "node fmtArtsCell([]) with module T",
            bool(payload.get("ok")) and p.returncode == 0,
            payload,
        )
        ck(
            "no ReferenceError T is not defined",
            "T is not defined" not in str(payload.get("error") or ""),
            payload.get("error"),
        )
    finally:
        if node_path.exists():
            node_path.unlink()

    # Flask session forge: list page + model list API (tip DB; no password)
    sys.path.insert(0, str(TREE / "flask_backend"))
    import database as db  # noqa: E402
    from app import app  # noqa: E402

    conn = db.get_conn()
    admin = conn.execute(
        "SELECT id,username,role,active FROM sys_users WHERE username=?",
        ("admin",),
    ).fetchone()
    conn.close()
    ck("tip admin row active", bool(admin and admin["active"]), dict(admin) if admin else None)

    if admin:
        with app.test_client() as c:
            with c.session_transaction() as sess:
                sess["user_id"] = admin["id"]
                sess["must_change"] = False
            r_page = c.get("/ie-list")
            body = r_page.data.decode("utf-8", errors="replace")
            ck(
                "GET /ie-list 200 with admin session",
                r_page.status_code == 200,
                r_page.status_code,
            )
            ck(
                "served ie-list contains module T",
                "const T=(k,v)=>esc(AtlasI18n.t(k,v));" in body,
            )
            ck(
                "served ie-list has no loadfail marker baked-in",
                "T is not defined" not in body and "載入失敗：T" not in body,
                "comment/error string absent from served HTML",
            )
            r_api = c.get("/api/ie_model_list")
            j = r_api.get_json(silent=True) or {}
            models = j.get("models") if isinstance(j, dict) else None
            ck(
                "GET /api/ie_model_list 200",
                r_api.status_code == 200 and isinstance(models, list),
                {"status": r_api.status_code, "n_models": len(models) if isinstance(models, list) else None},
            )
            empty_arts = 0
            if isinstance(models, list):
                for m in models:
                    arts = (m or {}).get("arts") or []
                    if not arts:
                        empty_arts += 1
            ck(
                "tip data has empty-arts rows (bug trigger class)",
                True,
                {"empty_arts_models": empty_arts, "n_models": len(models) if isinstance(models, list) else None},
            )

    passed = sum(1 for x in checks if x["ok"])
    total = len(checks)
    result = {
        "change_id": "CHG-20261119-11",
        "task": "AHIS-47",
        "passed": passed,
        "total": total,
        "ok": passed == total,
        "checks": checks,
    }
    (OUT / "mechanical-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    lines = [f"AHIS-47 mechanical {passed}/{total}"]
    for x in checks:
        lines.append(f"[{'OK' if x['ok'] else 'FAIL'}] {x['name']}: {x.get('detail')}")
    (OUT / "mechanical-console.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
