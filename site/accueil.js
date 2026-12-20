// Page d'accueil : affaires en direct, simulateur de marge, curseur d'enchère, apparitions au défilement.
"use strict";

const DEPOT = "retroracks804-prog/carbitrage";
const $ = (s, r = document) => r.querySelector(s);
const eur = (x) => Math.round(x).toLocaleString("fr-FR") + "\u00a0€";
const PAYS = { DE: "Allemagne", BE: "Belgique", NL: "Pays-Bas", LU: "Luxembourg", IT: "Italie", ES: "Espagne",
  AT: "Autriche", PL: "Pologne", CH: "Suisse", GB: "Royaume-Uni", FR: "France", SE: "Suède", DK: "Danemark", CZ: "Tchéquie", PT: "Portugal" };

function el(tag, attrs = {}, ...enfants) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "text") n.textContent = v;
    else if (k === "class") n.className = v;
    else n.setAttribute(k, v);
  }
  for (const e of enfants) if (e) n.append(e);
  return n;
}

/* ---------- Affaires en direct ---------- */
let affaires = [];
let filtre = "tous";

async function chargerAffaires() {
  const local = location.hostname === "localhost" || location.hostname === "127.0.0.1";
  let r = local ? null : await fetch(`https://raw.githubusercontent.com/${DEPOT}/resultats/affaires.json`, { cache: "no-store" }).catch(() => null);
  if (!r || !r.ok) r = await fetch("data/affaires.json", { cache: "no-store" }).catch(() => null);
  if (!r || !r.ok) { $("#live-etat").textContent = "Les affaires du moment n’ont pas pu être chargées."; return; }
  const d = await r.json();
  affaires = (d.affaires || []).filter((a) => !a.a_verifier && a.marge_ht > 0 && a.photo)
    .sort((a, b) => b.marge_ht - a.marge_ht);
  const quand = d.mis_a_jour ? new Date(d.mis_a_jour) : null;
  $("#live-etat").textContent = `${(d.affaires || []).length} véhicules chiffrés` +
    (quand ? ` · mis à jour le ${quand.toLocaleDateString("fr-FR")} à ${quand.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })}` : "");
  const pays = [...new Set(affaires.map((a) => a.pays))].sort((a, b) =>
    affaires.filter((x) => x.pays === b).length - affaires.filter((x) => x.pays === a).length).slice(0, 5);
  const puces = $("#live-filtres");
  puces.replaceChildren();
  for (const [v, t] of [["tous", "Toutes"], ...pays.map((p) => [p, PAYS[p] || p])]) {
    const b = el("button", { type: "button", class: "puce", "aria-pressed": String(v === filtre), text: t });
    b.addEventListener("click", () => { filtre = v; puces.querySelectorAll(".puce").forEach((x) => x.setAttribute("aria-pressed", String(x === b))); afficherAffaires(); });
    puces.append(b);
  }
  afficherAffaires();
}

function afficherAffaires() {
  const liste = $("#live-cartes");
  const choix = affaires.filter((a) => filtre === "tous" || a.pays === filtre).slice(0, 8);
  liste.replaceChildren(...choix.map((a) => {
    const annee = (a.immat || "").slice(0, 4);
    const img = el("img", { src: a.photo, alt: "", loading: "lazy", width: "480", height: "360" });
    img.addEventListener("error", () => img.replaceWith(el("div", { class: "sans-photo", text: a.marque })));
    return el("a", { class: "live-carte", href: "app.html" },
      el("div", { class: "live-photo" }, img, el("span", { class: "live-pays", text: PAYS[a.pays] || a.pays })),
      el("div", { class: "live-corps" },
        el("b", { text: `${a.marque} ${a.modele}` }),
        el("span", { class: "live-meta", text: [annee, a.km != null ? a.km.toLocaleString("fr-FR") + " km" : null, a.energie].filter(Boolean).join(" · ") }),
        el("div", { class: "live-chiffres" },
          el("span", {}, el("small", { text: "Achat" }), el("span", { text: eur(a.achat_ht) + " HT" })),
          el("span", { class: "live-marge" }, el("small", { text: "Marge nette" }), el("span", { text: eur(a.marge_ht) + " HT" })))));
  }));
}

/* ---------- Simulateur de marge ---------- */
const TVA_PAYS = { DE: 0.19, BE: 0.21, NL: 0.21, LU: 0.17, IT: 0.22, ES: 0.21, AT: 0.20, PL: 0.23 };
const TRANSPORT = { DE: 800, BE: 500, NL: 650, LU: 500, IT: 900, ES: 900, AT: 1000, PL: 1200 };
const DOCUMENTS = 300;
let transportTouche = false;

function simuler() {
  const prix = +$("#s-prix").value, revente = +$("#s-revente").value;
  const pays = $("#s-pays").value, pro = $("#s-vendeur").value === "pro";
  if (!transportTouche) $("#s-transport").value = TRANSPORT[pays];
  const transport = Math.max(0, +$("#s-transport").value || 0);
  $("#s-prix-v").textContent = eur(prix) + " TTC";
  $("#s-revente-v").textContent = eur(revente) + " TTC";

  // Vendeur pro : facture HT (livraison intracommunautaire), autoliquidation neutre. Particulier : TVA sur marge.
  const achat = pro ? prix / (1 + TVA_PAYS[pays]) : prix;
  const cout = achat + transport + DOCUMENTS;
  const tva = pro ? revente - revente / 1.2 : Math.max(0, revente - achat) * 0.2 / 1.2;
  const marge = revente - tva - cout;

  $("#s-regime").textContent = pro
    ? `TVA récupérable : le vendeur facture ${eur(achat)} HT (TVA locale de ${Math.round(TVA_PAYS[pays] * 100)} % retirée), autoliquidation 20 % neutre, TVA due sur tout le prix de revente.`
    : "TVA sur marge : pas de TVA récupérable à l’achat, TVA due sur la seule marge à la revente.";
  const lignes = [["Achat HT", achat, "achat"], ["Transport", transport, "frais"], ["Documents", DOCUMENTS, "frais"], ["TVA due à la revente", tva, "tva"]];
  if (marge > 0) lignes.push(["Marge nette HT", marge, "marge"]);
  const total = lignes.reduce((s, l) => s + l[1], 0) || 1;
  $("#s-barre").replaceChildren(...lignes.map(([t, v, c]) => el("span", { class: "seg " + c, style: `flex-grow:${v / total}`, title: `${t} : ${eur(v)}` })));
  $("#s-detail").replaceChildren(...lignes.map(([t, v, c]) => el("li", {}, el("i", { class: "pastille " + c }), el("span", { text: t }), el("b", { text: eur(v) }))));
  const m = $("#s-marge");
  m.textContent = eur(marge) + " HT";
  m.classList.toggle("negatif", marge < 0);
  $("#s-taux").textContent = `soit ${(marge / revente * 100).toFixed(1).replace(".", ",")} % du prix de revente`;
}

/* ---------- Curseur d'enchère ---------- */
function enchere() {
  const carte = $("#enchere-demo");
  const rb = +carte.dataset.reventeBas, rt = +carte.dataset.reventeTtc, frais = +carte.dataset.frais, transport = 250;
  const visee = +$("#e-visee").value;
  const max = Math.max(0, Math.floor((rb - 1.2 * (transport + visee) - frais) / 100) * 100);
  $("#e-visee-v").textContent = eur(visee) + " HT";
  $("#e-max").textContent = eur(max);
  $("#e-max-barre").style.width = Math.min(100, (max / rt) * 100) + "%";
  const bas = +carte.dataset.estimBas, haut = +carte.dataset.estimHaut;
  const v = $("#e-verdict");
  v.textContent = max >= haut ? "Bonne affaire : vous pouvez dépasser l’estimation de la salle."
    : max >= bas ? "À surveiller : votre plafond tombe dans l’estimation de la salle." : "Trop cher pour cette marge : laissez passer.";
  v.dataset.ton = max >= haut ? "bon" : max >= bas ? "moyen" : "non";
}

/* ---------- Apparitions et compteurs ---------- */
function animer() {
  const calme = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const cibles = document.querySelectorAll("[data-apparait]");
  const compteurs = document.querySelectorAll("[data-compte]");
  if (calme || !("IntersectionObserver" in window)) { cibles.forEach((c) => c.classList.add("vu")); return; }
  const io = new IntersectionObserver((entrees) => {
    for (const e of entrees) {
      if (!e.isIntersecting) continue;
      e.target.classList.add("vu");
      e.target.querySelectorAll("[data-compte]").forEach(compter);
      if (e.target.hasAttribute("data-compte")) compter(e.target);
      io.unobserve(e.target);
    }
  }, { threshold: 0.15 });
  cibles.forEach((c) => io.observe(c));
  compteurs.forEach((c) => { if (!c.closest("[data-apparait]")) io.observe(c); });
}

function compter(n) {
  if (n.dataset.fait) return;
  n.dataset.fait = "1";
  const fin = +n.dataset.compte, suffixe = n.dataset.suffixe || "", t0 = performance.now(), d = 1100;
  const pas = (t) => {
    const k = Math.min(1, (t - t0) / d), e = 1 - Math.pow(1 - k, 3);
    n.textContent = Math.round(fin * e).toLocaleString("fr-FR") + suffixe;
    if (k < 1) requestAnimationFrame(pas);
  };
  requestAnimationFrame(pas);
}

document.addEventListener("DOMContentLoaded", () => {
  ["#s-prix", "#s-revente", "#s-pays", "#s-vendeur"].forEach((s) => $(s).addEventListener("input", simuler));
  $("#s-transport").addEventListener("input", () => { transportTouche = true; simuler(); });
  $("#s-pays").addEventListener("change", () => { transportTouche = false; simuler(); });
  $("#e-visee").addEventListener("input", enchere);
  simuler();
  enchere();
  animer();
  chargerAffaires();
});
