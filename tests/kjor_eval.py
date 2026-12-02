"""Kjører eksempler mot lokal API (127.0.0.1:8100, uten rate limit) og rapporterer treff, falske alarmer og kostnad.

Bruk: .venv/bin/python tests/kjor_eval.py [--ut resultat.json]
Hvert kall koster penger (ca. 0,1–0,3 kr).
"""

import argparse
import json
import sqlite3
import time
import urllib.error
import urllib.request
from pathlib import Path

ROT = Path(__file__).resolve().parent.parent
URL = "http://127.0.0.1:8100/api/sjekk"
DB = ROT / "data" / "rs.db"

# USD per million tokens, Opus 5.5
PRIS = {"input": 4.00, "output": 20.00, "cache_read": 0.20, "cache_write": 5.00}
NOK_PER_USD = 11.0


def siste_bruk_id() -> int:
    with sqlite3.connect(DB) as k:
        return k.execute("SELECT COALESCE(MAX(id),0) FROM bruk").fetchone()[0]


def bruk_etter(id_: int) -> dict | None:
    with sqlite3.connect(DB) as k:
        r = k.execute(
            "SELECT input_tokens, output_tokens, cache_read_tokens, cache_write_tokens FROM bruk WHERE id>? ORDER BY id LIMIT 1",
            (id_,),
        ).fetchone()
    return dict(zip(["input", "output", "cache_read", "cache_write"], r)) if r else None


def kostnad_usd(b: dict) -> float:
    return sum(b[k] * PRIS[k] for k in PRIS) / 1_000_000


def kall(tekst: str, plattform: str) -> tuple[int, dict]:
    data = json.dumps({"tekst": tekst, "plattform": plattform}).encode()
    req = urllib.request.Request(URL, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ut", default=str(ROT / "tests" / "siste_resultat.json"))
    args = ap.parse_args()

    eksempler = json.loads((ROT / "tests" / "eksempler.json").read_text(encoding="utf-8"))
    rader, totalt = [], {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0}
    forventet_tot = treff_tot = 0
    falske_alarmer = 0
    lovlige = 0
    ekstra_tot = 0
    man_forv = man_treff = 0

    for i, e in enumerate(eksempler, 1):
        fra = siste_bruk_id()
        t0 = time.monotonic()
        status, svar = kall(e["tekst"], e["plattform"])
        tid = time.monotonic() - t0
        b = bruk_etter(fra) or {k: 0 for k in totalt}
        for k in totalt:
            totalt[k] += b[k]

        funnet = sorted({f["regel_id"] for f in svar.get("funn", [])}) if status == 200 else []
        manuelt = sorted({m["regel_id"] for m in svar.get("sjekk_manuelt", [])}) if status == 200 else []
        forv = set(e["forventet"])
        treff = forv & set(funnet)
        ekstra = sorted(set(funnet) - forv - set(e.get("valgfri", [])))
        uklar = e.get("uklar", False)
        if not uklar:
            forventet_tot += len(forv)
            treff_tot += len(treff)
            ekstra_tot += len(ekstra)
            man_forv += len(e.get("manuelt", []))
            man_treff += len(set(e.get("manuelt", [])) & set(manuelt))
            if not forv:
                lovlige += 1
                if funnet:
                    falske_alarmer += 1

        rader.append({**e, "status": status, "funnet": funnet, "treff": sorted(treff),
                      "mangler": sorted(forv - treff), "ekstra": ekstra, "manuelt_funnet": manuelt, "tid_s": round(tid, 1),
                      "bruk": b, "kostnad_usd": round(kostnad_usd(b), 5), "svar": svar})
        print(f"{i:2} {e['id']:30} {status} {tid:5.1f}s  forventet={sorted(forv)} funnet={funnet} manuelt={manuelt}{' (uklar)' if uklar else ''}"
              f"  cache_read={b['cache_read']} kr={kostnad_usd(b)*NOK_PER_USD:.3f}")

    usd = kostnad_usd(totalt)
    n = len(eksempler)
    print("\n--- Oppsummering ---")
    print(f"Treff på forventede regler: {treff_tot}/{forventet_tot} ({100*treff_tot/max(1,forventet_tot):.0f} %)")
    print(f"Falske alarmer på lovlige tekster: {falske_alarmer}/{lovlige}")
    print(f"Ekstra funn utover forventet (uklare unntatt): {ekstra_tot}")
    print(f"Forventede manuelle sjekkpunkter funnet: {man_treff}/{man_forv}")
    print(f"Snitt tid: {sum(r['tid_s'] for r in rader)/n:.1f} s")
    print(f"Tokens: {totalt}")
    print(f"Kostnad totalt: ${usd:.4f} = {usd*NOK_PER_USD:.2f} kr; snitt per sjekk {usd/n*NOK_PER_USD:.3f} kr")

    Path(args.ut).write_text(json.dumps(rader, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Detaljer: {args.ut}")


if __name__ == "__main__":
    main()
