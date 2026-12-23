"use strict";

// Colonnes du tableau.
const COLS = [
  ["fichier", "Fichier"],
  ["numero", "N° commande"],
  ["date", "Date"],
  ["client", "Client"],
  ["total", "Total HT"],
  ["nl", "Lignes"],
  ["offre", "Offre"],
  ["niveau", "Rapprochement"],
  ["score", "Fiabilité"],
  ["alertes", "Alertes"],
  ["", "Détails"]
];

const NIV = {
  confirme: "Confirmé",
  probable: "Probable",
  a_confirmer: "À confirmer",
  aucune: "Aucune offre"
};

// Données conservées dans la page.
const state = {
  rows: [],
  files: [],
  tri: "",
  sens: 1,
  ouverts: new Set(),
  occupe: false
};

// Utilitaires.
const $ = selector => document.querySelector(selector);

const esc = valeur => String(valeur ?? "").replace(
  /[&<>"']/g,
  caractere => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  }[caractere])
);

const montant = valeur => {
  if (valeur == null) return "Non lu";

  const nombre = Number(valeur);
  if (!Number.isFinite(nombre)) return "Non lu";

  return nombre.toLocaleString("fr-FR", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2
  });
};

const client = r => {
  if (r.client && typeof r.client === "object") {
    return r.client.nom || "";
  }
  return r.client || "";
};

const rap = r => r.rapprochement || {};
const score = r => r.fiabilite?.score;
const total = r => r.total_ht;

const alertes = r => [
  ...(r.erreur ? ["Erreur : " + r.erreur] : []),
  ...(r.fiabilite?.alertes || [])
];

const offreTxt = r => {
  const offre = rap(r).offre;
  if (!offre) return "";

  const numero = offre.num_offre ?? offre.num;
  if (numero == null) return "";

  return String(numero) + (
    offre.ed != null ? " éd. " + offre.ed : ""
  );
};

const getValue = {
  fichier: r => r.fichier || "",
  numero: r => r.numero || "",
  date: r => r.date || "",
  client: r => client(r),
  total: r => total(r) ?? -1,
  nl: r => (r.lignes || []).length,
  offre: r => offreTxt(r),
  niveau: r => rap(r).niveau || "",
  score: r => score(r) ?? -1,
  alertes: r => alertes(r).length
};

function showError(message) {
  $("#erreur").textContent = message || "";
  $("#erreur").hidden = !message;
}

function showToast(message) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.add("on");

  clearTimeout(showToast.timer);
  showToast.timer = setTimeout(() => {
    toast.classList.remove("on");
  }, 4200);
}

async function lireReponse(response) {
  let data;

  try {
    data = await response.json();
  } catch {
    throw new Error(
      `Réponse du serveur illisible (HTTP ${response.status}).`
    );
  }

  if (!response.ok) {
    throw new Error(data?.erreur || `Erreur HTTP ${response.status}`);
  }

  return data;
}

// Construction du tableau.
function renderHeader() {
  $("#tete").innerHTML = COLS.map(([cle, libelle]) => {
    if (!cle) return `<th>${libelle}</th>`;

    const actif = state.tri === cle;
    const direction = state.sens > 0 ? "ascending" : "descending";
    const aria = actif ? ` aria-sort="${direction}"` : "";
    const fleche = actif
      ? (state.sens > 0 ? "▲" : "▼")
      : "▲▼";

    return `
      <th${aria}>
        <button data-tri="${cle}">
          ${libelle}<span class="fl">${fleche}</span>
        </button>
      </th>
    `;
  }).join("");
}

function renderRow(r, index) {
  const s = score(r);
  const classeScore = s >= 80
    ? "s-bon"
    : s >= 50 ? "s-moyen" : "s-bas";

  const niveau = rap(r).niveau;
  const listeAlertes = alertes(r);
  const ouvert = state.ouverts.has(index);

  let celluleClient;

  if (client(r)) {
    celluleClient = esc(client(r));

    if (r.client_methode) {
      celluleClient += `
        <div class="petit">par ${esc(r.client_methode)}</div>
      `;
    }
  } else if (r._appris) {
    celluleClient = `
      <span class="appris">${esc(r._appris)} mémorisé</span>
      <div class="petit">Relancez l’analyse pour actualiser le résultat.</div>
    `;
  } else if (r.erreur || !r.texte) {
    celluleClient = `<span class="petit">Client non identifié</span>`;
  } else {
    celluleClient = `
      <span class="petit">Client inconnu</span>
      <div class="apprendre">
        <input
          aria-label="Nom du client pour ${esc(r.fichier)}"
          placeholder="Nom du client"
          data-nom="${index}"
        >
        <button data-app="${index}">Confirmer le client</button>
      </div>
    `;
  }

  const lecture = r.mode
    ? esc(r.mode) + (
        r.mode === "ocr" && r.confiance_ocr != null
          ? `, confiance ${Math.round(r.confiance_ocr * 100)} %`
          : ""
      )
    : "";

  const largeurScore = s == null
    ? 0
    : Math.max(0, Math.min(100, Number(s)));

  const libelleNiveau = r.erreur
    ? "Erreur d’analyse"
    : (NIV[niveau] || niveau || "");

  const classeNiveau = Object.prototype.hasOwnProperty.call(NIV, niveau)
    ? niveau
    : "";

  return `
    <tr class="bc">
      <td class="fich">
        ${esc(r.fichier)}
        <div class="petit">${lecture}</div>
      </td>
      <td class="num">${esc(r.numero)}</td>
      <td class="num">${esc(r.date)}</td>
      <td>${celluleClient}</td>
      <td class="num">${montant(total(r))}</td>
      <td class="num">${(r.lignes || []).length}</td>
      <td class="num">${esc(offreTxt(r))}</td>
      <td>
        ${
          libelleNiveau
            ? `<span class="badge ${classeNiveau}">${esc(libelleNiveau)}</span>`
            : ""
        }
      </td>
      <td>
        ${
          s == null
            ? ""
            : `
              <div class="score ${classeScore}">
                <i><u data-w="${largeurScore}"></u></i>
                <b>${Math.round(s)}</b>
              </div>
            `
        }
      </td>
      <td>
        <div class="puces">
          ${
            listeAlertes.length
              ? listeAlertes.map(a => `<span>${esc(a)}</span>`).join("")
              : `<span class="vide">Aucune alerte</span>`
          }
        </div>
      </td>
      <td>
        <button
          class="det"
          data-det="${index}"
          aria-expanded="${ouvert}"
        >${ouvert ? "Masquer" : "Voir"}</button>
      </td>
    </tr>
    <tr class="detail" ${ouvert ? "" : "hidden"}>
      <td colspan="${COLS.length}">${renderDetails(r)}</td>
    </tr>
  `;
}

function renderDetails(r) {
  const rapprochement = rap(r);
  const lignes = r.lignes || [];
  const candidats = rapprochement.candidats || [];

  const tableauLignes = lignes.length
    ? `
      <table class="mini">
        <tr>
          <th>Qté</th>
          <th>Prix unitaire</th>
          <th>Base</th>
          <th>Montant</th>
        </tr>
        ${
          lignes.map(l => `
            <tr>
              <td class="num">${esc(l.qte)}</td>
              <td class="num">${esc(l.pu)}</td>
              <td class="num">${esc(l.base)}</td>
              <td class="num">${montant(l.montant)}</td>
            </tr>
          `).join("")
        }
      </table>
    `
    : `<span class="petit">Aucune ligne prouvée par l’arithmétique.</span>`;

  const raisons = rapprochement.raisons || [];

  const raisonsHtml = raisons.length
    ? `<ul>${raisons.map(x => `<li>${esc(x)}</li>`).join("")}</ul>`
    : `<span class="petit">Pas de raison fournie.</span>`;

  const candidatsHtml = candidats.length
    ? `
      <ul>
        ${
          candidats.map(c => {
            const offre = c.offre || c;
            const numero = offre.num ?? offre.num_offre;
            const edition = offre.ed;
            const points = c.points ?? c.score;

            const designation = numero != null
              ? esc(numero) + (
                  edition != null ? " éd. " + esc(edition) : ""
                )
              : "Numéro non renseigné";

            return `
              <li>
                ${designation}
                ${
                  points != null
                    ? `<span class="petit">(${esc(points)} points)</span>`
                    : ""
                }
              </li>
            `;
          }).join("")
        }
      </ul>
    `
    : "";

  const offreCitee = r.offre_citee
    ? esc(r.offre_citee.num) + (
        r.offre_citee.ed != null
          ? " éd. " + esc(r.offre_citee.ed)
          : " — édition non précisée"
      )
    : "aucune";

  return `
    <div class="grille">
      <div>
        <h3>Lignes lues</h3>
        ${tableauLignes}
      </div>
      <div>
        <h3>Pourquoi ce rapprochement</h3>
        ${raisonsHtml}
        ${
          candidatsHtml
            ? `<h3 style="margin-top:10px">Candidats classés</h3>${candidatsHtml}`
            : ""
        }
      </div>
      <div>
        <h3>Lecture</h3>
        <div class="petit">
          Durée :
          ${
            r.duree_s != null
              ? Number(r.duree_s).toFixed(1) + " s"
              : "Non disponible"
          }<br>
          Somme des lignes :
          ${
            lignes.length && r.somme_lignes != null
              ? montant(r.somme_lignes)
              : "Non disponible"
          }<br>
          Offre citée : ${offreCitee}
        </div>
      </div>
    </div>
  `;
}

function updateMetrics() {
  const scores = state.rows
    .map(score)
    .filter(s => s != null && Number.isFinite(Number(s)))
    .map(Number);

  const valeurs = {
    n: state.rows.length,
    score: scores.length
      ? Math.round(scores.reduce((a, b) => a + b, 0) / scores.length)
      : 0,
    sur: state.rows.filter(
      r => ["confirme", "probable"].includes(rap(r).niveau)
    ).length,
    agent: state.rows.filter(
      r => r.erreur
        || score(r) == null
        || score(r) < 80
        || ["a_confirmer", "aucune"].includes(rap(r).niveau)
    ).length
  };

  document.querySelectorAll("[data-k]").forEach(element => {
    element.textContent = valeurs[element.dataset.k] ?? 0;
  });
}

function render() {
  renderHeader();

  const lignes = state.rows.map((resultat, index) => ({
    resultat,
    index
  }));

  if (state.tri) {
    const valeur = getValue[state.tri];

    lignes.sort((a, b) => {
      const x = valeur(a.resultat);
      const y = valeur(b.resultat);

      const comparaison = typeof x === "number" && typeof y === "number"
        ? x - y
        : String(x).localeCompare(String(y), "fr", { numeric: true });

      return comparaison * state.sens;
    });
  }

  $("#corps").innerHTML = lignes
    .map(({ resultat, index }) => renderRow(resultat, index))
    .join("");

  $("#vide").hidden = state.rows.length > 0;
  $("#compte").textContent = state.rows.length
    ? `${state.rows.length} BC`
    : "";

  requestAnimationFrame(() => {
    document.querySelectorAll("[data-w]").forEach(element => {
      element.style.width = element.dataset.w + "%";
    });
  });

  updateMetrics();
}

// Sélection des fichiers.
function handleFileSelection(fileList) {
  if (state.occupe) {
    showToast("Attendez la fin de l’analyse avant de choisir un autre lot.");
    return;
  }

  const fichiers = [...fileList];
  const pdfs = fichiers.filter(f => /\.pdf$/i.test(f.name));
  const refuses = fichiers.filter(f => !/\.pdf$/i.test(f.name));

  state.files = pdfs;

  showError(
    refuses.length
      ? "Fichiers ignorés car non PDF : " + refuses.map(f => f.name).join(", ")
      : ""
  );

  $("#liste").innerHTML = pdfs
    .map(f => `<span>${esc(f.name)}</span>`)
    .join("");

  $("#go").disabled = !pdfs.length;
  $("#go").textContent = pdfs.length > 1
    ? `Analyser ${pdfs.length} BC`
    : "Analyser";
}

// Envoi des PDF au serveur.
async function lancerAnalyse() {
  if (state.occupe || !state.files.length) return;

  const formulaire = new FormData();
  state.files.forEach(f => formulaire.append("pdf", f));

  state.occupe = true;
  document.body.classList.add("occupe");
  $("#chrono").hidden = false;
  $("#go").disabled = true;
  $("#fichier").disabled = true;
  $("#aide").textContent = "Analyse en cours, les scans sont plus longs…";
  showError("");

  try {
    const response = await fetch("/analyser", {
      method: "POST",
      body: formulaire
    });

    const data = await lireReponse(response);

    if (!Array.isArray(data)) {
      throw new Error("Le serveur n’a pas renvoyé une liste de résultats.");
    }

    // Conserver chaque analyse, comme le serveur et les exports.
    state.rows.push(...data);

    state.files = [];
    $("#liste").innerHTML = "";
    $("#fichier").value = "";

    render();
    showToast(
      `${data.length} ${data.length > 1 ? "résultats reçus" : "résultat reçu"}`
    );
  } catch (erreur) {
    showError("L’analyse a échoué : " + erreur.message);
  } finally {
    state.occupe = false;
    document.body.classList.remove("occupe");
    $("#chrono").hidden = true;
    $("#fichier").disabled = false;
    $("#go").disabled = !state.files.length;
    $("#go").textContent = state.files.length > 1
      ? `Analyser ${state.files.length} BC`
      : "Analyser";
    $("#aide").textContent =
      "ou cliquez pour les choisir. La durée dépend du document.";
  }
}

// Confirmation humaine du client.
async function confirmerClient(index, bouton) {
  if (state.occupe) {
    showToast("Attendez la fin de l’analyse.");
    return;
  }

  const resultat = state.rows[index];
  if (!resultat) return;

  // La route actuelle retrouve le document par son nom.
  // Refuser un choix ambigu plutôt qu'apprendre sur le mauvais texte.
  const occurrences = state.rows.filter(
    r => r.fichier === resultat.fichier
  ).length;

  if (occurrences > 1) {
    showToast(
      "Plusieurs analyses portent ce nom. Pour apprendre ce client, " +
      "redémarrez le serveur et analysez ce document une seule fois."
    );
    return;
  }

  const saisie = document.querySelector(`[data-nom="${index}"]`);
  const nom = saisie ? saisie.value.trim() : "";

  if (!nom) {
    showToast("Saisissez le nom du client avant de confirmer.");
    return;
  }

  bouton.disabled = true;

  try {
    const response = await fetch("/api/apprendre", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        fichier: resultat.fichier,
        nom
      })
    });

    await lireReponse(response);

    resultat._appris = nom;
    render();

    showToast(
      `${nom} est mémorisé. Relancez l’analyse pour vérifier la reconnaissance.`
    );
  } catch (erreur) {
    showToast("Impossible de mémoriser : " + erreur.message);
  } finally {
    bouton.disabled = false;
  }
}

// Branchement des événements de la page.
function initEvents() {
  $("#fichier").addEventListener("change", evenement => {
    handleFileSelection(evenement.target.files);
  });

  const zone = $("#zone");

  ["dragenter", "dragover"].forEach(nom => {
    zone.addEventListener(nom, evenement => {
      evenement.preventDefault();
      zone.classList.add("survol");
    });
  });

  ["dragleave", "drop"].forEach(nom => {
    zone.addEventListener(nom, evenement => {
      evenement.preventDefault();
      zone.classList.remove("survol");
    });
  });

  zone.addEventListener("drop", evenement => {
    handleFileSelection(evenement.dataTransfer.files);
  });

  $("#go").addEventListener("click", lancerAnalyse);

  document.addEventListener("click", async evenement => {
    const bouton = evenement.target.closest(
      "[data-tri], [data-det], [data-app]"
    );

    if (!bouton) return;

    if (bouton.dataset.tri !== undefined) {
      const cle = bouton.dataset.tri;
      state.sens = state.tri === cle ? -state.sens : 1;
      state.tri = cle;
      render();
      return;
    }

    if (bouton.dataset.det !== undefined) {
      const index = Number(bouton.dataset.det);

      if (state.ouverts.has(index)) {
        state.ouverts.delete(index);
      } else {
        state.ouverts.add(index);
      }

      render();
      return;
    }

    if (bouton.dataset.app !== undefined) {
      await confirmerClient(Number(bouton.dataset.app), bouton);
    }
  });

  document.addEventListener("keydown", evenement => {
    if (
      evenement.key === "Enter"
      && evenement.target.dataset.nom !== undefined
    ) {
      evenement.preventDefault();

      const bouton = document.querySelector(
        `[data-app="${evenement.target.dataset.nom}"]`
      );

      if (bouton) bouton.click();
    }
  });
}

// Démarrage de l'interface.
async function initApp() {
  initEvents();
  render();

  $("#aide").textContent =
    "ou cliquez pour les choisir. La durée dépend du document.";

  fetch("/sante")
    .then(lireReponse)
    .then(data => {
      $("#sante").innerHTML = `
        <span class="pastille">
          ${Number(data.offres).toLocaleString("fr-FR")} offres en lecture seule
        </span>
        <span class="pastille">
          ${esc(data.fiches)} fiches clients
        </span>
      `;
    })
    .catch(() => {
      $("#sante").innerHTML =
        `<span class="pastille ko">Serveur indisponible</span>`;
    });

  // Charger l'historique avant d'autoriser un nouvel envoi.
  state.occupe = true;
  $("#fichier").disabled = true;
  $("#go").disabled = true;

  try {
    const response = await fetch("/api/resultats");
    const data = await lireReponse(response);

    if (!Array.isArray(data)) {
      throw new Error("La liste des résultats est invalide.");
    }

    state.rows = data;
    render();
  } catch (erreur) {
    showError("Chargement des résultats impossible : " + erreur.message);
  } finally {
    state.occupe = false;
    $("#fichier").disabled = false;
    $("#go").disabled = !state.files.length;
  }
}

document.addEventListener("DOMContentLoaded", initApp);