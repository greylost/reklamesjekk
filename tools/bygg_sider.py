"""Bygger infosidene under web/ (slik-fungerer-det, regelverket, personvern, vilkar).

Regelverket genereres fra data/regelbase.json. Kjør etter endringer i regelbasen eller tekstene:
    .venv/bin/python -I tools/bygg_sider.py
"""

import json
import re
from datetime import date
from html import escape
from pathlib import Path

ROT = Path(__file__).resolve().parent.parent
WEB = ROT / "web"
REGELBASE = json.loads((ROT / "data" / "regelbase.json").read_text(encoding="utf-8"))

MANEDER = ["januar", "februar", "mars", "april", "mai", "juni", "juli", "august",
           "september", "oktober", "november", "desember"]


def norsk_dato(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day}. {MANEDER[d.month - 1]} {d.year}"


OPPDATERT = norsk_dato(REGELBASE["oppdatert"])
ANTALL = len(REGELBASE["regler"])

LENKER = [
    ("slik-fungerer-det", "Slik fungerer det"),
    ("regelverket", "Regelverket"),
    ("personvern", "Personvern"),
    ("vilkar", "Vilkår"),
]

MAL = """<!doctype html>
<html lang="nb">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{tittel}</title>
<meta name="description" content="{beskrivelse}">
<meta name="color-scheme" content="light dark">
<link rel="stylesheet" href="../stil.css">
</head>
<body>

<header class="hode">
  <div class="ramme">
    <a class="ordmerke" href="../" aria-label="Reklamesjekk, til start">
      Reklame<span class="innskudd">sjekk<svg viewBox="0 0 120 14" aria-hidden="true" focusable="false"><path d="M2 9.5c14-3.2 29-4.6 44-4.1 9 .3 15 1.6 24 1.3 15-.5 31-3.6 48-2.6"/></svg></span>
    </a>
  </div>
</header>

<main class="ramme">
<article class="tekstside">
{innhold}
</article>
</main>

<footer class="bunnlinje">
  <nav class="ramme" aria-label="Om tjenesten">
    <a href="../">Sjekk en annonse</a> · {lenker}
  </nav>
</footer>
</body>
</html>
"""


def side(slug: str, tittel: str, beskrivelse: str, innhold: str) -> None:
    lenker = " · ".join(
        f'<a href="../{s}/" aria-current="page">{t}</a>' if s == slug else f'<a href="../{s}/">{t}</a>'
        for s, t in LENKER
    )
    html = MAL.format(tittel=escape(tittel), beskrivelse=escape(beskrivelse), innhold=innhold.strip(), lenker=lenker)
    mappe = WEB / slug
    mappe.mkdir(exist_ok=True)
    (mappe / "index.html").write_text(html, encoding="utf-8")
    print("skrev", mappe / "index.html")


# --- Slik fungerer det ---
side(
    "slik-fungerer-det",
    "Slik fungerer Reklamesjekk",
    "Hvordan Reklamesjekk leser annonsen din, hva den kan og ikke kan, og hvem som står bak.",
    f"""
<h1>Slik fungerer det</h1>
<p class="ingress">Du limer inn teksten. Vi leser den opp mot en samling regler for markedsføring i Norge, og sier fra om det vi finner.</p>

<h2>Hva som skjer når du trykker «Sjekk annonsen»</h2>
<p>Teksten sendes til en språkmodell (Claude, fra Anthropic) sammen med regelsamlingen vår. Modellen har bare lov til å vurdere teksten mot disse reglene, og må vise til hvilken regel hvert funn gjelder. Svaret kommer tilbake på noen sekunder.</p>
<p>Du får se teksten din med det som bør endres markert, og en merknad for hvert funn: hvilken regel det gjelder, hvorfor, et forslag til hvordan du kan skrive det i stedet, og hvor regelen kommer fra.</p>

<h2>Hva vi sjekker</h2>
<p>Regelsamlingen har {ANTALL} regler, sist gjennomgått {OPPDATERT}. Den dekker blant annet reklamemerking i sosiale medier, annonselenker, alkohol, pengespill, kosttilskudd, abonnementer og markedsføring mot barn og unge. Du kan lese alle reglene på siden <a href="../regelverket/">Regelverket</a>.</p>

<h2>Hva vi ikke kan</h2>
<ul>
<li>Vi ser bare teksten. Bilder, video og lyd må du sjekke selv. Der det er relevant, får du en liste over hva du bør se etter.</li>
<li>Vi kjenner ikke avtalen din med annonsøren, hvem som følger deg, eller hvordan innlegget ser ut i appen.</li>
<li>Regelsamlingen dekker ikke alt. Prisopplysninger, miljøpåstander, tobakk og legemidler er ikke med ennå.</li>
<li>Vurderingen gjøres av en maskin og kan ta feil, både ved å overse noe og ved å se problemer som ikke er der.</li>
</ul>
<p>Bruk Reklamesjekk som en ekstra gjennomlesing før du publiserer. Er du usikker, kan du spørre Forbrukertilsynet eller en advokat.</p>

<h2>Hvem står bak</h2>
<p class="plassholder">Firmaopplysninger kommer her.</p>
""",
)

# --- Regelverket ---
grupper: dict[str, list] = {}
for r in REGELBASE["regler"]:
    grupper.setdefault(r["kategori"], []).append(r)
kilder = REGELBASE["kilder"]


def anker(tekst: str) -> str:
    return (tekst.lower().replace(" ", "-").replace("å", "a").replace("ø", "o").replace("æ", "ae"))


innhold = [f"""
<h1>Regelverket vi sjekker mot</h1>
<p class="ingress">Dette er de {ANTALL} reglene Reklamesjekk bruker, med lovhjemmel og kilde. Sist gjennomgått {OPPDATERT}.</p>
<ul class="innhold-liste">
""" + "\n".join(f'<li><a href="#{anker(k)}">{escape(k)}</a></li>' for k in grupper) + "\n</ul>"]

for kategori, regler in grupper.items():
    deler = [f'<section class="regelgruppe" id="{anker(kategori)}">\n<h2>{escape(kategori)}</h2>']
    for r in regler:
        kildelenker = "; ".join(
            f'<a href="{escape(kilder[k]["url"])}" rel="noopener noreferrer">{escape(kilder[k]["tittel"])}</a>'
            for k in r["kilder"] if k in kilder
        )
        status = ""
        if r["status"].startswith("må verifiseres"):
            status = ' · <span class="status-verifiseres">under kontroll</span>'
        deler_ = re.split(r"(?<!f\.eks)\. ", r["regel"], maxsplit=1)
        forste, resten = deler_[0], (deler_[1] if len(deler_) > 1 else "")
        resten_html = f"<p>{escape(resten)}</p>\n" if resten else ""
        deler.append(f"""<div class="regel" id="{escape(r['id'])}">
<h3>{escape(forste.rstrip('.'))}.<span class="id">{escape(r['id'])}</span></h3>
{resten_html}
<p class="meta">{escape(r['hjemmel'])}{status}. Kilde: {kildelenker}</p>
</div>""")
    deler.append("</section>")
    innhold.append("\n".join(deler))

innhold.append('<p class="sist-endret">Ser du noe som er feil eller mangler? Gi oss beskjed, så retter vi det.</p>')

side(
    "regelverket",
    "Regelverket – reklamemerking, alkohol, pengespill og mer | Reklamesjekk",
    f"De {ANTALL} reglene Reklamesjekk sjekker mot: reklamemerking i sosiale medier, alkoholreklame, pengespill, kosttilskudd, abonnement og markedsføring mot barn, med lovhjemmel og kilder.",
    "\n".join(innhold),
)

# --- Personvern ---
side(
    "personvern",
    "Personvern | Reklamesjekk",
    "Hva som skjer med teksten du sjekker i Reklamesjekk, og hvilke opplysninger vi lagrer.",
    """
<h1>Personvern</h1>
<p class="ingress">Kort fortalt: teksten din lagres ikke, og vi bruker ingen informasjonskapsler eller sporing.</p>

<h2>Teksten du sjekker</h2>
<p>Når du trykker «Sjekk annonsen», sendes teksten og plattformen du har valgt til Anthropic, som leverer språkmodellen Claude. Anthropic behandler teksten for å lage vurderingen og bruker den ikke til å trene modellene sine. Vi lagrer ikke teksten hos oss.</p>
<p>Unngå å lime inn personopplysninger eller ting som er hemmelige.</p>

<h2>Hva vi lagrer</h2>
<ul>
<li><strong>Bruksstatistikk:</strong> tidspunkt, hvor lang teksten var, og hvor mye vurderingen kostet. Uten IP-adresse og uten tekst.</li>
<li><strong>Gratiskvoten:</strong> for å telle hvor mange gratis sjekker du har brukt, lagrer vi en kode laget av IP-adressen din (en saltet hash), ikke selve adressen. Koden slettes etter 48 timer.</li>
<li><strong>Tekniske logger:</strong> webserveren logger IP-adresse, tidspunkt og hvilken side som ble åpnet, slik alle nettsider gjør. Disse slettes automatisk etter 14 dager.</li>
</ul>

<h2>Informasjonskapsler</h2>
<p>Ingen. Siden bruker ikke cookies, analyseverktøy eller sporing, og henter ikke noe fra andre nettsteder.</p>

<h2>Spørsmål</h2>
<p class="plassholder">Kontaktinformasjon og behandlingsansvarlig kommer her.</p>
""",
)

# --- Vilkår ---
side(
    "vilkar",
    "Vilkår for bruk | Reklamesjekk",
    "Vilkår for Reklamesjekk: en veiledende tjeneste, ikke juridisk rådgivning.",
    """
<h1>Vilkår for bruk</h1>
<p class="ingress">Reklamesjekk er en hjelp til å lese gjennom reklame før den publiseres. Den erstatter ikke juridisk rådgivning.</p>

<h2>Veiledende vurdering</h2>
<p>Vurderingen lages automatisk av en språkmodell, ut fra en utvalgt samling regler. Den kan være feil eller ufullstendig, og den ser ikke bilder eller video. Det er du som publiserer som har ansvaret for at markedsføringen følger reglene.</p>

<h2>Ansvar</h2>
<p>Vi gjør vårt beste for at regelsamlingen er riktig og oppdatert, men vi tar ikke ansvar for tap eller krav som følger av at du har brukt, eller latt være å bruke, vurderingene fra Reklamesjekk. Er du i tvil, kontakt Forbrukertilsynet eller en advokat.</p>

<h2>Gratis sjekker</h2>
<p>Du kan gjøre fem gratis sjekker per døgn. Tjenesten kan endres eller stanses uten varsel. Ikke bruk den til å sende inn store mengder tekst automatisk.</p>

<h2>Kontakt</h2>
<p class="plassholder">Firmaopplysninger og kontaktinformasjon kommer her.</p>
""",
)
