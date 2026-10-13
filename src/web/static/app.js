import { Arena, Sound } from "./arena.js";
import { Workshop } from "./workshop.js";
import { $, esc, download, toast, confirmAction } from "./ui.js";
let token = null,
  snapshot = null,
  catalog = null,
  selected = null,
  mode = "inspect",
  busy = false,
  previewSerial = 0,
  previewTimer,
  fast = false;
const sound = new Sound();
const reducedQuery = matchMedia("(prefers-reduced-motion: reduce)");
let reduced = reducedQuery.matches;
const arena = new Arena($("board"), cellClick, hoverCell);
const workshop = new Workshop({
  api,
  updated: updateCatalog,
  start: (result) => {
    apply(result);
    showView("arena");
  },
  getRevision: () => snapshot?.revision ?? 0,
});
async function api(operation, data = {}) {
  const response = await fetch("/api/" + operation, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { "X-Session": token } : {}),
    },
    body: JSON.stringify(data),
  });
  let result;
  try {
    result = await response.json();
  } catch {
    throw new Error(
      "Il server non risponde. Verifica che sia in esecuzione e ricarica la pagina.",
    );
  }
  if (!response.ok)
    throw new Error(
      typeof result.detail === "string"
        ? result.detail
        : "Richiesta non valida. Ricarica la pagina e riprova.",
    );
  return result;
}
function updateCatalog(value) {
  catalog = value;
  workshop.setCatalog(value);
  const current = snapshot?.battle?.scenario.id;
  $("scenario").replaceChildren();
  if (!value.scenarios.length) {
    const o = new Option("Nessuno scenario", "");
    $("scenario").add(o);
  }
  for (const item of value.scenarios)
    $("scenario").add(new Option(item.data.name, item.data.id));
  if (current) {
    if (!value.scenarios.some((i) => i.data.id === current))
      $("scenario").add(
        new Option(snapshot.battle.scenario.name + " · bozza", current),
      );
    $("scenario").value = current;
  }
  $("catalog-errors").textContent = value.errors.length
    ? value.errors.join("\n\n")
    : "Nessun errore nei contenuti.";
}
function apply(result) {
  const previous = snapshot?.battle?.current;
  snapshot = { revision: result.revision, battle: result.battle };
  if (result.catalog) updateCatalog(result.catalog);
  if (!selected || !result.battle?.units.some((u) => u.id === selected))
    selected = result.battle?.current;
  mode = "inspect";
  previewSerial++;
  arena.setBattle(result.battle);
  arena.mode = mode;
  arena.selected = selected;
  render();
  if (
    previous !== result.battle?.current &&
    result.battle &&
    !result.battle.over
  ) {
    $("turn-banner").textContent = "Il turno di " + result.battle.current;
    $("turn-banner").classList.add("visible");
    clearTimeout(apply.timer);
    apply.timer = setTimeout(
      () => $("turn-banner").classList.remove("visible"),
      1500,
    );
    sound.play("turn");
  }
}
function unitName(id) {
  return snapshot.battle.units.find((u) => u.id === id);
}
function hpBar(u) {
  return `<div class="hp-label"><span>HP</span><span>${u.hp} / ${u.max_hp}</span></div><div class="health"><i style="width:${Math.max(0, Math.min(100, (u.hp / u.max_hp) * 100))}%"></i></div>`;
}
// One diamond per point of max AP, filled for the ones the unit has.
function apPips(u) {
  const pips = Array.from(
    { length: u.max_ap },
    (_, i) => `<i class="${i < u.ap ? "full" : ""}"></i>`,
  ).join("");
  return `<span class="ap-pips" role="img" aria-label="${u.ap} su ${u.max_ap} AP" title="${u.ap} / ${u.max_ap} AP">${pips}</span>`;
}
// Stats where a higher value is worse for the unit.
const lowerIsBetter = ["incoming_damage"];
// The current value of a stat, and its base when a modifier changed it.
function statValue(u, key) {
  const now = u.stats[key],
    base = u.base_stats[key];
  if (now === base) return `<strong>${now}</strong>`;
  const good = now > base !== lowerIsBetter.includes(key);
  return `<strong class="${good ? "buffed" : "debuffed"}" title="Base ${base}">${now}</strong> <span class="stat-base">${now > base ? "▲" : "▼"} base ${base}</span>`;
}
function render() {
  const b = snapshot?.battle;
  $("empty-arena").hidden = !!b;
  $("scenario").disabled = busy || !catalog?.scenarios.length;
  $("restart").disabled = busy || !b;
  $("end-turn").disabled = busy || !b || b.over;
  $("export-log").disabled = !b;
  $("outcome").hidden = !b?.over;
  $("actor-name").textContent = b?.current ?? "—";
  $("turn-label").textContent = b
    ? `TURNO ${String(b.turn).padStart(2, "0")}`
    : "PREPARAZIONE";
  $("unit-count").textContent = b
    ? String(b.units.length).padStart(2, "0")
    : "";
  if (!b) {
    $("roster").replaceChildren();
    $("actions").replaceChildren();
    $("inspector").innerHTML = "<p>Crea uno scenario per cominciare.</p>";
    $("hint").textContent = "L’officina è pronta per i tuoi contenuti.";
    return;
  }
  const current = unitName(b.current);
  $("resources").innerHTML =
    `${b.turn_state.has_moved ? "○" : "●"} Movimento &nbsp; ${b.turn_state.has_acted ? "○" : "●"} Azione<br><span class="ap-line">${apPips(current)}<span>${current.ap} / ${current.max_ap} AP</span></span>`;
  $("roster").innerHTML = ["player", "opponent"]
    .map(
      (team) =>
        `<div class="team-heading ${team}">${team === "player" ? "SQUADRA I" : "SQUADRA II"}</div>` +
        b.units
          .filter((u) => u.team === team)
          .map(
            (u) =>
              `<button class="unit-card ${team} ${u.id === b.current ? "current" : ""} ${u.id === selected ? "selected" : ""} ${!u.alive ? "ko" : ""}" data-unit="${esc(u.id)}" aria-label="Ispeziona ${esc(u.id)}"><div class="unit-line"><span class="unit-emblem">${u.boss ? "♜" : "◇"}</span><div style="min-width:0"><div class="unit-name">${esc(u.id)}</div><small>${!u.alive ? "KO · ostacolo" : u.id === b.current ? "IN AZIONE" : `${apPips(u)} · ${u.statuses.length} stati`}</small></div></div>${hpBar(u)}</button>`,
          )
          .join(""),
    )
    .join("");
  $("roster")
    .querySelectorAll("[data-unit]")
    .forEach((el) => (el.onclick = () => inspect(el.dataset.unit)));
  $("timeline").innerHTML = b.timeline
    .map(
      (id, i) =>
        `<button class="timeline-unit ${unitName(id).team}" data-unit="${esc(id)}" title="${i + 1}. ${esc(id)} · previsione a stato invariato" aria-label="${i + 1}. ${esc(id)}">${esc(id.slice(0, 2).toUpperCase())}</button>`,
    )
    .join("");
  $("timeline")
    .querySelectorAll("button")
    .forEach((el) => (el.onclick = () => inspect(el.dataset.unit)));
  $("actions").innerHTML =
    `<button class="action-card ${mode === "move" ? "active" : ""}" data-action="move" ${busy || !b.moves.length ? "disabled" : ""}><span class="action-top"><span class="glyph">⌁</span><span>M</span></span><strong>Movimento</strong></button>` +
    current.skills
      .map((id, i) => {
        const s = b.skills[id];
        const glyph = s.effects.some(({ effect: e }) => e.type === "heal")
          ? "✧"
          : s.effects.some(({ effect: e }) => e.type === "create_zone")
            ? "▧"
            : s.effects.some(({ effect: e }) => e.type.includes("status"))
              ? "◉"
              : "⟡";
        return `<button class="action-card ${mode === id ? "active" : ""}" data-action="${esc(id)}" ${busy || !b.aims[id]?.length ? "disabled" : ""} title="${esc(s.summary)}"><span class="action-top"><span class="glyph">${glyph}</span><span>${s.cost_ap} AP · ${i < 9 ? i + 1 : "—"}</span></span><strong>${esc(s.name)}</strong></button>`;
      })
      .join("");
  $("actions")
    .querySelectorAll("[data-action]")
    .forEach((el) => (el.onclick = () => setMode(el.dataset.action)));
  const skill = !busy && !b.over && b.skills[mode];
  $("hint").innerHTML = skill
    ? (skill.description
        ? `<span class="hint-description">${esc(skill.description)}</span>`
        : "") + esc(skill.summary)
    : busy
      ? "La battaglia prende forma…"
      : b.over
        ? "Battaglia conclusa. Puoi ispezionare le unità o ricominciare."
        : mode === "move"
          ? "Scegli una cella illuminata. Il percorso viene calcolato dal motore."
          : "Ispeziona una pedina oppure scegli movimento o un’abilità.";
  renderInspector();
  renderLog();
  $("board-access").innerHTML =
    b.units
      .map(
        (u) =>
          `<button data-unit="${esc(u.id)}">${esc(u.id)}, ${u.team}, cella ${u.position.x}, ${u.position.y}, ${u.hp} su ${u.max_hp} HP</button>`,
      )
      .join("") +
    (mode === "inspect"
      ? ""
      : (mode === "move" ? b.moves : b.aims[mode] || [])
          .map(
            (p) =>
              `<button data-cell="${p.x},${p.y}">Cella ${p.x}, ${p.y}</button>`,
          )
          .join(""));
  $("board-access")
    .querySelectorAll("[data-unit]")
    .forEach((el) => (el.onclick = () => inspect(el.dataset.unit)));
  $("board-access")
    .querySelectorAll("[data-cell]")
    .forEach(
      (el) =>
        (el.onclick = () => {
          const [x, y] = el.dataset.cell.split(",").map(Number);
          cellClick({ x, y });
        }),
    );
  if (b.over) {
    $("outcome").innerHTML =
      `<span class="empty-symbol">${b.winner ? "✧" : "◇"}</span><span class="eyebrow">BATTAGLIA CONCLUSA</span><h2>${b.winner ? `Vince la squadra ${b.winner === "player" ? "I" : "II"}.` : "Un ultimo respiro. Pareggio."}</h2><p>Ogni battaglia è un nuovo esperimento.</p><button class="primary" id="again">Torna al primo turno ↻</button><button class="quiet" id="inspect-result">Esamina il campo</button>`;
    $("again").onclick = reset;
    $("inspect-result").onclick = () => ($("outcome").hidden = true);
  }
}
function renderInspector() {
  const u = snapshot?.battle?.units.find((u) => u.id === selected);
  if (!u) return;
  $("inspector").className = u.team;
  $("inspector").innerHTML =
    `<div class="inspector-portrait"><span class="portrait-glyph">${u.boss ? "♜" : "◇"}</span></div><div><h2>${esc(u.id)}</h2><div class="identity">SQUADRA ${u.team === "player" ? "I" : "II"} · ${u.alive ? `CELLA ${u.position.x}, ${u.position.y}` : "KO · OSTACOLO"}${u.boss ? " · BOSS" : ""}</div>${hpBar(u)}<div class="hp-label"><span>PUNTI AZIONE</span><span>${u.ap} / ${u.max_ap}</span></div>${apPips(u)}</div><div class="stat-grid">${[
      ["attack", "Attacco"],
      ["defence", "Difesa"],
      ["speed", "Velocità"],
      ["movement_range", "Movimento"],
    ]
      .map(
        ([key, name]) =>
          `<div><small>${name}</small>${statValue(u, key)}</div>`,
      )
      .join(
        "",
      )}</div><div><span class="eyebrow">STATI ATTIVI</span><p>${u.statuses.length ? u.statuses.map((s) => `<span class="tag status-tag" title="${esc(s.text)}">${esc(s.name)} · ${s.turns ?? "∞"}</span>`).join("") : "Nessuno stato attivo."}</p></div><div><span class="eyebrow">PASSIVE</span><p>${u.passives.length ? u.passives.map((p) => `<span class="tag" title="${esc(p.text)}">${esc(p.name)}</span>`).join("") : "Nessuna passiva."}</p></div><div><span class="eyebrow">ABILITÀ</span><p>${u.skills.map((id) => `<span class="tag" title="${esc(snapshot.battle.skills[id].summary)}">${esc(snapshot.battle.skills[id].name)}</span>`).join("") || "Nessuna abilità assegnata."}</p></div><details><summary>Tutte le statistiche</summary><div class="all-stats">${Object.entries(
      u.stats,
    )
      .map(([key]) => `<span>${esc(key)}</span><span>${statValue(u, key)}</span>`)
      .join("")}</div></details>`;
}
function renderLog() {
  const log = snapshot.battle.log;
  $("log").innerHTML = log.length
    ? log
        .map(
          (e, i) =>
            `<div class="log-entry ${e.type === "DamagedEvent" ? "damage" : ""}"><span class="log-number">${String(i + 1).padStart(3, "0")}</span><span class="log-icon">${e.type === "MovedEvent" ? "↗" : e.type === "DamagedEvent" ? "⟡" : e.type === "HealedEvent" ? "+" : "◇"}</span><span>${esc(e.text)}</span></div>`,
        )
        .join("")
    : '<p class="log-empty">In attesa della prima mossa.</p>';
  $("log").scrollTop = $("log").scrollHeight;
}
function inspect(id) {
  selected = id;
  arena.selected = id;
  render();
}
function setMode(value) {
  if (busy || !snapshot.battle || snapshot.battle.over) return;
  mode = value;
  arena.mode = value;
  arena.preview = [];
  previewSerial++;
  clearTimeout(previewTimer);
  sound.play("select");
  render();
}
async function cellClick(cell) {
  if (busy || !snapshot?.battle) return;
  const b = snapshot.battle;
  const occupant = b.units.find(
    (u) => u.position.x === cell.x && u.position.y === cell.y,
  );
  if (mode === "inspect") {
    if (occupant) inspect(occupant.id);
    return;
  }
  const valid = (mode === "move" ? b.moves : b.aims[mode] || []).some(
    (p) => p.x === cell.x && p.y === cell.y,
  );
  if (!valid) {
    if (occupant) inspect(occupant.id);
    toast("Scegli una delle celle illuminate.");
    return;
  }
  await command({
    action: mode === "move" ? "move" : "skill",
    cell,
    ...(mode !== "move" ? { skill: mode } : {}),
  });
}
function hoverCell(cell) {
  clearTimeout(previewTimer);
  const serial = ++previewSerial;
  arena.preview = [];
  if (!cell || !snapshot?.battle) {
    $("coordinates").textContent = "Trascina per esplorare · Rotella per zoom";
    return;
  }
  $("coordinates").textContent = `CELLA ${cell.x}, ${cell.y}`;
  const zone = snapshot.battle.zones.find(
    (z) => z.position.x === cell.x && z.position.y === cell.y,
  );
  if (zone) $("coordinates").textContent += " · " + zone.name;
  if (mode === "inspect" || busy) return;
  previewTimer = setTimeout(async () => {
    try {
      const result = await api("preview", {
        revision: snapshot.revision,
        cell,
        ...(mode !== "move" ? { skill: mode } : {}),
      });
      if (serial !== previewSerial || busy) return;
      arena.preview = result.cells;
      const damages = Object.entries(result.damage).map(
        ([id, p]) => `${id}: ${p.low}–${p.high} danni`,
      );
      if (damages.length)
        $("hint").textContent =
          damages.join(" · ") + " · Stima senza critici né effetti precedenti.";
    } catch (error) {
      if (serial === previewSerial) toast(error.message, true);
    }
  }, 70);
}
async function command(data) {
  if (busy) return;
  busy = true;
  previewSerial++;
  clearTimeout(previewTimer);
  arena.preview = [];
  render();
  try {
    const result = await api("command", {
      ...data,
      revision: snapshot.revision,
    });
    await arena.animate(result.events, {
      fast,
      reduced,
      sound: (k) => sound.play(k),
    });
    selected = result.battle.current;
    apply(result);
  } catch (error) {
    toast(error.message, true);
    try {
      apply(await api("state"));
    } catch {
      /* Keep the last visible state if disconnected. */
    }
  } finally {
    busy = false;
    render();
  }
}
async function reset() {
  if (busy || !snapshot?.battle) return;
  if (
    !(await confirmAction(
      "Ricominciare lo scenario?",
      "La battaglia corrente e la sua cronaca verranno azzerate. I contenuti salvati restano disponibili.",
    ))
  )
    return;
  busy = true;
  render();
  try {
    apply(await api("reset", { revision: snapshot.revision }));
    arena.resetCamera();
  } catch (e) {
    toast(e.message, true);
  } finally {
    busy = false;
    render();
  }
}
async function showView(view) {
  if (busy) return;
  $("arena-view").hidden = view !== "arena";
  $("workshop-view").hidden = view !== "workshop";
  $("arena-tab").classList.toggle("active", view === "arena");
  $("workshop-tab").classList.toggle("active", view === "workshop");
  if (view === "arena") arena.measure();
  else
    try {
      updateCatalog(await api("catalog"));
    } catch (e) {
      toast(e.message, true);
    }
}
$("arena-tab").onclick = () => showView("arena");
$("workshop-tab").onclick = () => showView("workshop");
$("create-first").onclick = () => showView("workshop");
$("restart").onclick = reset;
$("end-turn").onclick = () => command({ action: "end" });
$("camera").onclick = () => arena.resetCamera();
$("scenario").onchange = async () => {
  const id = $("scenario").value;
  if (!id) return;
  if (
    snapshot.battle?.log.length &&
    !(await confirmAction(
      "Caricare un altro scenario?",
      "La battaglia corrente verrà sostituita.",
    ))
  ) {
    $("scenario").value = snapshot.battle.scenario.id;
    return;
  }
  busy = true;
  render();
  try {
    apply(await api("start", { id, revision: snapshot.revision }));
    arena.resetCamera();
  } catch (e) {
    toast(e.message, true);
  } finally {
    busy = false;
    updateCatalog(catalog);
    render();
  }
};
$("sound").onclick = () => {
  sound.enabled = !sound.enabled;
  $("sound").setAttribute("aria-pressed", String(sound.enabled));
  $("sound").querySelector("span").textContent = sound.enabled
    ? "Audio on"
    : "Audio off";
  sound.play("select");
};
$("settings").onclick = () => $("settings-dialog").showModal();
$("volume").oninput = (e) => (sound.volume = Number(e.target.value) / 100);
$("fast").onchange = (e) => (fast = e.target.checked);
$("reduced").checked = reduced;
function reduce(value) {
  reduced = value;
  arena.reduced = value;
  document.body.classList.toggle("reduced", value);
}
reduce(reduced);
$("reduced").onchange = (e) => reduce(e.target.checked);
reducedQuery.onchange = (e) => {
  $("reduced").checked = e.matches;
  reduce(e.matches);
};
$("toggle-log").onclick = () => {
  const expanded = $("log").classList.toggle("expanded");
  $("toggle-log").textContent = expanded ? "Riduci −" : "Espandi +";
  $("toggle-log").setAttribute("aria-expanded", String(expanded));
};
$("export-log").onclick = () => download("battle-log.json", snapshot);
document.addEventListener("keydown", (e) => {
  if (
    e.target.closest("input,textarea,select,dialog") ||
    document.querySelector("dialog[open]") ||
    $("arena-view").hidden ||
    busy ||
    !snapshot?.battle
  )
    return;
  if (e.key.toLowerCase() === "m") {
    e.preventDefault();
    if (snapshot.battle.moves.length) setMode("move");
  } else if (e.key === "Escape") {
    setMode("inspect");
  } else if (e.key.toLowerCase() === "e" && !snapshot.battle.over) {
    e.preventDefault();
    command({ action: "end" });
  } else if (/^[1-9]$/.test(e.key)) {
    const id = unitName(snapshot.battle.current).skills[Number(e.key) - 1];
    if (snapshot.battle.aims[id]?.length) setMode(id);
  }
});
window.addEventListener("beforeunload", (e) => {
  if (workshop.dirty) {
    e.preventDefault();
    e.returnValue = "";
  }
});
try {
  const result = await api("session");
  token = result.token;
  apply(result);
} catch (error) {
  $("hint").textContent =
    "Connessione non riuscita. Ricarica la pagina per riprovare.";
  toast(error.message, true);
}
