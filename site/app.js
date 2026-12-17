// Espace marchand Carbitrage : liste filtrable des affaires et fiche détaillée.
// Les textes des annonces viennent de sites tiers : ils sont toujours insérés
// comme texte (textContent), jamais comme HTML.

const PAYS = { DE: "Allemagne", BE: "Belgique", NL: "Pays-Bas", IT: "Italie", AT: "Autriche", ES: "Espagne", LU: "Luxembourg", FR: "France", CH: "Suisse" };
const REGIMES = {
  recuperable: ["TVA récupérable", "Achat intracommunautaire entre pros, en HT. TVA à 20 % sur le prix total à la revente."],
  marge: ["TVA sur marge", "Pas de TVA récupérable à l’achat (particulier ou pro sous régime de la marge). TVA due sur la seule marge à la revente."],
  neuf_fiscal: ["Neuf au sens fiscal", "Moins de 6 mois ou moins de 6 000 km : TVA due en France sur le prix total, même acheté à un particulier."],
  import: ["Import hors UE", "Droits de douane et TVA à l’import, TVA à 20 % sur le prix total à la revente."],
};

let donnees = { affaires: [], recherches: [] };
let tri = "marge";

const $ = (id) => document.getElementById(id);
const eur = (n, dec = 0) => n == null ? "–" : n.toLocaleString("fr-FR", { minimumFractionDigits: dec, maximumFractionDigits: dec }) + " €";
const entier = (v) => { const x = parseInt(String(v).replace(/\D/g, ""), 10); return Number.isNaN(x) ? null : x; };
const moisAn = (iso) => iso.slice(5, 7) + "/" + iso.slice(0, 4);

function el(tag, attrs = {}, ...enfants) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === "class") n.className = v;
    else if (k === "text") n.textContent = v;
    else n.setAttribute(k, v === true ? "" : v);
  }
  for (const e of enfants.flat()) if (e != null) n.append(e instanceof Node ? e : document.createTextNode(String(e)));
  return n;
}

function nomCourt(a) {
  // « Volvo XC60 B4 Core » : marque + version nettoyée des listes d'options.
  let v = (a.version || "").split(/[,*/|+]/)[0].trim();
  if (v.toLowerCase().startsWith(a.modele.toLowerCase())) v = v.slice(a.modele.length).trim();
  v = v.split(/\s+/).slice(0, 6).join(" ");
  return [a.marque.replace("Mercedes-Benz", "Mercedes"), a.modele, v].filter(Boolean).join(" ");
}

function filtres() {
  return {
    type: $("f-type").value, marque: $("f-marque").value, modele: $("f-modele").value.trim().toLowerCase(),
    pays: $("f-pays").value,
    annee: entier($("f-annee").value), km: entier($("f-km").value),
    achat: entier($("f-achat").value), marge: entier($("f-marge").value),
    prec: $("f-prec").value,
  };
}

function afficherListe() {
  const f = filtres();
  const rows = donnees.affaires.filter((a) =>
    (!f.type || a.categorie === f.type) && (!f.marque || a.marque === f.marque)
    && (!f.modele || (a.modele + " " + a.version).toLowerCase().includes(f.modele)) && (!f.pays || a.pays === f.pays)
    && (f.annee == null || +a.immat.slice(0, 4) >= f.annee) && (f.km == null || a.km <= f.km)
    && (f.achat == null || a.achat_ht <= f.achat) && (f.marge == null || a.marge_ht >= f.marge)
    && (!f.prec || a.precision === f.prec));
  rows.sort((x, y) => tri === "marge" ? y.marge_ht - x.marge_ht : tri === "achat" ? x.achat_ht - y.achat_ht : y.immat.localeCompare(x.immat));

  const TYPES = { voiture: "Voitures", utilitaire: "Utilitaires", moto: "Motos" };
  $("titre").textContent = [f.marque, f.modele && $("f-modele").value.trim()].filter(Boolean).join(" ") || TYPES[f.type] || "Toutes les affaires";
  const total = donnees.recherches.reduce((s, r) => s + r.collectees, 0);
  $("resume").textContent = `${rows.length} affaire${rows.length > 1 ? "s" : ""} · ${total.toLocaleString("fr-FR")} annonces analysées`;
  $("vide").hidden = rows.length > 0;
  $("lignes").replaceChildren(...rows.map((a) => el("tr", {},
    el("th", { scope: "row", class: "veh" },
      el("a", { href: "#fiche=" + a.id }, el("b", { text: nomCourt(a) }),
        el("small", { text: `${moisAn(a.immat)} · ${a.km.toLocaleString("fr-FR")} km · ${a.comparables} comparables` }))),
    el("td", { title: PAYS[a.pays] || a.pays, text: a.pays }),
    el("td", { class: "d num", text: eur(a.achat_ht) }),
    el("td", { class: "d num", text: eur(a.revente_ttc) }),
    el("td", {}, el("span", { class: "prec " + a.precision, text: a.precision === "fine" ? "Fine" : "Moyenne" })),
    el("td", { class: "d" }, el("span", { class: "marge num", text: eur(a.marge_ht) })))));
}

function ligneF(libelle, ht, ttc, detail) {
  return el("tr", {}, el("th", { scope: "row" }, libelle, detail ? el("span", { class: "ttc", text: " · " + detail }) : null),
    el("td", { class: "d num", text: typeof ht === "string" ? ht : eur(ht, 2) }),
    el("td", { class: "d ttc num", text: ttc == null ? "" : eur(ttc, 2) }));
}

function tableF(titre, lignes, total, totalLibelle, couleur) {
  return el("div", {}, el("h2", { text: titre }),
    el("table", { class: "f" },
      el("thead", {}, el("tr", {}, el("th", { scope: "col", style: "width: 60%", text: "Poste" }),
        el("th", { scope: "col", class: "d", style: "width: 20%", text: "HT" }), el("th", { scope: "col", class: "d ttc", style: "width: 20%", text: "TTC" }))),
      el("tbody", {}, lignes),
      el("tfoot", {}, el("tr", {}, el("th", { scope: "row", text: totalLibelle }),
        el("td", { class: "d num", style: couleur ? "color: var(--marge)" : null, text: eur(total, 2) }), el("td", {})))));
}

function afficherFiche(a) {
  const pays = PAYS[a.pays] || a.pays;
  const ue = a.regime !== "import";
  const regime = REGIMES[a.regime] || [a.regime, ""];
  const pct = a.revente_ht ? Math.round((a.marge_ht / a.revente_ht) * 100) : null;
  const caract = [moisAn(a.immat), a.km.toLocaleString("fr-FR") + " km", a.energie, a.boite, a.kw ? a.kw + " kW" : null].filter(Boolean).join(" · ");
  const achatDetail = a.regime === "recuperable" && a.achat_ttc !== a.achat_ht ? "TVA du pays retirée" : a.regime === "marge" ? "pas de TVA récupérable" : null;

  const cout = tableF("Coût de revient", [
    ligneF("Achat", a.achat_ht, a.regime === "recuperable" ? null : a.achat_ttc, achatDetail),
    ligneF(`Transport ${pays} → France`, a.transport_ht, a.transport_ht * 1.2),
    ligneF("Documents", a.documents_ht, a.documents_ht * 1.2),
    ligneF("Douane", a.douane, null, ue ? "achat UE" : null),
  ], a.cout_revient_ht, "Total");
  const revente = tableF("Revente en France", [
    ligneF("Prix de revente estimé", a.revente_ht, a.revente_ttc),
    ligneF("TVA due à la revente", a.tva_due, null),
    ligneF("Coût de revient", "− " + eur(a.cout_revient_ht, 2), null),
  ], a.marge_ht, "Marge nette", true);

  const vue = $("vue-fiche");
  vue.replaceChildren(el("div", { class: "fiche" },
    el("a", { href: "#", class: "muted", style: "font-size: 14px; text-decoration: none", text: "← Toutes les affaires" }),
    el("div", { class: "fiche-haut" },
      el("div", { style: "display: flex; flex-direction: column; gap: 10px; min-width: 0" },
        el("span", { class: "muted", style: "font-size: 13px", text: `${pays} · ${a.vendeur_pro ? "vendeur professionnel" : "particulier"} · ${a.source === "autoscout24" ? "AutoScout24" : a.source}` }),
        el("h1", { class: "display", text: nomCourt(a) }),
        el("span", { style: "font-size: 16px; color: var(--ink-2)", text: caract })),
      el("div", { class: "fiche-marge" },
        el("span", { class: "muted", style: "font-size: 13px", text: "Marge nette estimée" }),
        el("span", { class: "marge num", text: eur(a.marge_ht) + " HT" }),
        pct != null ? el("span", { class: "muted", style: "font-size: 13px", text: `${pct} % du prix de revente HT` }) : null)),
    el("div", { class: "fiche-corps" },
      el("section", { class: "carte fiche-calcul" }, cout, revente),
      el("aside", { class: "fiche-cote" },
        el("div", { class: "carte bloc" }, el("span", { class: "titre", text: "Régime de TVA" }),
          el("span", { class: "display", style: "font-size: 22px", text: regime[0] }), el("p", { text: regime[1] })),
        el("div", { class: "carte bloc" }, el("span", { class: "titre", text: `Revente estimée · précision ${a.precision}` }),
          el("p", { text: `Médiane de ${a.comparables} annonces françaises comparables (${a.precision === "fine" ? "puissance ±10 %, même boîte, même finition" : "puissance ±20 %, même boîte"}, année ±1, kilométrage proche). Fourchette : ${eur(a.revente_bas)} à ${eur(a.revente_haut)} TTC.` })),
        el("div", { class: "carte bloc", style: "gap: 14px" }, el("span", { class: "titre", text: "Refacturé au client · hors TVA" }),
          el("div", { class: "ligne" }, el("span", { class: "muted", text: "Carte grise" }), el("span", { class: "num", text: eur(a.carte_grise, 2) })),
          el("div", { class: "ligne" }, el("span", { class: "muted", text: "Malus" }), el("span", { class: "num", text: eur(a.malus, 2) })),
          el("div", { class: "ligne total" }, el("span", { text: "Prix total client" }), el("span", { class: "num", text: eur(a.prix_client_ttc, 2) + " TTC" }))),
        a.alertes.length ? el("div", { class: "carte bloc", style: "background: #FDF6EC; border-color: #F3E3C9" },
          el("span", { class: "titre", style: "color: #8A4A07", text: "À vérifier" }),
          el("ul", { class: "alertes" }, a.alertes.map((t) => el("li", { text: t })))) : null,
        el("a", { class: "btn noir", href: a.url, target: "_blank", rel: "noopener noreferrer", text: "Voir l’annonce d’origine ↗" }),
        donnees.baremes_provisoires ? el("p", { class: "note", style: "text-align: center", text: "Montants indicatifs : barèmes en cours de validation." }) : null))));
}

function route() {
  const m = location.hash.match(/^#fiche=([a-f0-9]+)$/);
  const a = m && donnees.affaires.find((x) => x.id === m[1]);
  $("vue-liste").hidden = !!a;
  $("vue-fiche").hidden = !a;
  if (a) { afficherFiche(a); window.scrollTo(0, 0); }
}

async function demarrer() {
  try {
    const r = await fetch("data/affaires.json", { cache: "no-store" });
    if (!r.ok) throw new Error(r.status);
    donnees = await r.json();
  } catch (e) {
    $("resume").textContent = "Les données ne sont pas encore disponibles : la première collecte n’a pas eu lieu.";
    return;
  }
  for (const m of [...new Set(donnees.affaires.map((a) => a.marque))].sort((x, y) => x.localeCompare(y))) $("f-marque").append(el("option", { value: m, text: m }));
  for (const p of [...new Set(donnees.affaires.map((a) => a.pays))].sort()) $("f-pays").append(el("option", { value: p, text: PAYS[p] || p }));
  const d = new Date(donnees.mis_a_jour);
  $("maj").textContent = "Mis à jour le " + d.toLocaleDateString("fr-FR") + " à " + d.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
  $("avert").textContent = "Annonces collectées sur AutoScout24 · carte grise et malus refacturés au client"
    + (donnees.baremes_provisoires ? " · montants indicatifs, barèmes en cours de validation." : ".");
  $("filtres").addEventListener("input", afficherListe);
  $("filtres").addEventListener("reset", () => setTimeout(afficherListe));
  $("filtres").addEventListener("submit", (e) => e.preventDefault());
  for (const b of document.querySelectorAll(".tri button")) b.addEventListener("click", () => {
    tri = b.dataset.tri;
    for (const x of document.querySelectorAll(".tri button")) x.setAttribute("aria-pressed", String(x === b));
    afficherListe();
  });
  window.addEventListener("hashchange", route);
  afficherListe();
  route();
}

demarrer();
