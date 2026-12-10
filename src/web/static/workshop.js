import { $, esc, download, toast, confirmAction } from "./ui.js";
const labels = {
  skills: "Abilità",
  statuses: "Stati",
  passives: "Passive",
  zones: "Zone",
  scenarios: "Scenari",
  id: "Identificatore",
  name: "Nome",
  description: "Descrizione",
  side: "Squadre coinvolte",
  max_distance: "Distanza massima",
  requires_alive: "Solo unità vive",
  area: "Area",
  shape: "Forma",
  radius: "Raggio",
  effects: "Effetti",
  cost_ap: "Costo AP",
  type: "Tipo",
  power: "Potenza (%)",
  element: "Elemento",
  on: "Destinatari",
  effect: "Effetto",
  max_hp_percent: "HP massimi (%)",
  status_id: "Stato",
  zone_id: "Zona",
  amount: "Quantità",
  modifiers: "Modificatori",
  stat: "Statistica",
  op: "Operazione",
  value: "Valore",
  periodic: "Effetti periodici",
  turns: "Durata in turni",
  consumed_by: "Consumato da",
  condition: "Condizione",
  subject: "Soggetto",
  percent: "Percentuale",
  skill_id: "Abilità",
  reactions: "Reazioni",
  trigger: "Quando",
  to: "Destinatario",
  once_per_turn: "Una volta per turno",
  on_enter: "Entrando nella zona",
  on_stay: "Fine turno nella zona",
  move_cost: "Costo movimento",
  board: "Campo",
  width: "Larghezza",
  height: "Altezza",
  obstacles: "Ostacoli",
  units: "Unità",
  team: "Squadra",
  position: "Posizione",
  stats: "Statistiche",
  max_hp: "HP massimi",
  current_hp: "HP iniziali",
  current_ap: "AP iniziali",
  max_ap: "AP massimi",
  ap_per_turn: "AP per turno",
  attack: "Attacco",
  defence: "Difesa",
  speed: "Velocità",
  movement_range: "Movimento",
  crit_chance: "Probabilità critico (%)",
  boss: "Boss",
  zone: "Zona",
  schema: "Versione formato",
};
const effectDefaults = {
  damage: { type: "damage", power: 100, element: "physical" },
  max_hp_damage: { type: "max_hp_damage", max_hp_percent: 10, element: "physical" },
  heal: { type: "heal", max_hp_percent: 25 },
  lose_hp: { type: "lose_hp", max_hp_percent: 10 },
  apply_status: { type: "apply_status", status_id: "", turns: 2 },
  remove_status: { type: "remove_status", status_id: "" },
  gain_ap: { type: "gain_ap", amount: 1 },
  create_zone: { type: "create_zone", zone_id: "", turns: 3 },
};
// Effects that act on cells: in a skill they always go to "cells", and only
// skills can have them.
const cellEffects = ["create_zone"];
const onDefaults = {
  units: { type: "units", side: ["enemy"], requires_alive: true },
  user: { type: "user" },
  cells: { type: "cells" },
};
const skillEffect = (type) => ({
  on: structuredClone(cellEffects.includes(type) ? onDefaults.cells : onDefaults.units),
  effect: structuredClone(effectDefaults[type]),
});
// A modifier's condition: absent (null) or one of these objects.
const conditionDefaults = {
  hp_below: { type: "hp_below", subject: "bearer", percent: 50 },
  has_status: { type: "has_status", subject: "other", status_id: "" },
  skill_is: { type: "skill_is", skill_id: "attack" },
};
// A reaction of a passive: its effects go to the bearer or the other unit.
const reactionEffect = (type) => ({
  to: "bearer",
  effect: structuredClone(effectDefaults[type]),
});
const newReaction = () => ({
  trigger: "hit_dealt",
  condition: null,
  effects: [reactionEffect("gain_ap")],
  once_per_turn: false,
});
const stats = {
  max_hp: 30,
  movement_range: 3,
  attack: 10,
  defence: 2,
  speed: 10,
  max_ap: 3,
  ap_per_turn: 1,
  fire_resistance: 0,
  ice_resistance: 0,
  lightning_resistance: 0,
  wind_resistance: 0,
  crit_chance: 0,
};
const newUnit = (id = "unit_1", team = "player", x = 1, y = 1) => ({
  id,
  team,
  position: { x, y },
  stats: { ...stats },
  current_hp: 30,
  current_ap: 3,
  boss: false,
  skills: [],
  passives: [],
});
function template(kind) {
  const base = { schema: 1, id: "", name: "", description: "" };
  if (kind === "skills")
    return {
      ...base,
      max_distance: 1,
      area: { shape: "point", radius: 0 },
      effects: [skillEffect("damage")],
      cost_ap: 0,
    };
  if (kind === "statuses")
    return {
      ...base,
      modifiers: [],
      periodic: [],
      consumed_by: null,
    };
  if (kind === "zones")
    return { ...base, on_enter: [], on_stay: [], move_cost: 1 };
  if (kind === "passives") return { ...base, modifiers: [], reactions: [] };
  return {
    ...base,
    board: { width: 6, height: 6, obstacles: [] },
    units: [newUnit("unit_1"), newUnit("unit_2", "opponent", 4, 4)],
    zones: [],
  };
}
const choices = {
  team: ["player", "opponent"],
  element: ["physical", "fire", "ice", "lightning", "wind"],
  shape: ["point", "ball", "cross"],
  op: ["add", "multiply"],
  consumed_by: ["", "hit_received", "hit_dealt"],
  side: ["self", "ally", "enemy"],
  subject: ["bearer", "other"],
  to: ["bearer", "other"],
  trigger: ["battle_start", "hit_dealt", "hit_received"],
};
const effectArrays = ["effects", "periodic", "on_enter", "on_stay"];
export class Workshop {
  constructor({ api, updated, start, getRevision }) {
    Object.assign(this, { api, updated, start, getRevision });
    this.kind = "skills";
    this.catalog = null;
    this.draft = null;
    this.dirty = false;
    this.isNew = true;
    this.editable = true;
    this.pending = false;
    // Board editor: "obstacle", or the index of the unit being placed.
    this.tool = "obstacle";
    $("content-tabs").innerHTML = Object.entries(labels)
      .filter(([k]) => ["skills", "statuses", "passives", "zones", "scenarios"].includes(k))
      .map(([key, label]) => `<button data-kind="${key}">${label}</button>`)
      .join("");
    $("content-tabs")
      .querySelectorAll("button")
      .forEach((b) => (b.onclick = () => this.changeKind(b.dataset.kind)));
    $("content-search").oninput = () => this.renderLibrary();
    $("new-content").onclick = () => this.newDraft();
    $("duplicate").onclick = () => this.duplicate();
    $("save-content").onclick = () => this.save();
    $("try-content").onclick = () => this.tryScenario();
    $("delete-content").onclick = () => this.remove();
    $("download-content").onclick = () => {
      try {
        download((this.readDraft().id || "draft") + ".json", this.draft);
      } catch (e) {
        this.error(e);
      }
    };
    $("code-mode").onchange = () => {
      try {
        if (!$("code-mode").checked) this.readJson();
        else $("json-editor").value = JSON.stringify(this.draft, null, 2);
        this.renderForm();
      } catch (e) {
        $("code-mode").checked = true;
        this.error(e);
      }
    };
    $("json-editor").oninput = () => {
      this.dirty = true;
    };
    $("import-content").onclick = () => $("import-file").click();
    $("import-file").onchange = async (e) => {
      const file = e.target.files[0];
      e.target.value = "";
      if (!file || !(await this.canDiscard())) return;
      try {
        if (file.size > 1_000_000) throw new Error("Il file supera 1 MB.");
        const data = JSON.parse(await file.text());
        if (!data || typeof data !== "object" || Array.isArray(data))
          throw new Error("Il file deve contenere un oggetto JSON.");
        this.openDraft(data, true, true);
        toast("Bozza importata. Il salvataggio verifica il contenuto.");
      } catch (error) {
        this.error(error);
      }
    };
  }
  setCatalog(catalog) {
    this.catalog = catalog;
    this.renderLibrary();
  }
  async canDiscard() {
    if (this.pending) return false;
    return (
      !this.dirty ||
      (await confirmAction(
        "Scartare le modifiche?",
        "La bozza non salvata verrà sostituita.",
      ))
    );
  }
  async changeKind(kind) {
    if (kind === this.kind) return;
    if (!(await this.canDiscard())) return;
    this.kind = kind;
    this.draft = null;
    this.dirty = false;
    $("content-search").value = "";
    this.renderLibrary();
    this.renderEditor();
  }
  renderLibrary() {
    if (!this.catalog) return;
    $("content-tabs")
      .querySelectorAll("button")
      .forEach((b) =>
        b.classList.toggle("active", b.dataset.kind === this.kind),
      );
    const query = $("content-search").value.toLowerCase();
    const items = this.catalog[this.kind].filter((i) =>
      (i.data.name + " " + i.data.id).toLowerCase().includes(query),
    );
    $("library-list").innerHTML =
      items
        .map(
          (i) =>
            `<button class="library-item ${this.draft?.id === i.data.id ? "active" : ""}" data-id="${esc(i.data.id)}"><strong>${esc(i.data.name)}</strong><small>${esc(i.data.id)} · ${i.editable ? "PERSONALE" : "PROGETTO"}</small></button>`,
        )
        .join("") ||
      '<p class="log-empty">Nessun contenuto. Crea il primo.</p>';
    $("library-list")
      .querySelectorAll("button")
      .forEach(
        (b) =>
          (b.onclick = async () => {
            if (!(await this.canDiscard())) return;
            const item = this.catalog[this.kind].find(
              (i) => i.data.id === b.dataset.id,
            );
            this.openDraft(item.data, false, item.editable);
          }),
      );
  }
  openDraft(data, isNew, editable) {
    this.draft = structuredClone(data);
    this.originalId = data.id;
    this.isNew = isNew;
    this.editable = editable;
    this.dirty = isNew;
    this.tool = "obstacle";
    $("code-mode").checked = false;
    $("editor-error").textContent = "";
    this.renderEditor();
    this.renderLibrary();
  }
  async newDraft() {
    if (await this.canDiscard())
      this.openDraft(template(this.kind), true, true);
  }
  duplicate() {
    if (this.pending) return;
    try {
      const draft = structuredClone(this.readDraft());
      let id = draft.id + "_copy";
      let n = 2;
      while (this.catalog[this.kind].some((i) => i.data.id === id))
        id = draft.id + "_copy_" + n++;
      draft.id = id;
      draft.name += " · copia";
      this.openDraft(draft, true, true);
      toast("Copia pronta da modificare.");
    } catch (e) {
      this.error(e);
    }
  }
  renderEditor() {
    $("editor-body").hidden = !this.draft;
    $("editor-empty").hidden = !!this.draft;
    $("editor-kind").textContent = labels[this.kind].toUpperCase();
    $("editor-title").textContent = this.draft?.name || "Un nuovo contenuto";
    $("editor-origin").textContent = !this.draft
      ? ""
      : this.isNew
        ? "BOZZA"
        : this.editable
          ? "PERSONALE"
          : "PROGETTO · SOLA LETTURA";
    $("save-content").disabled = !this.editable || this.pending;
    $("delete-content").hidden = this.isNew || !this.editable;
    $("try-content").hidden = this.kind !== "scenarios";
    $("save-note").textContent = this.editable
      ? "Le modifiche entrano in battaglia al prossimo avvio."
      : "Duplica questo contenuto per modificarlo e salvarlo nella tua raccolta.";
    if (this.draft) this.renderForm();
  }
  readJson() {
    const data = JSON.parse($("json-editor").value);
    if (!data || typeof data !== "object" || Array.isArray(data))
      throw new Error("La definizione deve essere un oggetto JSON.");
    this.draft = data;
  }
  readDraft() {
    if ($("code-mode").checked) this.readJson();
    return this.draft;
  }
  error(error) {
    $("editor-error").textContent = error.message;
    toast(error.message, true);
  }
  renderForm() {
    const code = $("code-mode").checked;
    $("json-label").hidden = !code;
    $("content-form").hidden = code;
    $("json-editor").readOnly = !this.editable;
    if (code) return;
    $("content-form").replaceChildren();
    this.objectFields(this.draft, $("content-form"), [], true);
    $("content-form")
      .querySelectorAll("input,select,textarea,button")
      .forEach((el) => {
        if (!this.editable) el.disabled = true;
      });
  }
  options(key, path) {
    if (key === "status_id")
      return ["", ...this.catalog.statuses.map((i) => i.data.id)];
    if (["zone_id", "zone"].includes(key))
      return ["", ...this.catalog.zones.map((i) => i.data.id)];
    if (key === "stat") return this.catalog.stats;
    if (key === "skill_id") return this.catalog.skills.map((i) => i.data.id);
    if (key === "condition" || (key === "type" && path.at(-1) === "condition"))
      return ["", ...Object.keys(conditionDefaults)];
    if (choices[key]) return choices[key];
    if (key === "type" && path.at(-1) === "on") return Object.keys(onDefaults);
    if (key === "type" && path.some((p) => effectArrays.includes(p)))
      return Object.keys(effectDefaults).filter(
        (k) => path.includes("effects") || !cellEffects.includes(k),
      );
    return null;
  }
  changed() {
    this.dirty = true;
    $("editor-error").textContent = "";
    if (this.boardEl?.isConnected) this.renderBoard();
  }
  objectFields(object, container, path, root = false) {
    const grid = document.createElement("div");
    grid.className = "fields-grid";
    container.append(grid);
    for (const [key, value] of Object.entries(object)) {
      if (key === "schema") continue;
      const p = [...path, key];
      // Positions and obstacles of a scenario are edited on the board grid.
      if (this.kind === "scenarios") {
        if (key === "obstacles" && path.join() === "board") continue;
        if (key === "position" && path[0] === "units") continue;
      }
      if (Array.isArray(value)) {
        this.arrayField(object, key, container, p);
        continue;
      }
      if (value !== null && typeof value === "object") {
        const details = document.createElement("details");
        details.className = "object-block";
        // the two halves of a skill effect are its content: show them
        details.open = root || ["on", "effect"].includes(key);
        const summary = document.createElement("summary");
        summary.textContent = labels[key] || key;
        details.append(summary);
        this.objectFields(value, details, p);
        if (this.kind === "scenarios" && root && key === "board")
          this.boardEditor(details);
        container.append(details);
        continue;
      }
      const label = document.createElement("label");
      label.className = "field";
      const name = document.createElement("span");
      name.textContent = labels[key] || key;
      label.append(name);
      let input;
      const options = this.options(key, path);
      if (options) {
        input = document.createElement("select");
        const all = [
          ...new Set([...options, ...(value !== null ? [value] : [])]),
        ];
        for (const option of all)
          input.add(new Option(option === "" ? "Nessuno" : option, option));
        input.value = value ?? "";
      } else if (key === "description") {
        input = document.createElement("textarea");
        input.value = value ?? "";
        label.style.gridColumn = "1 / -1";
      } else {
        input = document.createElement("input");
        input.type =
          typeof value === "boolean"
            ? "checkbox"
            : typeof value === "number" || ["turns", "current_hp", "current_ap"].includes(key)
              ? "number"
              : "text";
        if (input.type === "checkbox") input.checked = value;
        else input.value = value ?? "";
        if (value === null)
          input.placeholder = key === "turns" ? "Illimitata" : "Automatico";
      }
      input.setAttribute(
        "aria-label",
        [...path.map((p) => labels[p] || p), labels[key] || key].join(" / "),
      );
      if (key === "id" && !path.length && !this.isNew) input.readOnly = true;
      input.addEventListener(key === "type" ? "change" : "input", () => {
        const next =
          input.type === "checkbox"
            ? input.checked
            : input.type === "number"
              ? input.value === ""
                ? null
                : Number(input.value)
              : input.value === "" && key === "consumed_by"
                ? null
                : input.value;
        // choosing a condition type replaces the whole condition; "" removes it
        if (key === "condition" || (key === "type" && path.at(-1) === "condition")) {
          const owner =
            key === "condition"
              ? object
              : path.slice(0, -1).reduce((o, k) => o[k], this.draft);
          owner.condition = next ? structuredClone(conditionDefaults[next]) : null;
          this.changed();
          this.renderForm();
          return;
        }
        const defaults = path.at(-1) === "on" ? onDefaults : effectDefaults;
        if (key === "type" && defaults[next]) {
          for (const k of Object.keys(object)) delete object[k];
          Object.assign(object, structuredClone(defaults[next]));
          this.pairSkillEffect(path, next);
          this.changed();
          this.renderForm();
          return;
        }
        object[key] = next;
        this.changed();
        if (!path.length && key === "name")
          $("editor-title").textContent = next || "Un nuovo contenuto";
      });
      label.append(input);
      grid.append(label);
    }
  }
  // Keep a skill effect valid when one half changes: cell effects go only to
  // cells, and cells receive only cell effects.
  pairSkillEffect(path, type) {
    if (path[0] !== "effects" || path.length !== 3) return;
    const item = this.draft.effects[path[1]];
    if (path[2] === "effect") {
      const toCells = cellEffects.includes(type);
      if (toCells !== (item.on.type === "cells"))
        item.on = structuredClone(toCells ? onDefaults.cells : onDefaults.units);
    } else if ((type === "cells") !== cellEffects.includes(item.effect.type)) {
      item.effect = structuredClone(
        effectDefaults[type === "cells" ? "create_zone" : "damage"],
      );
    }
  }
  boardEditor(container) {
    const section = document.createElement("section");
    section.className = "board-editor";
    container.append(section);
    this.boardEl = section;
    this.renderBoard();
  }
  // Click a unit to pick it, then an empty cell to move it there. With the
  // obstacle tool, a click on a free cell adds or removes an obstacle.
  renderBoard() {
    const board = this.draft.board;
    const units = this.draft.units ?? [];
    const width = Math.max(0, Math.min(Number(board.width) || 0, 40));
    const height = Math.max(0, Math.min(Number(board.height) || 0, 40));
    const at = (list, x, y) =>
      list.findIndex((p) => p && p.x === x && p.y === y);
    const unitAt = (x, y) => at(units.map((u) => u.position), x, y);
    const inside = (p) => p && p.x >= 0 && p.y >= 0 && p.x < width && p.y < height;
    if (typeof this.tool === "number" && !units[this.tool])
      this.tool = "obstacle";

    const tools = document.createElement("div");
    tools.className = "board-tools";
    const tool = (label, value, className = "") => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = `board-tool ${className} ${this.tool === value ? "active" : ""}`;
      b.textContent = label;
      b.disabled = !this.editable;
      b.onclick = () => {
        this.tool = value;
        this.renderBoard();
      };
      tools.append(b);
    };
    tool("▦ Ostacoli", "obstacle");
    units.forEach((u, i) =>
      tool(
        (u.team === "opponent" ? "◆ " : "◇ ") +
          (u.id || "unità " + (i + 1)) +
          (inside(u.position) ? "" : " · fuori campo"),
        i,
        u.team === "opponent" ? "opponent" : "player",
      ),
    );

    const grid = document.createElement("div");
    grid.className = "board-grid";
    grid.style.gridTemplateColumns = `repeat(${width}, minmax(0, 1fr))`;
    for (let y = 0; y < height; y++)
      for (let x = 0; x < width; x++) {
        const cell = document.createElement("button");
        cell.type = "button";
        cell.className = "board-cell";
        cell.disabled = !this.editable;
        const u = unitAt(x, y);
        const obstacle = at(board.obstacles ?? [], x, y);
        let name = `Cella ${x}, ${y}`;
        if (u >= 0) {
          const unit = units[u];
          cell.classList.add(unit.team === "opponent" ? "opponent" : "player");
          if (this.tool === u) cell.classList.add("active");
          cell.textContent = unit.team === "opponent" ? "◆" : "◇";
          name += " · " + (unit.id || "unità " + (u + 1));
          cell.onclick = () => {
            this.tool = u;
            this.renderBoard();
          };
        } else {
          if (obstacle >= 0) {
            cell.classList.add("obstacle");
            name += " · ostacolo";
          }
          cell.onclick = () => this.placeOn(x, y, obstacle);
        }
        cell.title = name;
        cell.setAttribute("aria-label", name);
        grid.append(cell);
      }

    const hint = document.createElement("p");
    hint.className = "field-help";
    hint.textContent =
      this.tool === "obstacle"
        ? "Clicca una cella libera per aggiungere o togliere un ostacolo. Clicca un'unità per spostarla."
        : `Clicca una cella libera per spostare ${units[this.tool].id || "l'unità"}.`;
    this.boardEl.replaceChildren(tools, grid, hint);
  }
  freeCell() {
    const { board, units } = this.draft;
    const taken = [...(board.obstacles ?? []), ...units.map((u) => u.position)];
    for (let y = 0; y < board.height; y++)
      for (let x = 0; x < board.width; x++)
        if (!taken.some((p) => p && p.x === x && p.y === y)) return [x, y];
    return [0, 0];
  }
  placeOn(x, y, obstacle) {
    const board = this.draft.board;
    if (this.tool === "obstacle") {
      board.obstacles ??= [];
      if (obstacle >= 0) board.obstacles.splice(obstacle, 1);
      else board.obstacles.push({ x, y });
    } else {
      if (obstacle >= 0) {
        toast("La cella è occupata da un ostacolo.", true);
        return;
      }
      this.draft.units[this.tool].position = { x, y };
    }
    this.changed();
  }
  arrayField(object, key, container, path) {
    const array = object[key],
      section = document.createElement("section"),
      head = document.createElement("div");
    head.className = "array-header";
    const title = document.createElement("span");
    title.textContent = (labels[key] || key) + " · " + array.length;
    head.append(title);
    const controls = document.createElement("div");
    controls.className = "array-controls";
    let select = null;
    if (
      effectArrays.includes(key) ||
      ["skills", "passives"].includes(key) ||
      key === "side"
    ) {
      select = document.createElement("select");
      select.setAttribute("aria-label", "Aggiungi a " + (labels[key] || key));
      const options = effectArrays.includes(key)
        ? Object.keys(effectDefaults).filter(
            // only a skill's own effects can act on cells
            (k) => (key === "effects" && path.length === 1) || !cellEffects.includes(k),
          )
        : ["skills", "passives"].includes(key)
          ? this.catalog[key].map((i) => i.data.id)
          : choices.side;
      options.forEach((o) => select.add(new Option(o, o)));
      controls.append(select);
    }
    const add = document.createElement("button");
    add.textContent = "＋ Aggiungi";
    add.className = "quiet";
    add.type = "button";
    add.onclick = () => {
      let value;
      if (key === "effects" && path[0] === "reactions")
        value = reactionEffect(select.value);
      else if (key === "effects") value = skillEffect(select.value);
      else if (effectArrays.includes(key)) {
        value = structuredClone(effectDefaults[select.value]);
      } else if (key === "units") {
        let n = array.length + 1;
        while (array.some((u) => u.id === "unit_" + n)) n++;
        value = newUnit("unit_" + n, "player", ...this.freeCell());
      } else if (key === "obstacles") value = { x: 0, y: 0 };
      else if (key === "zones")
        value = {
          position: { x: 0, y: 0 },
          zone: this.catalog.zones[0]?.data.id || "",
          turns: null,
        };
      else if (key === "modifiers")
        value = { stat: "attack", op: "add", value: 1, condition: null };
      else if (key === "reactions") value = newReaction();
      else if (select) {
        if (!select.value) return;
        value = select.value;
        if (array.includes(value)) return;
      } else value = "";
      array.push(value);
      this.changed();
      this.renderForm();
    };
    controls.append(add);
    head.append(controls);
    section.append(head);
    array.forEach((item, index) => {
      const wrap = document.createElement("div");
      wrap.className = "array-item";
      const bar = document.createElement("div");
      bar.className = "array-item-head";
      const text = document.createElement("span");
      text.textContent =
        typeof item === "object"
          ? `${String(index + 1).padStart(2, "0")} · ${item.id || item.type || item.effect?.type || item.trigger || labels[key] || key}`
          : item;
      bar.append(text);
      const buttons = document.createElement("div");
      if (index > 0) {
        const up = document.createElement("button");
        up.textContent = "↑";
        up.title = "Sposta prima";
        up.onclick = () => {
          [array[index - 1], array[index]] = [array[index], array[index - 1]];
          this.changed();
          this.renderForm();
        };
        buttons.append(up);
      }
      const remove = document.createElement("button");
      remove.textContent = "Rimuovi ×";
      remove.className = "quiet danger";
      remove.onclick = () => {
        array.splice(index, 1);
        this.changed();
        this.renderForm();
      };
      buttons.append(remove);
      bar.append(buttons);
      wrap.append(bar);
      if (item && typeof item === "object") {
        const details = document.createElement("details");
        details.open = key !== "units";
        const summary = document.createElement("summary");
        summary.textContent = key === "units" ? "Configura unità" : "Parametri";
        details.append(summary);
        this.objectFields(item, details, [...path, index]);
        wrap.append(details);
      }
      section.append(wrap);
    });
    container.append(section);
  }
  async save() {
    if (this.pending) return;
    try {
      const draft = this.readDraft();
      this.pending = true;
      $("save-content").disabled = true;
      const result = await this.api("save", {
        kind: this.kind,
        draft,
        is_new: this.isNew,
        revision: this.getRevision(),
      });
      this.updated(result.catalog);
      this.isNew = false;
      this.editable = true;
      this.originalId = draft.id;
      this.dirty = false;
      this.renderEditor();
      toast("Salvato in user/" + this.kind + "/" + draft.id + ".json");
    } catch (e) {
      this.error(e);
    } finally {
      this.pending = false;
      $("save-content").disabled = !this.editable;
    }
  }
  async tryScenario() {
    if (this.pending) return;
    try {
      const draft = this.readDraft();
      if (
        !(await confirmAction(
          "Provare questo scenario?",
          "La battaglia corrente verrà sostituita. La bozza può essere provata anche senza salvarla.",
        ))
      )
        return;
      this.pending = true;
      const result = await this.api("start", {
        draft,
        revision: this.getRevision(),
      });
      this.start(result);
    } catch (e) {
      this.error(e);
    } finally {
      this.pending = false;
    }
  }
  async remove() {
    if (
      this.pending ||
      !(await confirmAction(
        "Eliminare questo contenuto?",
        "Verrà eliminato solo il file personale. I contenuti che lo usano potrebbero diventare non validi. La battaglia in corso resta invariata.",
      ))
    )
      return;
    try {
      this.pending = true;
      const result = await this.api("delete", {
        kind: this.kind,
        id: this.originalId,
        revision: this.getRevision(),
      });
      this.draft = null;
      this.dirty = false;
      this.updated(result.catalog);
      this.renderEditor();
      toast("Contenuto eliminato.");
    } catch (e) {
      this.error(e);
    } finally {
      this.pending = false;
    }
  }
}
