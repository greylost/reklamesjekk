"""Reklamesjekk API."""

import logging

import anthropic
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from . import db, motor

log = logging.getLogger("reklamesjekk")

app = FastAPI(title="Reklamesjekk", docs_url=None, redoc_url=None, openapi_url=None)
db.init()


class SjekkInn(BaseModel):
    tekst: str = Field(min_length=1, max_length=5000)
    plattform: str | None = Field(default=None, max_length=50)


class Kilde(BaseModel):
    tittel: str
    url: str


class Funn(BaseModel):
    regel_id: str
    alvorlighet: str
    forklaring: str
    sitat_fra_teksten: str
    forslag_til_retting: str
    kategori: str = ""
    hjemmel: str = ""
    kilder: list[Kilde] = []


class SjekkManuelt(BaseModel):
    regel_id: str
    hva_maa_sjekkes: str
    kategori: str = ""
    hjemmel: str = ""
    kilder: list[Kilde] = []


class SjekkUt(BaseModel):
    funn: list[Funn]
    sjekk_manuelt: list[SjekkManuelt]
    oppsummering: str
    ansvarsfraskrivelse: str
    gjenstaende: int | None = None


REGLER = {r["id"]: r for r in motor.REGELBASE["regler"]}
KILDER = motor.REGELBASE["kilder"]


def berik(punkt: dict) -> dict:
    """Legg til kategori, hjemmel og kildelenker fra regelbasen."""
    r = REGLER.get(punkt["regel_id"], {})
    return {
        **punkt,
        "kategori": r.get("kategori", ""),
        "hjemmel": r.get("hjemmel", ""),
        "kilder": [KILDER[k] for k in r.get("kilder", []) if k in KILDER],
    }


def klient_ip(req: Request) -> str:
    # Apache setter X-Forwarded-For; uvicorn lytter bare på 127.0.0.1, så headeren kommer fra vår proxy.
    xff = req.headers.get("x-forwarded-for")
    if xff:
        return xff.split(",")[-1].strip()
    return req.client.host if req.client else "ukjent"


def er_lokal_direkte(req: Request) -> bool:
    """Kall rett mot 127.0.0.1:8100 uten Apache (Apache setter alltid X-Forwarded-For). Brukes av eval."""
    return "x-forwarded-for" not in req.headers and req.client is not None and req.client.host == "127.0.0.1"


@app.get("/api/kvote")
def kvote(req: Request):
    ih = db.ip_hash(klient_ip(req))
    return {"gjenstaende": db.gjenstaende(ih), "totalt": db.GRATIS_PER_DOGN}


@app.get("/api/helse")
def helse():
    return {"ok": True, "regler": len(motor.REGELBASE["regler"])}


@app.post("/api/sjekk", response_model=SjekkUt)
def sjekk(inn: SjekkInn, req: Request):
    ih = db.ip_hash(klient_ip(req))

    if not er_lokal_direkte(req) and db.gjenstaende(ih) <= 0:
        raise HTTPException(
            429, f"Du har brukt opp {db.GRATIS_PER_DOGN} gratis sjekker det siste døgnet. Prøv igjen senere."
        )

    try:
        resultat, bruk = motor.sjekk_tekst(inn.tekst, inn.plattform)
    except motor.ManglerNokkel:
        raise HTTPException(503, "Tjenesten er ikke klar ennå: mangler API-nøkkel.")
    except motor.MotorFeil as e:
        db.registrer_sjekk(ih, "feil")
        log.warning("Motorfeil: %s", e)
        raise HTTPException(502, "Sjekken kunne ikke fullføres. Prøv igjen.")
    except anthropic.RateLimitError:
        raise HTTPException(503, "Tjenesten er overbelastet akkurat nå. Prøv igjen om litt.")
    except anthropic.APIStatusError as e:
        log.error("API-feil %s", e.status_code)
        raise HTTPException(502, "Sjekken kunne ikke fullføres. Prøv igjen.")
    except anthropic.APIConnectionError:
        raise HTTPException(503, "Fikk ikke kontakt med analysetjenesten. Prøv igjen.")

    # Teksten lagres ikke. Bare tokenbruk og tekstlengde logges, uten IP.
    db.logg_bruk(bruk, len(inn.tekst))
    db.registrer_sjekk(ih, "ok")
    resultat["funn"] = [berik(f) for f in resultat.get("funn", [])]
    resultat["sjekk_manuelt"] = [berik(m) for m in resultat.get("sjekk_manuelt", [])]
    resultat["gjenstaende"] = None if er_lokal_direkte(req) else db.gjenstaende(ih)
    return resultat
