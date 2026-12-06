/* Diagramme als SVG, ohne Bibliothek (offline). Regeln (Visualisierungs-Leitfaden):
   - Form nach Aufgabe: Säulen für Größen über die Zeit, waagerechte Balken für Kategorien mit langen Namen,
     gestapelte Balken für Anteile, Streuung für zwei Größen.
   - Farbe zuletzt: eine Reihe = Akzent, weitere Kategorien = feste Grautöne (Hervorhebung statt Regenbogen).
     Die Farbe hängt an der Kategorie, nie am Rang.
   - Balken höchstens 24 px dick, 4 px gerundet am Datenende, gerade an der Grundlinie; 2 px Lücke zwischen
     gestapelten Teilen statt einer Kontur.
   - Gitterlinien 1 px und zurückhaltend, keine senkrechten Gitterlinien auf der Zeitachse; eine y-Achse.
   - Eine Reihe braucht keine Legende; ab zwei Reihen Legende mit kleinen Quadraten, Text in Textfarbe.
   - Hover zeigt je Element einen Tipp; jede Zahl gerundet und deutsch formatiert.
   - Nichts nur per Maus: das Diagramm ist ein Tabstopp, Pfeiltasten zeigen die Werte einzeln (Tipp plus
     Live-Region), und eine unsichtbare Liste enthält alle Werte für Screenreader (zugang()).
   Gezeichnet wird in echten Pixeln der Containerbreite (neu bei Größenänderung), damit Schrift nie skaliert. */
(function () {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  const zahl = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 1 });
  /* Beschriftung auf einer Fläche: dunkle Flächen hell beschriften, helle dunkel */
  const TEXT_AUF = { "akzent": "auf-akzent", "grau-1": "auf-grau", "grau-2": "auf-grau-2", "gefahr": "auf-grau" };

  function el(name, attribute, eltern) {
    const e = document.createElementNS(NS, name);
    for (const [k, v] of Object.entries(attribute || {})) e.setAttribute(k, v);
    if (eltern) eltern.appendChild(e);
    return e;
  }

  /* Hover-Fläche (WCAG 2.5.8): unsichtbar, mindestens MIN_ZIEL × MIN_ZIEL um die Marke, trägt den Tipp beim
     Überfahren. Marke und Fläche stehen in einer Gruppe, damit :hover die Marke hervorhebt; die Tastatur (zugang)
     wählt weiter die Marken selbst. */
  const MIN_ZIEL = 24;
  function treffer(gruppe, x, y, b, h, tipp) {
    // 1 px Reserve: das SVG wird auf die Breite des Kastens skaliert (gemessen Faktor 0,9989 -> 23,97 px)
    const zb = Math.max(b, MIN_ZIEL + 1), zh = Math.max(h, MIN_ZIEL + 1);
    return el("rect", { x: x - (zb - b) / 2, y: y - (zh - h) / 2, width: zb, height: zh, class: "treffer",
      "data-tipp": tipp }, gruppe);
  }

  function text(eltern, x, y, inhalt, attribute) {
    const t = el("text", Object.assign({ x, y }, attribute || {}), eltern);
    t.textContent = inhalt;
    return t;
  }

  /* Achsenteilung mit "runden" Schritten (1, 2, 2,5, 5 × 10^n) */
  function teilung(max, anzahl) {
    if (!(max > 0)) return [0, 1];
    const roh = max / (anzahl || 4);
    const basis = Math.pow(10, Math.floor(Math.log10(roh)));
    const schritt = [1, 2, 2.5, 5, 10].map(f => f * basis).find(s => s >= roh) || roh;
    const werte = [];
    for (let w = 0; w <= max + schritt * 0.001; w += schritt) werte.push(Math.round(w * 1000) / 1000);
    if (werte[werte.length - 1] < max) werte.push(Math.round((werte[werte.length - 1] + schritt) * 1000) / 1000);
    return werte;
  }

  function kurz(wert) {
    if (wert >= 10000) return zahl.format(Math.round(wert / 1000)) + " Tsd.";
    return zahl.format(wert);
  }

  /* Pfad eines Balkens: gerade an der Grundlinie, gerundet am Datenende */
  function saeulenpfad(x, y, b, h, r) {
    r = Math.max(0, Math.min(r, b / 2, h));
    return `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + b - r}Q${x + b},${y} ${x + b},${y + r}V${y + h}Z`;
  }
  function balkenpfad(x, y, b, h, r) {
    r = Math.max(0, Math.min(r, h / 2, b));
    return `M${x},${y}H${x + b - r}Q${x + b},${y} ${x + b},${y + r}V${y + h - r}Q${x + b},${y + h} ${x + b - r},${y + h}H${x}Z`;
  }

  /* Leert das Diagramm und gibt die Breite zurück, gemessen vor dem Leeren (kein Layout-Lesen nach Schreiben).
     Tabstopp und Beschriftung bleiben stehen, damit ein fokussiertes Diagramm beim Neuzeichnen den Fokus behält. */
  function leeren(ziel) {
    const breite = ziel.clientWidth;
    ziel.textContent = "";
    ziel.onmousemove = ziel.onmouseleave = null;
    ziel.diagrammTipp = null;
    return breite;
  }

  function zugangEntfernen(ziel) {
    for (const a of ["tabindex", "role", "aria-label"]) ziel.removeAttribute(a);
    ziel.onkeydown = ziel.onblur = null;
  }

  function leer(ziel, hinweis) {
    leeren(ziel);
    zugangEntfernen(ziel);
    const p = document.createElement("p");
    p.className = "leer";
    p.textContent = hinweis || "Noch keine Daten.";
    ziel.appendChild(p);
  }

  /* Das SVG ist reine Darstellung (aria-hidden); Screenreader bekommen die Werte über zugang() */
  function svgFuer(ziel, hoehe, gemessen) {
    const breite = Math.max(200, Math.floor(gemessen || 300));
    const svg = el("svg", { viewBox: `0 0 ${breite} ${hoehe}`, width: breite, height: hoehe, "aria-hidden": "true" });
    ziel.appendChild(svg);
    return { svg, breite };
  }

  function tippZeigen(ziel, inhalt, x, y) {
    let tipp = ziel.diagrammTipp;
    if (!tipp) {
      tipp = ziel.diagrammTipp = document.createElement("div");
      tipp.className = "diagramm-tipp";
      tipp.setAttribute("aria-hidden", "true");
      ziel.appendChild(tipp);
    }
    tipp.textContent = inhalt;
    tipp.hidden = false;
    const breite = tipp.offsetWidth;
    tipp.style.left = Math.max(0, Math.min(ziel.clientWidth - breite, x - breite / 2)) + "px";
    tipp.style.top = Math.max(0, y - 34) + "px";
  }
  function tippVerbergen(ziel) {
    if (ziel.diagrammTipp) ziel.diagrammTipp.hidden = true;
  }

  /* Tipp beim Überfahren: jedes Element mit data-tipp */
  function tippAnbinden(ziel) {
    ziel.onmousemove = ereignis => {
      const quelle = ereignis.target.closest && ereignis.target.closest("[data-tipp]");
      if (!quelle || !quelle.getAttribute("data-tipp")) return tippVerbergen(ziel);
      const rahmen = ziel.getBoundingClientRect();
      tippZeigen(ziel, quelle.getAttribute("data-tipp"), ereignis.clientX - rahmen.left, ereignis.clientY - rahmen.top);
    };
    ziel.onmouseleave = () => tippVerbergen(ziel);
  }

  /* Zugang ohne Maus: ein Tabstopp je Diagramm; Pfeiltasten (Pos1/Ende) wählen den Wert, der Tipp erscheint am
     Element und eine Live-Region liest ihn vor. Dazu eine unsichtbare Liste aller Werte (Lesemodus). */
  function zugang(ziel, beschreibung) {
    const marken = Array.from(ziel.querySelectorAll("svg [data-tipp]:not(.treffer)")).filter(m => m.getAttribute("data-tipp"));
    if (!marken.length) return;
    ziel.tabIndex = 0;
    ziel.setAttribute("role", "group");
    ziel.setAttribute("aria-label", `${beschreibung}. Pfeiltasten zeigen die Werte einzeln.`);
    const liste = document.createElement("ul");
    liste.className = "nur-vorlesen";
    for (const m of marken) {
      const li = document.createElement("li");
      li.textContent = m.getAttribute("data-tipp");
      liste.appendChild(li);
    }
    const ansage = document.createElement("p");
    ansage.className = "nur-vorlesen";
    ansage.setAttribute("aria-live", "polite");
    ziel.append(liste, ansage);
    let i = -1;
    const verlassen = () => {
      if (marken[i]) marken[i].classList.remove("aktiv");
      i = -1;
      ziel.diagrammAuswahl = null;
      tippVerbergen(ziel);
    };
    const waehle = n => {
      if (marken[i]) marken[i].classList.remove("aktiv");
      i = (n + marken.length) % marken.length;
      ziel.diagrammAuswahl = i;
      const m = marken[i];
      m.classList.add("aktiv");
      const r = m.getBoundingClientRect(), rahmen = ziel.getBoundingClientRect();
      tippZeigen(ziel, m.getAttribute("data-tipp"), r.left + r.width / 2 - rahmen.left, r.top - rahmen.top);
      ansage.textContent = m.getAttribute("data-tipp");
    };
    ziel.onkeydown = e => {
      const schritt = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
      if (schritt) {
        e.preventDefault();
        waehle(i < 0 ? (schritt > 0 ? 0 : marken.length - 1) : i + schritt);
      } else if (e.key === "Home") { e.preventDefault(); waehle(0); }
      else if (e.key === "End") { e.preventDefault(); waehle(marken.length - 1); }
      else if (e.key === "Escape") verlassen();
    };
    ziel.onblur = verlassen;
    // neu gezeichnet, während das Diagramm den Fokus hat (neue Daten, andere Breite): gewählten Wert behalten
    const vorher = ziel.diagrammAuswahl;
    if (document.activeElement === ziel && vorher != null) waehle(Math.min(vorher, marken.length - 1));
  }

  function legende(ziel, reihen) {
    const ul = document.createElement("ul");
    ul.className = "legende";
    for (const r of reihen) {
      const li = document.createElement("li");
      const i = document.createElement("i");
      i.style.background = `var(--${r.farbe})`;
      li.append(i, document.createTextNode(r.name + (r.wert != null ? " " + zahl.format(r.wert) : "")));
      ul.appendChild(li);
    }
    ziel.appendChild(ul);
  }

  /* Säulen über Kategorien oder Zeit. daten: [{label, wert, reihe, tipp}], reihen: [{name, farbe}] */
  function saeulen(ziel, daten, o) {
    o = Object.assign({ hoehe: 160, beschreibung: "Säulendiagramm", reihen: null, einheit: "" }, o || {});
    if (!daten.length) return leer(ziel, o.leer);
    const gemessen = leeren(ziel);
    if (o.reihen && o.reihen.length > 1) legende(ziel, o.reihen);
    const { svg, breite } = svgFuer(ziel, o.hoehe, gemessen);
    const max = Math.max(...daten.map(d => d.wert || 0), 1);
    const ticks = teilung(max, 3);
    const oben = 8, unten = 20;
    const links = Math.max(...ticks.map(t => kurz(t).length)) * 6.2 + 8;
    const innenB = breite - links - 4, innenH = o.hoehe - oben - unten;
    const y = w => oben + innenH - (w / ticks[ticks.length - 1]) * innenH;
    for (const t of ticks) {
      el("line", { x1: links, x2: breite, y1: y(t), y2: y(t), class: t === 0 ? "achse" : "gitter" }, svg);
      text(svg, links - 6, y(t) + 4, kurz(t), { "text-anchor": "end" });
    }
    const platz = innenB / daten.length;
    const b = Math.max(2, Math.min(24, platz * 0.64));
    const jede = Math.max(1, Math.ceil(daten.length / Math.max(1, Math.floor(innenB / 56))));
    const farbe = name => (o.reihen || []).find(r => r.name === name);
    daten.forEach((d, i) => {
      const x = links + platz * i + (platz - b) / 2;
      const h = Math.max(0, oben + innenH - y(d.wert || 0));
      const f = farbe(d.reihe), tipp = d.tipp || `${d.label}: ${zahl.format(d.wert)}${o.einheit}`;
      const g = el("g", {}, svg);
      el("path", { d: saeulenpfad(x, oben + innenH - h, b, Math.max(h, 0.5), 4),
        class: "marke-" + (f ? f.farbe : "akzent"), "data-tipp": tipp }, g);
      treffer(g, links + platz * i, oben, platz, innenH, tipp);          // ganze Spalte, auch bei kleinem Wert
      if (i % jede === 0) text(svg, x + b / 2, o.hoehe - 4, d.label, { "text-anchor": "middle" });
    });
    tippAnbinden(ziel);
    zugang(ziel, o.beschreibung);
  }

  /* Waagerechte Balken mit Beschriftung am Wert. daten: [{label, wert, tipp}] */
  function balken(ziel, daten, o) {
    o = Object.assign({ beschreibung: "Balkendiagramm", zeile: 28, farbe: "akzent" }, o || {});
    if (!daten.length) return leer(ziel, o.leer);
    const gemessen = leeren(ziel);
    const hoehe = daten.length * o.zeile + 4;
    const { svg, breite } = svgFuer(ziel, hoehe, gemessen);
    const max = Math.max(...daten.map(d => d.wert || 0), 1);
    const beschriftung = Math.min(breite * 0.45, Math.max(...daten.map(d => d.label.length)) * 6.4 + 12);
    const wertBreite = Math.max(...daten.map(d => zahl.format(d.wert).length)) * 7 + 12;
    const innen = Math.max(20, breite - beschriftung - wertBreite);
    daten.forEach((d, i) => {
      const yy = i * o.zeile + 4, h = Math.min(20, o.zeile - 8);
      const label = text(svg, 0, yy + h / 2 + 4, d.label);
      // gekuerzte Beschriftung: der volle Name steht im Tipp der Zeile
      if (d.label.length * 6.4 > beschriftung - 8) {
        label.textContent = d.label.slice(0, Math.max(4, Math.floor((beschriftung - 8) / 6.4) - 1)) + "…";
      }
      const b = Math.max(1, (d.wert / max) * innen), tipp = d.tipp || `${d.label}: ${zahl.format(d.wert)}`;
      const g = el("g", {}, svg);
      el("path", { d: balkenpfad(beschriftung, yy, b, h, 4), class: "marke-" + (d.farbe || o.farbe),
        "data-tipp": tipp }, g);
      treffer(g, 0, yy - (o.zeile - h) / 2, breite, o.zeile, tipp);   // ganze Zeile samt Beschriftung
      text(svg, beschriftung + b + 6, yy + h / 2 + 4, zahl.format(d.wert), { class: "diagramm-wert" });
    });
    tippAnbinden(ziel);
    zugang(ziel, o.beschreibung);
  }

  /* Gestapelte waagerechte Balken (Anteile). zeilen: [{label, werte: {Kategorie: n}}], kategorien: [{name, farbe}] */
  function gestapelt(ziel, zeilen, kategorien, o) {
    o = Object.assign({ beschreibung: "Gestapeltes Balkendiagramm", zeile: 30 }, o || {});
    const summe = z => Object.values(z.werte).reduce((a, b) => a + b, 0);
    if (!zeilen.length || !zeilen.some(summe)) return leer(ziel, o.leer);
    const gemessen = leeren(ziel);
    const benutzt = kategorien.filter(k => zeilen.some(z => z.werte[k.name]));
    legende(ziel, benutzt.map(k => ({ name: k.name, farbe: k.farbe })));
    const hoehe = zeilen.length * o.zeile + 4;
    const { svg, breite } = svgFuer(ziel, hoehe, gemessen);
    const beschriftung = Math.max(...zeilen.map(z => z.label.length)) * 6.6 + 12;
    const innen = breite - beschriftung - 4;
    zeilen.forEach((z, i) => {
      const yy = i * o.zeile + 4, h = Math.min(20, o.zeile - 10), gesamt = summe(z) || 1;
      text(svg, 0, yy + h / 2 + 4, z.label);
      let x = beschriftung;
      const teile = benutzt.filter(k => z.werte[k.name]);
      const g = el("g", {}, svg), anteile = [];
      teile.forEach((k, j) => {
        const n = z.werte[k.name], letzte = j === teile.length - 1;
        const b = (n / gesamt) * innen - (letzte ? 0 : 2);
        const anteil = Math.round((n / gesamt) * 100);
        const pfad = letzte ? balkenpfad(x, yy, Math.max(b, 1), h, 4) : `M${x},${yy}h${Math.max(b, 1)}v${h}h${-Math.max(b, 1)}Z`;
        el("path", { d: pfad, class: "marke-" + k.farbe, "data-tipp": `${z.label} · ${k.name}: ${zahl.format(n)} (${anteil} %)` }, g);
        if (b > 44) text(svg, x + 6, yy + h / 2 + 4, `${anteil} %`, { class: TEXT_AUF[k.farbe] || "auf-hell" });
        anteile.push(`${k.name} ${zahl.format(n)} (${anteil} %)`);
        x += b + (letzte ? 0 : 2);
      });
      // Teilstuecke koennen 1 px schmal sein: beim Ueberfahren nennt die ganze Zeile alle Teile, die Tastatur jedes einzeln
      treffer(g, 0, yy - (o.zeile - h) / 2, breite, o.zeile, `${z.label}: ${anteile.join(" · ")}`);
    });
    tippAnbinden(ziel);
    zugang(ziel, o.beschreibung);
  }

  /* Streuung zweier Größen. punkte: [{x, y, tipp}] */
  function streuung(ziel, punkte, o) {
    o = Object.assign({ hoehe: 200, beschreibung: "Streudiagramm", xName: "", yName: "" }, o || {});
    if (!punkte.length) return leer(ziel, o.leer);
    const { svg, breite } = svgFuer(ziel, o.hoehe, leeren(ziel));
    const xt = teilung(Math.max(...punkte.map(p => p.x), 1), 4);
    const yt = teilung(Math.max(...punkte.map(p => p.y), 1), 3);
    const oben = 8, unten = 34;
    const links = Math.max(...yt.map(t => kurz(t).length)) * 6.2 + 22;
    const innenB = breite - links - 12, innenH = o.hoehe - oben - unten;
    const X = v => links + (v / xt[xt.length - 1]) * innenB;
    const Y = v => oben + innenH - (v / yt[yt.length - 1]) * innenH;
    for (const t of yt) {
      el("line", { x1: links, x2: breite - 12, y1: Y(t), y2: Y(t), class: t === 0 ? "achse" : "gitter" }, svg);
      text(svg, links - 6, Y(t) + 4, kurz(t), { "text-anchor": "end" });
    }
    for (const t of xt) text(svg, X(t), oben + innenH + 14, kurz(t), { "text-anchor": "middle" });
    text(svg, links + innenB / 2, o.hoehe - 2, o.xName, { "text-anchor": "middle" });
    const yl = text(svg, 10, oben + innenH / 2, o.yName, { "text-anchor": "middle" });
    yl.setAttribute("transform", `rotate(-90 10 ${oben + innenH / 2})`);
    for (const p of punkte) {
      const g = el("g", {}, svg);
      el("circle", { cx: X(p.x), cy: Y(p.y), r: 4, class: "punkt", "data-tipp": p.tipp || "" }, g);
      if (p.tipp) treffer(g, X(p.x), Y(p.y), 0, 0, p.tipp);
    }
    tippAnbinden(ziel);
    zugang(ziel, o.beschreibung);
  }

  /* Anteil gegen ein Ganzes: Zahl plus schmale Spur */
  function meter(ziel, teil, ganzes, o) {
    o = Object.assign({ beschreibung: "Anteil" }, o || {});
    if (!ganzes) return leer(ziel, o.leer);
    leeren(ziel);
    zugangEntfernen(ziel);                      // die Zahl steht sichtbar und in aria-label, kein Tabstopp nötig
    const anteil = Math.round((teil / ganzes) * 100);
    const div = document.createElement("div");
    div.className = "meter";
    div.setAttribute("role", "img");
    div.setAttribute("aria-label", `${o.beschreibung}: ${anteil} Prozent (${teil} von ${ganzes})`);
    div.innerHTML = `<div><span class="meter-zahl">${anteil} %</span> <span class="hinweis">${zahl.format(teil)} von ${zahl.format(ganzes)} Büchern</span></div>` +
      `<div class="meter-spur"><span style="width:${anteil}%"></span></div>` + (o.text ? `<p class="hinweis">${o.text}</p>` : "");
    ziel.appendChild(div);
  }

  window.Diagramme = { saeulen, balken, gestapelt, streuung, meter, zahl };
})();
