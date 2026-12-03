(function () {
  "use strict";

  var API = "/api/";
  var skjema = document.getElementById("skjema");
  var tekstfelt = document.getElementById("tekst");
  var knapp = document.getElementById("knapp");
  var tegn = document.getElementById("tegn");
  var kvoteEl = document.getElementById("kvote");
  var melding = document.getElementById("melding");
  var resultat = document.getElementById("resultat");

  var GRAD = { "kritisk": "Kritisk", "høy": "Alvorlig", "middels": "Bør rettes", "lav": "Liten sak" };
  var GRAD_KLASSE = { "kritisk": "kritisk", "høy": "hoy", "middels": "middels", "lav": "lav" };
  var REKKEFOLGE = { "kritisk": 0, "høy": 1, "middels": 2, "lav": 3 };

  function el(tag, attrs, barn) {
    var e = document.createElement(tag);
    if (attrs) for (var k in attrs) {
      if (k === "tekst") e.textContent = attrs[k];
      else if (k === "klasse") e.className = attrs[k];
      else e.setAttribute(k, attrs[k]);
    }
    (barn || []).forEach(function (b) {
      if (b == null) return;
      e.appendChild(typeof b === "string" ? document.createTextNode(b) : b);
    });
    return e;
  }

  function visKvote(n, totalt) {
    if (typeof n !== "number") { kvoteEl.textContent = ""; return; }
    totalt = totalt || 5;
    kvoteEl.textContent = n === 0 ? "Ingen gratis sjekker igjen i dag."
      : n + " av " + totalt + " gratis sjekker igjen i dag";
  }

  function hentKvote() {
    fetch(API + "kvote", { cache: "no-store" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { if (d) visKvote(d.gjenstaende, d.totalt); })
      .catch(function () {});
  }

  function visMelding(t) { melding.textContent = t; melding.hidden = !t; }

  // Finn sitatet i teksten. Tåler små avvik: store/små bokstaver, ekstra mellomrom, «» og … rundt.
  function finnSitat(tekst, sitat) {
    if (!sitat) return null;
    var s = sitat.trim().replace(/^[«"'„]+|[»"'”]+$/g, "").replace(/^…|…$/g, "").trim();
    if (s.length < 2) return null;
    var i = tekst.indexOf(s);
    if (i >= 0) return [i, i + s.length];
    var lav = tekst.toLowerCase(), sl = s.toLowerCase();
    i = lav.indexOf(sl);
    if (i >= 0) return [i, i + s.length];
    // mellomrom-tolerant søk
    var deler = sl.split(/\s+/).map(function (d) { return d.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); });
    try {
      var m = new RegExp(deler.join("\\s+")).exec(lav);
      if (m) return [m.index, m.index + m[0].length];
    } catch (e) {}
    return null;
  }

  // Lag teksten med markeringer. Overlappende sitater slås sammen og får flere numre.
  function byggManus(tekst, funn) {
    var spenn = [];
    funn.forEach(function (f, idx) {
      var r = finnSitat(tekst, f.sitat_fra_teksten);
      f._funnet = !!r;
      if (r) spenn.push({ fra: r[0], til: r[1], nr: [idx + 1] });
    });
    spenn.sort(function (a, b) { return a.fra - b.fra || b.til - a.til; });
    var samlet = [];
    spenn.forEach(function (s) {
      var siste = samlet[samlet.length - 1];
      if (siste && s.fra < siste.til) {
        siste.til = Math.max(siste.til, s.til);
        siste.nr = siste.nr.concat(s.nr);
      } else samlet.push({ fra: s.fra, til: s.til, nr: s.nr.slice() });
    });

    var manus = document.getElementById("manus");
    manus.textContent = "";
    var pos = 0;
    samlet.forEach(function (s) {
      if (s.fra > pos) manus.appendChild(document.createTextNode(tekst.slice(pos, s.fra)));
      manus.appendChild(el("mark", null, [tekst.slice(s.fra, s.til)]));
      var sup = el("sup");
      s.nr.sort(function (a, b) { return a - b; }).forEach(function (n, i) {
        if (i) sup.appendChild(document.createTextNode(","));
        sup.appendChild(el("a", { href: "#notat-" + n, "aria-label": "Merknad " + n, tekst: String(n) }));
      });
      manus.appendChild(sup);
      pos = s.til;
    });
    if (pos < tekst.length) manus.appendChild(document.createTextNode(tekst.slice(pos)));
  }

  function hjemmelEl(p) {
    if (!p.hjemmel && !(p.kilder && p.kilder.length)) return null;
    var e = el("p", { klasse: "hjemmel" }, [p.hjemmel ? p.hjemmel : null]);
    (p.kilder || []).forEach(function (k, i) {
      e.appendChild(document.createTextNode(i === 0 && p.hjemmel ? ". Kilde: " : i === 0 ? "Kilde: " : "; "));
      e.appendChild(el("a", { href: k.url, target: "_blank", rel: "noopener noreferrer", tekst: k.tittel }));
    });
    return e;
  }

  function visResultat(d, tekst) {
    var funn = (d.funn || []).slice().sort(function (a, b) {
      return (REKKEFOLGE[a.alvorlighet] || 9) - (REKKEFOLGE[b.alvorlighet] || 9);
    });

    document.getElementById("oppsummering").textContent = d.oppsummering || "";
    byggManus(tekst, funn);

    var notater = document.getElementById("notater");
    notater.textContent = "";
    if (!funn.length) {
      notater.appendChild(el("li", null, [el("p", { klasse: "ingen-funn", tekst: "Ingen merknader. Vi fant ikke noe som bryter reglene vi sjekker." })]));
    }
    funn.forEach(function (f, i) {
      var n = i + 1;
      notater.appendChild(el("li", { id: "notat-" + n }, [
        el("div", { klasse: "notat-hode" }, [
          el("span", { klasse: "notat-nr", tekst: String(n) }),
          el("strong", { tekst: f.kategori || f.regel_id })
        ]),
        el("p", { klasse: "grad " + (GRAD_KLASSE[f.alvorlighet] || ""), tekst: (GRAD[f.alvorlighet] || f.alvorlighet) + " · " + f.regel_id }),
        el("p", null, [f.forklaring]),
        f._funnet ? null : (f.sitat_fra_teksten ? el("p", { klasse: "uten-markering", tekst: "Gjelder: «" + f.sitat_fra_teksten + "»" }) : null),
        el("p", { klasse: "forslag" }, [el("i", { tekst: "Skriv heller: " }), f.forslag_til_retting]),
        hjemmelEl(f)
      ]));
    });

    var manEl = document.getElementById("manuelt");
    manEl.textContent = "";
    var man = d.sjekk_manuelt || [];
    if (man.length) {
      var ul = el("ul");
      man.forEach(function (m) {
        ul.appendChild(el("li", null, [m.hva_maa_sjekkes, m.hjemmel ? el("span", { klasse: "hjemmel", tekst: m.regel_id + " · " + m.hjemmel }) : null]));
      });
      manEl.appendChild(el("div", { klasse: "manuell" }, [el("p", { klasse: "tittel", tekst: "Sjekk selv før du publiserer:" }), ul]));
    }

    resultat.hidden = false;
    document.body.classList.add("har-resultat");
    resultat.focus({ preventScroll: true });
    resultat.scrollIntoView({ behavior: "smooth", block: "start" });
    if (typeof d.gjenstaende === "number") visKvote(d.gjenstaende);
  }

  tekstfelt.addEventListener("input", function () { tegn.textContent = tekstfelt.value.length; });

  skjema.addEventListener("submit", function (ev) {
    ev.preventDefault();
    var t = tekstfelt.value.trim();
    if (!t) { visMelding("Lim inn teksten først."); tekstfelt.focus(); return; }
    var valgt = skjema.querySelector('input[name="plattform"]:checked');
    visMelding("");
    knapp.disabled = true;
    knapp.textContent = "Leser …";

    fetch(API + "sjekk", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tekst: t, plattform: valgt ? valgt.value : null })
    })
      .then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (d) { return { status: r.status, d: d }; });
      })
      .then(function (s) {
        if (s.status === 200) { visResultat(s.d, t); return; }
        resultat.hidden = true;
        if (s.status === 429) { visMelding(s.d.detail || "Du har brukt dagens gratis sjekker. Prøv igjen i morgen."); visKvote(0); }
        else if (s.status === 503) visMelding(s.d.detail || "Tjenesten er ikke tilgjengelig akkurat nå. Prøv igjen om litt.");
        else if (s.status === 422) visMelding("Teksten må være mellom 1 og 5000 tegn.");
        else visMelding((s.d && s.d.detail) || "Noe gikk galt. Prøv igjen.");
      })
      .catch(function () { visMelding("Fikk ikke kontakt med serveren. Sjekk nettet og prøv igjen."); })
      .then(function () { knapp.disabled = false; knapp.textContent = "Sjekk annonsen"; });
  });

  var EKSEMPEL = "Elsker denne serumen fra @glowskin! Huden min har aldri vært så glatt.\n\nBruk koden ANNE20 for 20 % rabatt – link i bio!\n\n#hudpleie #samarbeid #ad";
  document.getElementById("eksempel").addEventListener("click", function () {
    tekstfelt.value = EKSEMPEL;
    tegn.textContent = EKSEMPEL.length;
    tekstfelt.focus();
  });

  hentKvote();
})();
