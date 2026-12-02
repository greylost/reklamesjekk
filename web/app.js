(function () {
  "use strict";

  var API = "/api/";
  var skjema = document.getElementById("skjema");
  var tekst = document.getElementById("tekst");
  var plattform = document.getElementById("plattform");
  var knapp = document.getElementById("knapp");
  var tegn = document.getElementById("tegn");
  var kvoteEl = document.getElementById("kvote");
  var melding = document.getElementById("melding");
  var resultat = document.getElementById("resultat");

  var ALVORLIGHET = [
    { id: "kritisk", tittel: "Kritisk", klasse: "kritisk" },
    { id: "høy", tittel: "Høy", klasse: "hoy" },
    { id: "middels", tittel: "Middels", klasse: "middels" },
    { id: "lav", tittel: "Lav", klasse: "lav" }
  ];

  function el(tag, attrs, barn) {
    var e = document.createElement(tag);
    if (attrs) for (var k in attrs) {
      if (k === "tekst") e.textContent = attrs[k];
      else if (k === "klasse") e.className = attrs[k];
      else e.setAttribute(k, attrs[k]);
    }
    (barn || []).forEach(function (b) { if (b) e.appendChild(b); });
    return e;
  }

  function visKvote(n, totalt) {
    if (typeof n !== "number") { kvoteEl.textContent = ""; return; }
    kvoteEl.textContent = n + " av " + (totalt || 5) + " gratis sjekker igjen i dag";
  }

  function hentKvote() {
    fetch(API + "kvote", { cache: "no-store" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { if (d) visKvote(d.gjenstaende, d.totalt); })
      .catch(function () {});
  }

  function visMelding(t) {
    melding.textContent = t;
    melding.hidden = !t;
  }

  function kilderEl(kilder) {
    if (!kilder || !kilder.length) return null;
    var p = el("p", { klasse: "hjemmel" });
    p.appendChild(document.createTextNode("Kilde: "));
    kilder.forEach(function (k, i) {
      if (i) p.appendChild(document.createTextNode(" · "));
      p.appendChild(el("a", { href: k.url, target: "_blank", rel: "noopener noreferrer", tekst: k.tittel }));
    });
    return p;
  }

  function funnKort(f, nivaa) {
    return el("article", { klasse: "punkt " + nivaa.klasse }, [
      el("h4", null, [
        el("span", { klasse: "etikett", tekst: nivaa.tittel }),
        document.createTextNode((f.kategori ? f.kategori + " – " : "") + f.regel_id)
      ]),
      el("p", { tekst: f.forklaring }),
      f.sitat_fra_teksten ? el("blockquote", { tekst: "«" + f.sitat_fra_teksten + "»" }) : null,
      el("p", { klasse: "forslag" }, [el("strong", { tekst: "Forslag: " }), document.createTextNode(f.forslag_til_retting)]),
      f.hjemmel ? el("p", { klasse: "hjemmel", tekst: "Hjemmel: " + f.hjemmel }) : null,
      kilderEl(f.kilder)
    ]);
  }

  function visResultat(d) {
    document.getElementById("oppsummering").textContent = d.oppsummering || "";
    var funnEl = document.getElementById("funn");
    var manEl = document.getElementById("manuelt");
    funnEl.textContent = "";
    manEl.textContent = "";

    var funn = d.funn || [];
    if (!funn.length) {
      funnEl.appendChild(el("p", { klasse: "ingen-funn", tekst: "Vi fant ingen brudd på reglene vi sjekker." }));
    } else {
      ALVORLIGHET.forEach(function (n) {
        var liste = funn.filter(function (f) { return f.alvorlighet === n.id; });
        if (!liste.length) return;
        var g = el("div", { klasse: "gruppe" }, [el("h3", { klasse: "gruppe-tittel", tekst: n.tittel + " (" + liste.length + ")" })]);
        liste.forEach(function (f) { g.appendChild(funnKort(f, n)); });
        funnEl.appendChild(g);
      });
    }

    var man = d.sjekk_manuelt || [];
    if (man.length) {
      var g = el("div", { klasse: "gruppe" }, [el("h3", { klasse: "gruppe-tittel", tekst: "Sjekk manuelt" })]);
      man.forEach(function (m) {
        g.appendChild(el("article", { klasse: "punkt manuell" }, [
          el("h4", { tekst: (m.kategori ? m.kategori + " – " : "") + m.regel_id }),
          el("p", { tekst: m.hva_maa_sjekkes }),
          m.hjemmel ? el("p", { klasse: "hjemmel", tekst: "Hjemmel: " + m.hjemmel }) : null,
          kilderEl(m.kilder)
        ]));
      });
      manEl.appendChild(g);
    }

    document.getElementById("ansvar").textContent = d.ansvarsfraskrivelse || "";
    resultat.hidden = false;
    resultat.scrollIntoView({ behavior: "smooth", block: "start" });
    if (typeof d.gjenstaende === "number") visKvote(d.gjenstaende);
  }

  tekst.addEventListener("input", function () { tegn.textContent = tekst.value.length; });

  skjema.addEventListener("submit", function (ev) {
    ev.preventDefault();
    var t = tekst.value.trim();
    if (!t) { visMelding("Lim inn en tekst først."); tekst.focus(); return; }
    visMelding("");
    knapp.disabled = true;
    knapp.textContent = "Sjekker … (tar 5–15 sekunder)";

    fetch(API + "sjekk", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tekst: t, plattform: plattform.value })
    })
      .then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (d) { return { status: r.status, d: d }; });
      })
      .then(function (s) {
        if (s.status === 200) { visResultat(s.d); return; }
        resultat.hidden = true;
        if (s.status === 429) { visMelding(s.d.detail || "Du har brukt opp dagens gratis sjekker. Prøv igjen i morgen."); visKvote(0); }
        else if (s.status === 503) visMelding(s.d.detail || "Tjenesten er midlertidig utilgjengelig. Prøv igjen om litt.");
        else if (s.status === 422) visMelding("Teksten må være mellom 1 og 5000 tegn.");
        else visMelding((s.d && s.d.detail) || "Noe gikk galt. Prøv igjen.");
      })
      .catch(function () { visMelding("Fikk ikke kontakt med serveren. Sjekk nettforbindelsen og prøv igjen."); })
      .then(function () { knapp.disabled = false; knapp.textContent = "Sjekk annonsen"; });
  });

  hentKvote();
})();
