// Espace marchand Carbitrage : recherche en direct (lancée sur GitHub Actions),
// affaires du moment (collecte automatique) et fiche détaillée.
// Les textes des annonces viennent de sites tiers : ils sont toujours insérés
// comme texte (textContent), jamais comme HTML.

const DEPOT = "retroracks804-prog/carbitrage";
const BRANCHE_CODE = "claude/moteur-calcul-marge";
const API = "https://api.github.com/repos/" + DEPOT;

const PAYS = { DE: "Allemagne", BE: "Belgique", NL: "Pays-Bas", IT: "Italie", AT: "Autriche", ES: "Espagne", LU: "Luxembourg", FR: "France", CH: "Suisse" };
const PAYS_ACHAT = ["DE", "BE", "NL", "IT", "AT", "ES", "LU"];
// Catalogue des marques et modèles par origine (site/catalogue.json, construit
// par « python -m carbitrage.catalogue »).
let catalogue = { origines: [], categories: { voiture: [], utilitaire: [], moto: [] } };
const cleMarque = (n) => n.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[\s-]/g, "");
const origineDe = (nom) => {
  for (const liste of Object.values(catalogue.categories)) {
    const m = liste.find((x) => cleMarque(x.nom) === cleMarque(nom));
    if (m) return m.origine;
  }
  return "";
};
const nomOrigine = (id) => (catalogue.origines.find((o) => o.id === id) || {}).nom || "";
const REGIMES = {
  recuperable: ["TVA récupérable", "Achat intracommunautaire entre pros : le vendeur facture HT (livraison exonérée), vous autoliquidez la TVA française, due et déductible sur la même déclaration. À la revente, TVA à 20 % sur le prix total."],
  marge: ["TVA sur marge", "Pas de TVA récupérable à l’achat (particulier ou pro sous régime de la marge). TVA due sur la seule marge à la revente."],
  neuf_fiscal: ["Neuf au sens fiscal", "Moins de 6 mois ou moins de 6 000 km : TVA due en France sur le prix total, même acheté à un particulier."],
  import: ["Import hors UE", "Droits de douane et TVA à l’import, TVA à 20 % sur le prix total à la revente."],
};

const $ = (id) => document.getElementById(id);

// Carburant et boîte d'une annonce, quelle que soit la langue du site d'origine.
function carburantDe(a) {
  const e = (a.energie || "").toLowerCase();
  if (/\/|hybrid|ibrid|híbrid/.test(e)) return "hybride";
  if (/diesel|gasolio|gasóleo/.test(e)) return "diesel";
  if (/elektr|elettr|électr|electr/.test(e)) return "electrique";
  if (/lpg|gpl|cng|gnv|erdgas|metano|aardgas|glp/.test(e)) return "gaz";
  if (/benzin|essence|petrol|gasolina/.test(e)) return "essence";
  return "";
}
const boiteDe = (a) => /auto|dsg|tronic|cvt|dct|edc|eat/i.test(a.boite || "") ? "automatique" : a.boite ? "manuelle" : "";
const eur = (n, dec = 0) => n == null ? "–" : n.toLocaleString("fr-FR", { minimumFractionDigits: dec, maximumFractionDigits: dec }) + " €";
const entier = (v) => { const x = parseInt(String(v).replace(/\D/g, ""), 10); return Number.isNaN(x) ? null : x; };
const moisAn = (iso) => iso.slice(5, 7) + "/" + iso.slice(0, 4);
const attendre = (ms) => new Promise((r) => setTimeout(r, ms));

function el(tag, attrs = {}, ...enfants) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === "class") n.className = v;
    else if (k === "text") n.textContent = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else n.setAttribute(k, v === true ? "" : v);
  }
  for (const e of enfants.flat()) if (e != null) n.append(e instanceof Node ? e : document.createTextNode(String(e)));
  return n;
}

function nomCourt(a) {
  let v = (a.version || "").split(/[,*/|+]/)[0].trim();
  if (v.toLowerCase().startsWith(a.modele.toLowerCase())) v = v.slice(a.modele.length).trim();
  v = v.split(/\s+/).slice(0, 6).join(" ");
  return [a.marque.replace("Mercedes-Benz", "Mercedes"), a.modele, v].filter(Boolean).join(" ");
}

// ---------- Cartes d'annonces ----------

function photo(a) {
  return a.photo
    ? el("img", { src: a.photo, alt: "", loading: "lazy", referrerpolicy: "no-referrer",
      onerror: (e) => e.target.replaceWith(el("div", { class: "sans-photo", text: "Photo indisponible" })) })
    : el("div", { class: "sans-photo", text: "Pas de photo" });
}

function carte(a) {
  const chiffree = a.marge_ht != null;
  const classe = !chiffree ? "neutre" : a.marge_ht > 0 ? "" : "negative";
  return el("article", { class: "annonce carte" },
    el("a", { class: "visuel", href: chiffree ? "#fiche=" + a.id : a.url, target: chiffree ? null : "_blank", rel: "noopener noreferrer" }, photo(a),
      el("span", { class: "drapeau", text: a.pays })),
    el("div", { class: "corps" },
      el("div", { style: "display: flex; flex-direction: column; gap: 3px" },
        el("b", { text: nomCourt(a) }),
        el("small", { class: "muted", text: `${moisAn(a.immat)} · ${a.km.toLocaleString("fr-FR")} km${a.energie ? " · " + a.energie : ""}` })),
      el("div", { class: "chiffres" },
        el("div", {}, el("span", { class: "muted", text: chiffree ? "Achat HT" : "Prix annonce" }),
          el("b", { class: "num", text: eur(chiffree ? a.achat_ht : a.prix_annonce) }),
          chiffree && a.achat_ht !== a.prix_annonce ? el("small", { class: "muted num", text: `annonce ${eur(a.prix_annonce)} TTC` }) : null),
        el("div", {}, el("span", { class: "muted", text: "Revente FR HT" }),
          el("b", { class: "num", text: chiffree ? eur(a.revente_ht) : "–" }),
          chiffree ? el("small", { class: "muted num", text: `${eur(a.revente_ttc)} TTC` }) : null)),
      el("div", { class: "pied" },
        chiffree
          ? el("div", { style: "display: flex; flex-direction: column; gap: 2px" },
            el("span", { class: "muted", style: "font-size: 12px", text: "Marge nette HT" }),
            el("span", { class: "marge num " + classe, text: eur(a.marge_ht) }),
            a.marge_min_ht != null ? el("small", { class: "muted num", text: `de ${eur(a.marge_min_ht)} à ${eur(a.marge_max_ht)}` }) : null)
          : el("span", { class: "muted", style: "font-size: 13px", text: a.raison === "modèle non comparé" ? "Modèle non comparé" : "Revente non estimée" }),
        el("div", { class: "badges" },
          chiffree ? el("span", { class: "prec " + a.precision, text: a.precision }) : null,
          a.a_verifier ? el("span", { class: "badge", title: (a.a_verifier_pourquoi || []).join(" "), text: "à vérifier" })
            : chiffree ? el("span", { class: "badge fiable", text: "fiable" }) : null)),
      el("div", { class: "actions" },
        chiffree ? el("a", { href: "#fiche=" + a.id, text: "Voir la fiche" }) : null,
        el("a", { href: a.url, target: "_blank", rel: "noopener noreferrer", text: "Annonce ↗" }))));
}

// ---------- Recherche en direct ----------

let resultatCourant = null;
let voir = "fiables";

const cle = () => localStorage.getItem("carbitrage-cle") || "";
const entetes = () => ({ Authorization: "Bearer " + cle(), Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28" });

function etat(texte, enfants = [], erreur = false) {
  $("etat").hidden = !texte;
  $("etat").className = "carte etat" + (erreur ? " erreur" : "");
  $("etat").replaceChildren(texte ? el("p", { text: texte }) : "", ...enfants);
}

function marquesDuType(type, origine) {
  return (catalogue.categories[type] || []).filter((m) => !origine || m.origine === origine);
}

const CARROSSERIES = {
  voiture: [["citadine", "Citadine"], ["berline", "Berline"], ["break", "Break"], ["suv", "SUV / 4x4 / pick-up"],
    ["monospace", "Monospace / van"], ["coupe", "Coupé"], ["cabriolet", "Cabriolet"]],
  utilitaire: [["fourgon", "Fourgon"], ["minibus", "Minibus / combi"], ["benne", "Benne"], ["plateau", "Plateau / plateau bâché"],
    ["frigorifique", "Frigorifique"]],
};

function remplirCarrosseries() {
  const liste = CARROSSERIES[$("r-type").value] || [];
  $("champ-carrosserie").hidden = !liste.length;
  $("r-carrosserie").replaceChildren(el("option", { value: "", text: "Toutes" }), ...liste.map(([v, t]) => el("option", { value: v, text: t })));
}

function remplirOrigines() {
  remplirCarrosseries();
  const presentes = new Set(marquesDuType($("r-type").value).map((m) => m.origine));
  const avant = $("r-origine").value;
  $("r-origine").replaceChildren(el("option", { value: "", text: "Toutes les origines" }),
    ...catalogue.origines.filter((o) => presentes.has(o.id)).map((o) => el("option", { value: o.id, text: o.nom })));
  $("r-origine").value = presentes.has(avant) ? avant : "";
  remplirMarques();
}

function remplirMarques() {
  const origine = $("r-origine").value;
  const marques = marquesDuType($("r-type").value, origine);
  $("r-marque").replaceChildren(
    origine ? el("option", { value: "*", text: `Toutes les marques ${nomOrigine(origine).toLowerCase()} (${marques.length})` })
      : el("option", { value: "", text: "Choisissez une marque" }),
    ...marques.map((m) => el("option", { value: m.id, text: m.nom })));
  remplirModeles();
}

function remplirModeles() {
  const m = marquesDuType($("r-type").value).find((x) => String(x.id) === $("r-marque").value);
  $("r-modele").disabled = !m;
  $("r-modele").replaceChildren(el("option", { value: "", text: m ? `Tous les modèles ${m.nom}` : "Tous les modèles" }),
    ...(m ? m.modeles.map((x) => el("option", { value: x.id, text: x.nom })) : []));
}

function remplirPays() {
  const choisis = JSON.parse(localStorage.getItem("carbitrage-pays") || '["DE","BE","NL","IT"]');
  $("r-pays").replaceChildren(...PAYS_ACHAT.map((p) => el("label", { class: "puce" },
    el("input", { type: "checkbox", value: p, checked: choisis.includes(p) }), PAYS[p])));
}

function historique() {
  const h = JSON.parse(localStorage.getItem("carbitrage-historique") || "[]");
  if (!h.length) return $("historique").replaceChildren();
  $("historique").replaceChildren(el("p", { class: "muted", style: "font-size: 13px; margin-top: 8px", text: "Recherches récentes" }),
    el("div", { class: "historique" }, h.slice(0, 8).map((r) =>
      el("button", { type: "button", class: "btn", onclick: () => suivre(r.id, r.titre, r.enchere), text: r.titre }))));
}

async function lancer(e) {
  e.preventDefault();
  if (!cle()) { $("dialogue-cle").showModal(); return; }
  const pays = [...$("r-pays").querySelectorAll("input:checked")].map((i) => i.value);
  if (!pays.length) { etat("Choisissez au moins un pays d’achat.", [], true); return; }
  localStorage.setItem("carbitrage-pays", JSON.stringify(pays));
  const type = $("r-type").value, origine = $("r-origine").value, choix = $("r-marque").value;
  const marques = choix === "*" ? marquesDuType(type, origine) : marquesDuType(type).filter((m) => String(m.id) === choix);
  if (!marques.length) { etat("Choisissez une origine ou une marque.", [], true); return; }
  const modele = marques.length === 1 ? marques[0].modeles.find((x) => String(x.id) === $("r-modele").value) : null;
  const criteres = {
    categorie: type, marques: marques.slice(0, 25).map((m) => m.id), modele: modele ? modele.id : null, pays,
    annee_min: entier($("r-annee").value), km_max: entier($("r-km").value), prix_max: entier($("r-prix").value),
    carburant: $("r-carburant").value || null, boite: $("r-boite").value || null,
    carrosserie: $("r-carrosserie").value || null,
  };
  const id = Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 10);
  const titre = (marques.length > 1 ? `${nomOrigine(origine)} · toutes marques`
    : [marques[0].nom, modele && modele.nom].filter(Boolean).join(" "))
    + [$("r-carrosserie").value && $("r-carrosserie").selectedOptions[0].text,
      $("r-carburant").value && $("r-carburant").selectedOptions[0].text.toLowerCase(), $("r-boite").value && "boîte " + $("r-boite").value]
      .filter(Boolean).map((x) => " · " + x).join("")
    + (criteres.annee_min ? " · " + criteres.annee_min + "+" : "");
  $("lancer").disabled = true;
  try {
    const r = await fetch(`${API}/actions/workflows/recherche.yml/dispatches`, {
      method: "POST", headers: entetes(),
      body: JSON.stringify({ ref: BRANCHE_CODE, inputs: { id, criteres: JSON.stringify(criteres) } }),
    });
    if (r.status === 401 || r.status === 403 || r.status === 404) throw new Error("La clé d’accès est refusée par GitHub : vérifiez-la (bouton « Clé d’accès » en haut).");
    if (!r.ok) throw new Error("GitHub n’a pas accepté la recherche (" + r.status + ").");
  } catch (err) {
    $("lancer").disabled = false;
    etat(err.message, [], true);
    return;
  }
  const h = JSON.parse(localStorage.getItem("carbitrage-historique") || "[]");
  localStorage.setItem("carbitrage-historique", JSON.stringify([{ id, titre }, ...h].slice(0, 20)));
  await suivre(id, titre);
  $("lancer").disabled = false;
}

async function suivre(id, titre, enchere = false) {
  if (enchere) return suivreEnchere(id, titre);
  location.hash = "";
  $("accueil-recherche").hidden = true;
  $("entete-resultats").hidden = true;
  $("cartes").replaceChildren();
  const debut = Date.now();
  for (let tour = 0; tour < 300; tour++) {
    const s = Math.round((Date.now() - debut) / 1000);
    etat(`Recherche « ${titre} » en cours sur GitHub… ${Math.floor(s / 60)} min ${String(s % 60).padStart(2, "0")} s`, [el("div", { class: "barre-progres" })]);
    const r = await fetch(`${API}/contents/r/${id}.json?ref=resultats`, { headers: { ...entetes(), Accept: "application/vnd.github.raw+json" }, cache: "no-store" });
    if (r.ok) {
      const resultat = await r.json();
      if (resultat.erreur) { etat(resultat.erreur, [], true); return; }
      etat("");
      if (resultat.mode === "enchere") { location.hash = "#encheres"; afficherConseil(resultat, titre); return; }
      afficherResultat(resultat, titre);
      return;
    }
    if (tour % 4 === 3) {  // la recherche a-t-elle échoué ?
      const runs = await fetch(`${API}/actions/workflows/recherche.yml/runs?per_page=20`, { headers: entetes(), cache: "no-store" }).then((x) => x.ok ? x.json() : null).catch(() => null);
      const run = runs && runs.workflow_runs.find((w) => w.display_title === "Recherche " + id);
      if (run && run.status === "completed" && run.conclusion !== "success") {
        etat("La recherche a échoué sur GitHub.", [el("a", { href: run.html_url, target: "_blank", rel: "noopener", text: "Voir le détail ↗" })], true);
        return;
      }
    }
    await attendre(5000);
  }
  etat("La recherche prend plus de 25 minutes. Réessayez plus tard depuis « Recherches récentes ».", [], true);
}

function afficherResultat(resultat, titre) {
  resultatCourant = resultat;
  $("entete-resultats").hidden = false;
  $("titre-resultats").textContent = titre;
  const fiables = resultat.resultats.filter((a) => a.marge_ht > 0 && !a.a_verifier).length;
  $("resume-resultats").textContent = `${resultat.collectees} annonces trouvées · ${resultat.chiffrees} chiffrées · ${fiables} affaire${fiables > 1 ? "s" : ""} fiable${fiables > 1 ? "s" : ""} avec une marge positive`;
  dessinerResultats();
}

function dessinerResultats() {
  if (!resultatCourant) return;
  const liste = resultatCourant.resultats.filter((a) => voir === "toutes" || (a.marge_ht != null && (voir === "chiffrees" || !a.a_verifier)));
  const vide = voir === "fiables" ? "Aucune affaire fiable : affichez « Chiffrées » pour voir celles à vérifier." : "Aucune annonce chiffrée : affichez « Toutes ».";
  $("cartes").replaceChildren(...(liste.length ? liste.slice(0, 200).map(carte) : [el("p", { class: "vide carte", text: vide })]));
}

// ---------- Conseil d'enchère ----------

function etatEnchere(texte, enfants = [], erreur = false) {
  $("etat-enchere").hidden = !texte;
  $("etat-enchere").className = "carte etat" + (erreur ? " erreur" : "");
  $("etat-enchere").replaceChildren(texte ? el("p", { text: texte }) : "", ...enfants);
}

function remplirMarquesEnchere() {
  const marques = marquesDuType($("e-type").value).slice().sort((a, b) => a.nom.localeCompare(b.nom, "fr"));
  $("e-marque").replaceChildren(el("option", { value: "", text: "Choisissez une marque" }),
    ...marques.map((m) => el("option", { value: m.id, text: m.nom })));
  remplirModelesEnchere();
}

function remplirModelesEnchere() {
  const m = marquesDuType($("e-type").value).find((x) => String(x.id) === $("e-marque").value);
  $("e-modele").disabled = !m;
  $("e-modele").replaceChildren(el("option", { value: "", text: m ? "Choisissez un modèle" : "Choisissez d’abord la marque" }),
    ...(m ? m.modeles.map((x) => el("option", { value: x.id, text: x.nom })) : []));
}

async function lancerEnchere(e) {
  e.preventDefault();
  if (!cle()) { $("dialogue-cle").showModal(); return; }
  const m = marquesDuType($("e-type").value).find((x) => String(x.id) === $("e-marque").value);
  const mod = m && m.modeles.find((x) => String(x.id) === $("e-modele").value);
  if (!mod) { etatEnchere("Choisissez la marque et le modèle du lot.", [], true); return; }
  const annee = entier($("e-annee").value), km = entier($("e-km").value);
  if (!annee || km == null) { etatEnchere("Indiquez l’année de mise en circulation et le kilométrage.", [], true); return; }
  const criteres = {
    mode: "enchere", categorie: $("e-type").value, id_marque: m.id, id_modele: mod.id, marque: m.nom, modele: mod.nom,
    version: $("e-version").value.trim(), annee, km, carburant: $("e-carburant").value || null, boite: $("e-boite").value || null,
    tva: $("e-tva").value, marge_visee: $("e-marge").value, frais_pct: $("e-frais-pct").value, frais_fixes: $("e-frais-fixes").value,
    transport: $("e-transport").value, preparation: $("e-preparation").value,
  };
  const id = Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 10);
  const titre = `Enchère · ${m.nom} ${mod.nom} ${annee} · ${km.toLocaleString("fr-FR")} km`;
  $("lancer-enchere").disabled = true;
  try {
    const r = await fetch(`${API}/actions/workflows/recherche.yml/dispatches`, {
      method: "POST", headers: entetes(),
      body: JSON.stringify({ ref: BRANCHE_CODE, inputs: { id, criteres: JSON.stringify(criteres) } }),
    });
    if (r.status === 401 || r.status === 403 || r.status === 404) throw new Error("La clé d’accès est refusée par GitHub : vérifiez-la (bouton « Clé d’accès » en haut).");
    if (!r.ok) throw new Error("GitHub n’a pas accepté le calcul (" + r.status + ").");
  } catch (err) {
    $("lancer-enchere").disabled = false;
    etatEnchere(err.message, [], true);
    return;
  }
  const h = JSON.parse(localStorage.getItem("carbitrage-historique") || "[]");
  localStorage.setItem("carbitrage-historique", JSON.stringify([{ id, titre, enchere: true }, ...h].slice(0, 20)));
  await suivreEnchere(id, titre);
  $("lancer-enchere").disabled = false;
}

async function suivreEnchere(id, titre) {
  location.hash = "#encheres";
  $("accueil-enchere").hidden = true;
  $("conseil").replaceChildren();
  const debut = Date.now();
  for (let tour = 0; tour < 200; tour++) {
    const s = Math.round((Date.now() - debut) / 1000);
    etatEnchere(`Estimation « ${titre} » en cours sur GitHub… ${Math.floor(s / 60)} min ${String(s % 60).padStart(2, "0")} s`, [el("div", { class: "barre-progres" })]);
    const r = await fetch(`${API}/contents/r/${id}.json?ref=resultats`, { headers: { ...entetes(), Accept: "application/vnd.github.raw+json" }, cache: "no-store" });
    if (r.ok) {
      const resultat = await r.json();
      if (resultat.erreur) { etatEnchere(resultat.erreur, [], true); return; }
      etatEnchere("");
      afficherConseil(resultat, titre);
      return;
    }
    if (tour % 4 === 3) {
      const runs = await fetch(`${API}/actions/workflows/recherche.yml/runs?per_page=20`, { headers: entetes(), cache: "no-store" }).then((x) => x.ok ? x.json() : null).catch(() => null);
      const run = runs && runs.workflow_runs.find((w) => w.display_title === "Recherche " + id);
      if (run && run.status === "completed" && run.conclusion !== "success") {
        etatEnchere("Le calcul a échoué sur GitHub.", [el("a", { href: run.html_url, target: "_blank", rel: "noopener", text: "Voir le détail ↗" })], true);
        return;
      }
    }
    await attendre(5000);
  }
  etatEnchere("Le calcul prend trop de temps. Réessayez depuis « Recherches récentes ».", [], true);
}

function afficherConseil(r, titre) {
  $("accueil-enchere").hidden = true;
  const l = r.lot, f = l.frais, rv = r.revente, mp = r.marges_a_la_prudente;
  const tvaMarge = l.tva_sur_marge;
  const precision = { fine: "fine", moyenne: "moyenne", large: "large : prudence" }[rv.precision] || rv.precision;
  const bloc = (libelle, valeur, detail, fort) => el("div", { class: "carte", style: "padding: 20px; display: flex; flex-direction: column; gap: 6px" + (fort ? "; border: 2px solid var(--marge)" : "") },
    el("span", { class: "muted", style: "font-size: 13px", text: libelle }),
    el("span", { class: "display num", style: `font-size: ${fort ? 36 : 26}px` + (fort ? "; color: var(--marge)" : ""), text: valeur }),
    detail ? el("span", { class: "muted", style: "font-size: 13px; line-height: 1.5", text: detail }) : null);
  const conseil = r.enchere_max_prudente > 0
    ? `Ne dépassez pas ${eur(r.enchere_max_prudente)} HT d’adjudication : même si la revente se fait au bas de la fourchette, vous gardez au moins ${eur(l.marge_visee)} HT de marge.`
    : `Avec ces frais, la marge visée de ${eur(l.marge_visee)} HT n’est pas atteignable sur ce lot : passez votre tour ou baissez la marge visée.`;
  $("conseil").replaceChildren(el("div", { style: "display: flex; flex-direction: column; gap: 20px" },
    el("div", { style: "display: flex; flex-direction: column; gap: 8px" },
      el("h1", { class: "display", text: titre }),
      el("p", { class: "muted", style: "font-size: 14px", text: (tvaMarge ? "Lot en TVA sur marge" : "Lot à TVA récupérable") + ` · frais acheteur ${String(+(f.pourcentage * 100).toFixed(2)).replace(".", ",")} % + ${eur(f.fixes)} · transport ${eur(f.transport)}` + (f.preparation ? ` · remise en état ${eur(f.preparation)}` : "") })),
    el("div", { class: "grille" },
      bloc("Enchère max conseillée (HT)", eur(r.enchere_max_prudente), "Prix d’adjudication à ne pas dépasser, frais de salle en plus.", true),
      bloc("Enchère max si revente au prix probable", eur(r.enchere_max_probable), "Plus risqué : suppose une revente au milieu de la fourchette."),
      bloc("Revente estimée en France (TTC)", eur(rv.prix), `Fourchette ${eur(rv.bas)} – ${eur(rv.haut)} · précision ${precision} · ${rv.references} annonces françaises` + (rv.ventes_calage ? ` · calée sur ${rv.ventes_calage} ventes réelles` : ""))),
    el("p", { class: "carte", style: "padding: 16px 20px; font-size: 15px; line-height: 1.6", text: conseil }),
    r.enchere_max_prudente > 0 ? tableF(`Si vous l’emportez à ${eur(r.enchere_max_prudente)}`, [
      ligneF("Adjudication", r.enchere_max_prudente, null),
      ligneF("Frais acheteur", r.enchere_max_prudente * f.pourcentage + f.fixes, null, "TVA sur les frais récupérable"),
      ligneF("Transport et remise en état", f.transport + f.preparation, null),
    ], r.cout_a_la_prudente, "Coût de revient HT", false, ["Montant", ""]) : null,
    r.enchere_max_prudente > 0 ? el("div", { class: "grille" },
      bloc("Marge si revente au bas de la fourchette", eur(mp.bas), eur(rv.bas) + " TTC"),
      bloc("Marge si revente au prix probable", eur(mp.prix), eur(rv.prix) + " TTC"),
      bloc("Marge si revente au haut de la fourchette", eur(mp.haut), eur(rv.haut) + " TTC")) : null,
    el("p", { class: "note", text: tvaMarge
      ? "TVA sur marge : TVA due sur (revente − adjudication). Par prudence, les frais acheteur ne sont pas ajoutés à la base d’achat. Carte grise refacturée au client."
      : "TVA récupérable : la salle facture la TVA sur l’adjudication et les frais, vous la déduisez ; TVA à 20 % sur le prix total à la revente. Carte grise refacturée au client." })));
}

// ---------- Lots des salles de vente (VPauto) ----------

let salle = { lots: [] };
let voirLots = "bons";

// Prix VPauto frais de vente inclus (TTC si TVA récupérable) : plafond = revente basse
// − 1,2 × (transport + remise en état + marge) − frais de dossier TTC, le même dans les deux
// régimes de TVA (voir carbitrage.enchere.vpauto_lots).
function plafondLot(l) {
  const n = (id, d) => { const x = entier($(id).value); return x == null ? d : x; };
  const x = n("e-transport", 250) + n("e-preparation", 0) + n("e-marge", 2000);
  return Math.max(0, Math.floor((l.revente.bas - 1.2 * x - (l.frais_dossier || 200)) / 100) * 100);
}

function carteLot(l) {
  const max = plafondLot(l);
  const estime = l.statut === "estimation";
  const verdict = l.douteux ? ["badge", "état à vérifier"]
    : l.a_verifier ? ["badge", "à vérifier"]
    : estime ? (max >= l.prix_haut ? ["badge fiable", "bonne affaire"] : max >= l.prix_bas ? ["badge", "à surveiller"] : ["badge neutre", "trop cher"])
      : (max > l.prix_bas ? ["badge fiable", "marge possible"] : ["badge neutre", "trop cher"]);
  const date = l.date_vente ? new Date(l.date_vente + "T12:00").toLocaleDateString("fr-FR", { weekday: "short", day: "numeric", month: "short" }) : null;
  return el("article", { class: "annonce carte" },
    el("a", { class: "visuel", href: l.url, target: "_blank", rel: "noopener noreferrer" }, photo(l),
      el("span", { class: "drapeau", text: date ? "Vente " + date : "VPauto" })),
    el("div", { class: "corps" },
      el("div", { style: "display: flex; flex-direction: column; gap: 3px" },
        el("b", { text: `${l.marque.replace("Mercedes-Benz", "Mercedes")} ${l.titre.split(/\s+/).slice(0, 7).join(" ")}` }),
        el("small", { class: "muted", text: `${l.annee} · ${l.km.toLocaleString("fr-FR")} km${l.energie ? " · " + l.energie : ""}${l.tva_recuperable ? " · TVA récupérable" : l.tva_recuperable === false ? " · sans TVA" : ""}` })),
      el("div", { class: "chiffres" },
        el("div", {}, el("span", { class: "muted", text: estime ? "Estimation VPauto" : "Mise à prix" }),
          el("b", { class: "num", text: estime && l.prix_haut !== l.prix_bas ? `${eur(l.prix_bas)} – ${eur(l.prix_haut).replace(" €", "")} €` : eur(l.prix_bas) }),
          el("small", { class: "muted", text: "frais de vente inclus" })),
        el("div", {}, el("span", { class: "muted", text: "Revente FR TTC" }),
          el("b", { class: "num", text: eur(l.revente.prix) }),
          el("small", { class: "muted num", text: `${eur(l.revente.bas)} – ${eur(l.revente.haut)}` }),
          l.cote_salle ? el("small", { class: "muted num", text: `cote VPauto ${eur(l.cote_salle)}` }) : null)),
      el("div", { class: "pied" },
        el("div", { style: "display: flex; flex-direction: column; gap: 2px" },
          el("span", { class: "muted", style: "font-size: 12px", text: "Enchère max conseillée" }),
          el("span", { class: "marge num" + (max > l.prix_bas ? "" : " negative"), text: eur(max) }),
          el("small", { class: "muted", text: `frais de vente inclus, + ${eur(l.frais_dossier || 200)} de dossier déduits` })),
        el("div", { class: "badges" }, el("span", { class: verdict[0], title: l.observations || "", text: verdict[1] }))),
      l.observations ? el("small", { class: "muted", style: "font-size: 12px; line-height: 1.5", text: "Observations : " + l.observations }) : null,
      el("div", { class: "actions" }, el("a", { href: l.url, target: "_blank", rel: "noopener noreferrer", text: "Voir le lot ↗" }))));
}

function afficherLots() {
  const liste = salle.lots.map((l) => [l, plafondLot(l)])
    .filter(([l, max]) => voirLots === "tous" || (!l.douteux && !l.a_verifier && max > l.prix_bas))
    .sort((a, b) => (b[1] - b[0].prix_haut) - (a[1] - a[0].prix_haut));
  const bons = salle.lots.filter((l) => !l.douteux && !l.a_verifier && plafondLot(l) > l.prix_bas).length;
  $("resume-lots").textContent = salle.lots.length
    ? `${salle.lots.length} lots chiffrés · ${bons} où votre enchère max dépasse ${"l’estimation ou la mise à prix"} · mis à jour le ${new Date(salle.genere_le).toLocaleString("fr-FR", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" })}`
    : "Aucun lot chiffré pour le moment : la liste se met à jour deux fois par jour.";
  $("cartes-lots").replaceChildren(...liste.slice(0, 150).map(([l]) => carteLot(l)));
}

const aVenir = (l) => !l.date_vente || l.date_vente >= new Date().toISOString().slice(0, 10);

async function chargerLots() {
  try {
    let r = await fetch(`https://raw.githubusercontent.com/${DEPOT}/resultats/encheres.json`, { cache: "no-store" }).catch(() => null);
    if (!r || !r.ok || location.hostname === "localhost") r = await fetch("data/encheres.json", { cache: "no-store" });
    if (r.ok) salle = await r.json();
    salle.lots = salle.lots.filter(aVenir);  // ventes déjà passées retirées
  } catch (e) { /* liste vide */ }
  afficherLots();
}

// ---------- Affaires du moment ----------

let moment = { affaires: [], recherches: [] };

function filtresMoment() {
  return {
    type: $("f-type").value, origine: $("f-origine").value, marque: $("f-marque").value, modele: $("f-modele").value,
    carburant: $("f-carburant").value, boite: $("f-boite").value, pays: $("f-pays").value, achat: entier($("f-achat").value), marge: entier($("f-marge").value), fiables: $("f-fiables").checked,
  };
}

const trie = (liste) => [...new Set(liste)].sort((x, y) => x.localeCompare(y, "fr"));

// Les listes Marque et Modèle ne proposent que ce qui existe pour les choix au-dessus.
function listesMoment() {
  const type = $("f-type").value, origine = $("f-origine").value, marque = $("f-marque").value, modele = $("f-modele").value;
  const base = moment.affaires.filter((a) => (!type || a.categorie === type) && (!origine || a.origine === origine));
  const marques = trie(base.map((a) => a.marque));
  $("f-marque").replaceChildren(el("option", { value: "", text: "Toutes les marques" }), ...marques.map((m) => el("option", { value: m, text: m })));
  $("f-marque").value = marques.includes(marque) ? marque : "";
  const modeles = $("f-marque").value ? trie(base.filter((a) => a.marque === $("f-marque").value).map((a) => a.modele)) : [];
  $("f-modele").disabled = !modeles.length;
  $("f-modele").replaceChildren(el("option", { value: "", text: "Tous les modèles" }), ...modeles.map((m) => el("option", { value: m, text: m })));
  $("f-modele").value = modeles.includes(modele) ? modele : "";
}

function afficherMoment() {
  const f = filtresMoment();
  const rows = moment.affaires.filter((a) =>
    (!f.type || a.categorie === f.type) && (!f.origine || a.origine === f.origine) && (!f.marque || a.marque === f.marque)
    && (!f.modele || a.modele === f.modele) && (!f.pays || a.pays === f.pays)
    && (!f.carburant || carburantDe(a) === f.carburant) && (!f.boite || boiteDe(a) === f.boite)
    && (f.achat == null || a.achat_ht <= f.achat) && (f.marge == null || a.marge_ht >= f.marge) && (!f.fiables || !a.a_verifier));
  const total = moment.recherches.reduce((s, r) => s + r.collectees, 0);
  $("resume").textContent = `${rows.length} affaire${rows.length > 1 ? "s" : ""} · ${total.toLocaleString("fr-FR")} annonces analysées`;
  $("vide").hidden = rows.length > 0;
  $("cartes-moment").replaceChildren(...rows.slice(0, 120).map(carte));
}

async function chargerMoment() {
  try {
    // Les affaires sont mises à jour par la collecte sur la branche « resultats » ;
    // data/affaires.json sert aux essais en local.
    let r = await fetch(`https://raw.githubusercontent.com/${DEPOT}/resultats/affaires.json`, { cache: "no-store" }).catch(() => null);
    if (!r || !r.ok || location.hostname === "localhost") r = await fetch("data/affaires.json", { cache: "no-store" });
    if (!r.ok) throw new Error(r.status);
    moment = await r.json();
  } catch (e) {
    $("resume").textContent = "Les affaires du moment ne sont pas encore disponibles.";
    return;
  }
  for (const a of moment.affaires) a.origine = origineDe(a.marque);
  const origines = new Set(moment.affaires.map((a) => a.origine));
  for (const o of catalogue.origines.filter((x) => origines.has(x.id))) $("f-origine").append(el("option", { value: o.id, text: o.nom }));
  listesMoment();
  for (const p of [...new Set(moment.affaires.map((a) => a.pays))].sort()) $("f-pays").append(el("option", { value: p, text: PAYS[p] || p }));
  const d = new Date(moment.mis_a_jour);
  $("maj").textContent = "Collecte automatique du " + d.toLocaleDateString("fr-FR") + " à " + d.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" }) + ".";
  afficherMoment();
}

// ---------- Fiche ----------

function ligneF(libelle, ht, ttc, detail) {
  return el("tr", {}, el("th", { scope: "row" }, libelle, detail ? el("span", { class: "ttc", text: " · " + detail }) : null),
    el("td", { class: "d num", text: typeof ht === "string" ? ht : eur(ht, 2) }),
    el("td", { class: "d ttc num", text: ttc == null ? "" : eur(ttc, 2) }));
}

function tableF(titre, lignes, total, totalLibelle, couleur, colonnes = ["HT", "TTC"]) {
  return el("div", {}, el("h2", { text: titre }),
    el("table", { class: "f" },
      el("thead", {}, el("tr", {}, el("th", { scope: "col", style: "width: 60%", text: "Poste" }),
        el("th", { scope: "col", class: "d", style: "width: 20%", text: colonnes[0] }), el("th", { scope: "col", class: "d ttc", style: "width: 20%", text: colonnes[1] }))),
      el("tbody", {}, lignes),
      el("tfoot", {}, el("tr", {}, el("th", { scope: "row", text: totalLibelle }),
        el("td", { class: "d num", style: couleur ? `color: ${total > 0 ? "var(--marge)" : "var(--negatif)"}` : null, text: eur(total, 2) }), el("td", {})))));
}

function afficherFiche(a, retour) {
  const pays = PAYS[a.pays] || a.pays;
  const regime = REGIMES[a.regime] || [a.regime, ""];
  const pct = a.revente_ht ? Math.round((a.marge_ht / a.revente_ht) * 100) : null;
  const caract = [moisAn(a.immat), a.km.toLocaleString("fr-FR") + " km", a.energie, a.boite, a.kw ? a.kw + " kW" : null].filter(Boolean).join(" · ");
  const tauxFR = a.revente_ht && a.regime !== "marge" ? a.tva_due / a.revente_ht : 0.2;
  const intraUE = a.regime === "recuperable" && a.pays !== "FR";
  const tauxPays = intraUE && a.achat_ht ? Math.round((a.prix_annonce / a.achat_ht - 1) * 1000) / 10 : null;
  const pctFR = Math.round(tauxFR * 100);
  const achatDetail = intraUE ? `facturé HT par le vendeur · annonce ${eur(a.prix_annonce)} TTC, TVA ${({ DE: "allemande", BE: "belge", NL: "néerlandaise", IT: "italienne", AT: "autrichienne", ES: "espagnole", LU: "luxembourgeoise" })[a.pays] || "du pays"} ${String(tauxPays).replace(".", ",")} % retirée`
    : a.regime === "marge" ? "prix payé, pas de TVA récupérable" : null;
  const cout = tableF("Coût de revient", [
    ligneF("Achat HT", a.achat_ht, null, achatDetail),
    intraUE ? ligneF(`Autoliquidation TVA ${pctFR} %`, 0, null,
      `${eur(a.achat_ht * tauxFR, 2)} due et déductible sur la même déclaration`) : null,
    ligneF(`Transport ${pays} → France`, a.transport_ht, a.transport_ht * 1.2),
    ligneF("Documents", a.documents_ht, a.documents_ht * 1.2),
    ligneF("Douane", a.douane, null, a.regime !== "import" ? "achat UE" : null),
  ], a.cout_revient_ht, "Total");
  const revente = tableF("Revente en France", [
    ligneF("Prix de revente estimé TTC", a.revente_ttc, null),
    ligneF(a.regime === "marge" ? "TVA sur la marge" : `TVA collectée ${pctFR} %`, "− " + eur(a.tva_due, 2), null,
      a.regime === "marge" ? "calculée sur (revente TTC − achat)" : "sur le prix total"),
    ligneF("Prix de revente HT", a.revente_ht, null),
    ligneF("Coût de revient HT", "− " + eur(a.cout_revient_ht, 2), null),
  ], a.marge_ht, "Marge nette HT", true, ["Montant", ""]);

  $("vue-fiche").replaceChildren(el("div", { class: "fiche" },
    el("a", { href: retour, class: "muted", style: "font-size: 14px; text-decoration: none", text: "← Retour aux résultats" }),
    el("div", { class: "fiche-haut" },
      el("div", { class: "fiche-photo" }, photo(a)),
      el("div", { style: "flex: 1 1 360px; display: flex; flex-direction: column; gap: 10px; min-width: 0" },
        el("span", { class: "muted", style: "font-size: 13px", text: `${pays} · ${a.vendeur_pro ? "vendeur professionnel" : "particulier"} · AutoScout24` }),
        el("h1", { class: "display", text: nomCourt(a) }),
        el("span", { style: "font-size: 16px; color: var(--ink-2)", text: caract }),
        el("div", { class: "fiche-marge" },
          el("span", { class: "muted", style: "font-size: 13px", text: "Marge nette estimée" }),
          el("span", { class: "marge num" + (a.marge_ht > 0 ? "" : " negative"), text: eur(a.marge_ht) + " HT" }),
          a.marge_min_ht != null ? el("span", { class: "num", style: "font-size: 15px; color: var(--ink-2)", text: `Fourchette probable : ${eur(a.marge_min_ht)} à ${eur(a.marge_max_ht)} HT` }) : null,
          pct != null ? el("span", { class: "muted", style: "font-size: 13px", text: `${pct} % du prix de revente HT` }) : null))),
    el("div", { class: "fiche-corps" },
      el("section", { class: "carte fiche-calcul" }, cout, revente),
      el("aside", { class: "fiche-cote" },
        el("a", { class: "btn noir", href: a.url, target: "_blank", rel: "noopener noreferrer", text: "Voir l’annonce d’origine ↗" }),
        el("div", { class: "carte bloc" }, el("span", { class: "titre", text: "Régime de TVA" }),
          el("span", { class: "display", style: "font-size: 22px", text: regime[0] }), el("p", { text: regime[1] })),
        el("div", { class: "carte bloc" }, el("span", { class: "titre", text: `Revente estimée · précision ${a.precision}` }),
          el("p", { text: a.comparables >= 20
            ? `Cote calculée sur ${a.comparables} annonces françaises du modèle, selon l’âge, le kilométrage, la puissance, l’énergie, la boîte et la version, pour une vente par un professionnel${a.ventes_calage ? `, puis calée sur ${a.ventes_calage} ventes réelles observées en France` : ""}. Fourchette probable : ${eur(a.revente_bas)} à ${eur(a.revente_haut)} TTC (8 prix réels sur 10 tombent dedans).`
            : `Médiane de ${a.comparables} annonces françaises du même modèle (${a.precision === "fine" ? "puissance ±10 %, même boîte, même finition" : a.precision === "moyenne" ? "puissance ±20 %, même boîte" : "même énergie, sans distinction de version"}, année ±1, kilométrage proche). Fourchette : ${eur(a.revente_bas)} à ${eur(a.revente_haut)} TTC.` })),
        el("div", { class: "carte bloc", style: "gap: 14px" }, el("span", { class: "titre", text: "Refacturé au client · hors TVA" }),
          el("div", { class: "ligne" }, el("span", { class: "muted", text: "Carte grise" }), el("span", { class: "num", text: eur(a.carte_grise, 2) })),
          el("div", { class: "ligne" }, el("span", { class: "muted", text: "Malus" }), el("span", { class: "num", text: eur(a.malus, 2) })),
          el("div", { class: "ligne total" }, el("span", { text: "Prix total client" }), el("span", { class: "num", text: eur(a.prix_client_ttc, 2) + " TTC" }))),
        (a.a_verifier_pourquoi || []).length ? el("div", { class: "carte bloc", style: "background: #FDF6EC; border-color: #F3E3C9" },
          el("span", { class: "titre", style: "color: #8A4A07", text: "Pourquoi « à vérifier »" }),
          el("ul", { class: "alertes" }, a.a_verifier_pourquoi.map((t) => el("li", { text: t })))) : null,
        a.alertes.length ? el("div", { class: "carte bloc" },
          el("span", { class: "titre", text: "À savoir" }),
          el("ul", { class: "alertes", style: "color: var(--ink-2)" }, a.alertes.map((t) => el("li", { text: t })))) : null,
        el("p", { class: "note", style: "text-align: center", text: "Montants indicatifs : barèmes en cours de validation." })))));
}

// ---------- Navigation ----------

let derniereVue = "#";

function route() {
  const h = location.hash;
  const m = h.match(/^#fiche=([a-f0-9]+)$/);
  const tous = [...(resultatCourant ? resultatCourant.resultats : []), ...moment.affaires];
  const a = m && tous.find((x) => x.id === m[1] && x.marge_ht != null);
  const vueMoment = !a && h === "#moment";
  const vueEncheres = !a && h === "#encheres";
  if (!m) derniereVue = h || "#";
  $("vue-fiche").hidden = !a;
  $("vue-recherche").hidden = !!a || vueMoment || vueEncheres;
  $("vue-moment").hidden = !vueMoment;
  $("vue-encheres").hidden = !vueEncheres;
  $("onglet-recherche").className = !vueMoment && !vueEncheres ? "actif" : "";
  $("onglet-moment").className = vueMoment ? "actif" : "";
  $("onglet-encheres").className = vueEncheres ? "actif" : "";
  if (a) { afficherFiche(a, derniereVue); window.scrollTo(0, 0); }
}

async function chargerCatalogue() {
  try {
    const r = await fetch("catalogue.json");
    if (r.ok) catalogue = await r.json();
  } catch (e) { /* le formulaire restera vide : message ci-dessous */ }
  if (!catalogue.origines.length) etat("La liste des marques n’a pas pu être chargée. Rechargez la page.", [], true);
  remplirOrigines();
  remplirMarquesEnchere();
}

async function demarrer() {
  remplirPays();
  historique();
  $("r-type").addEventListener("change", remplirOrigines);
  $("r-origine").addEventListener("change", remplirMarques);
  $("r-marque").addEventListener("change", remplirModeles);
  $("form-recherche").addEventListener("submit", lancer);
  $("e-type").addEventListener("change", remplirMarquesEnchere);
  $("e-marque").addEventListener("change", remplirModelesEnchere);
  $("form-enchere").addEventListener("submit", lancerEnchere);
  $("form-enchere").addEventListener("input", (e) => { if (["e-marge", "e-transport", "e-preparation"].includes(e.target.id)) afficherLots(); });
  for (const b of document.querySelectorAll("[data-lots]")) b.addEventListener("click", () => {
    voirLots = b.dataset.lots;
    for (const x of document.querySelectorAll("[data-lots]")) x.setAttribute("aria-pressed", String(x === b));
    afficherLots();
  });
  for (const b of document.querySelectorAll("[data-voir]")) b.addEventListener("click", () => {
    voir = b.dataset.voir;
    for (const x of document.querySelectorAll("[data-voir]")) x.setAttribute("aria-pressed", String(x === b));
    dessinerResultats();
  });
  $("filtres").addEventListener("input", (e) => { if (["f-type", "f-origine", "f-marque"].includes(e.target.id)) listesMoment(); afficherMoment(); });
  $("filtres").addEventListener("reset", () => setTimeout(() => { listesMoment(); afficherMoment(); }));
  $("filtres").addEventListener("submit", (e) => e.preventDefault());
  $("ouvrir-cle").addEventListener("click", () => { $("cle").value = cle(); $("dialogue-cle").showModal(); });
  $("dialogue-cle").addEventListener("close", () => {
    if ($("dialogue-cle").returnValue === "ok") localStorage.setItem("carbitrage-cle", $("cle").value.trim());
  });
  window.addEventListener("hashchange", route);
  route();
  await chargerCatalogue();
  await chargerMoment();
  route();
  await chargerLots();
}

demarrer();
