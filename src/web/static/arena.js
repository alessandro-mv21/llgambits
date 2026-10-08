// All geometry below is visual. Reachability, paths and areas come from Python.
export class Arena {
  constructor(canvas, onCell, onHover) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.onCell = onCell;
    this.onHover = onHover;
    this.battle = null;
    this.mode = "inspect";
    this.hover = null;
    this.preview = [];
    this.effects = [];
    this.zoom = 1;
    this.pan = { x: 0, y: 0 };
    this.motion = null;
    this.reduced = false;
    this.selected = null;
    this.resize = new ResizeObserver(() => this.measure());
    this.resize.observe(canvas);
    canvas.addEventListener("pointerdown", (e) => {
      this.down = {
        x: e.clientX,
        y: e.clientY,
        px: this.pan.x,
        py: this.pan.y,
      };
      canvas.setPointerCapture(e.pointerId);
    });
    canvas.addEventListener("pointermove", (e) => {
      if (
        this.down &&
        Math.hypot(e.clientX - this.down.x, e.clientY - this.down.y) > 5
      ) {
        this.dragged = true;
        this.pan = {
          x: this.down.px + e.clientX - this.down.x,
          y: this.down.py + e.clientY - this.down.y,
        };
        return;
      }
      const p = this.cellAt(e);
      if (JSON.stringify(p) !== JSON.stringify(this.hover)) {
        this.hover = p;
        this.onHover(p);
      }
    });
    canvas.addEventListener("pointerup", (e) => {
      if (!this.dragged) {
        const p = this.cellAt(e);
        if (p) this.onCell(p);
      }
      this.down = null;
      this.dragged = false;
    });
    canvas.addEventListener("pointercancel", () => {
      this.down = null;
      this.dragged = false;
    });
    canvas.addEventListener("pointerleave", () => {
      if (!this.down) {
        this.hover = null;
        this.onHover(null);
      }
    });
    canvas.addEventListener(
      "wheel",
      (e) => {
        e.preventDefault();
        this.zoom = Math.max(0.5, Math.min(2.5, this.zoom - e.deltaY * 0.001));
      },
      { passive: false },
    );
    canvas.addEventListener("keydown", (e) => {
      if (!this.battle) return;
      const moves = {
        ArrowUp: [0, -1],
        ArrowDown: [0, 1],
        ArrowLeft: [-1, 0],
        ArrowRight: [1, 0],
      };
      if (moves[e.key]) {
        e.preventDefault();
        const [x, y] = moves[e.key],
          p = this.hover || { x: 0, y: 0 };
        this.hover = {
          x: Math.max(0, Math.min(this.battle.board.width - 1, p.x + x)),
          y: Math.max(0, Math.min(this.battle.board.height - 1, p.y + y)),
        };
        this.onHover(this.hover);
      } else if (e.key === "Enter" && this.hover) {
        e.preventDefault();
        this.onCell(this.hover);
      }
    });
    this.frame = (t) => {
      if (!document.hidden) this.draw(t);
      requestAnimationFrame(this.frame);
    };
    requestAnimationFrame(this.frame);
  }
  measure() {
    const rect = this.canvas.getBoundingClientRect();
    this.w = rect.width;
    this.h = rect.height;
    const dpr = Math.min(devicePixelRatio || 1, 2);
    this.canvas.width = this.w * dpr;
    this.canvas.height = this.h * dpr;
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  resetCamera() {
    this.zoom = 1;
    this.pan = { x: 0, y: 0 };
  }
  setBattle(battle) {
    this.battle = structuredClone(battle);
    this.preview = [];
    this.motion = null;
  }
  project(p, z = 0) {
    const b = this.battle.board;
    const size =
      Math.min(
        (this.w - 65) / (b.width + b.height),
        (this.h - 105) / ((b.width + b.height) * 0.51),
        58,
      ) * this.zoom;
    this.tile = Math.max(2, size);
    return {
      x:
        this.w / 2 + (p.x - p.y - (b.width - b.height) / 2) * size + this.pan.x,
      y:
        this.h * 0.5 +
        (p.x + p.y - (b.width + b.height - 2) / 2) * size * 0.51 -
        z +
        this.pan.y,
    };
  }
  cellAt(e) {
    if (!this.battle) return null;
    const r = this.canvas.getBoundingClientRect();
    const x = e.clientX - r.left,
      y = e.clientY - r.top;
    const b = this.battle.board;
    this.project({ x: 0, y: 0 });
    const size = this.tile;
    const a = (x - this.w / 2 - this.pan.x) / size + (b.width - b.height) / 2;
    const c =
      (y - this.h * 0.5 - this.pan.y) / (size * 0.51) +
      (b.width + b.height - 2) / 2;
    const p = { x: Math.round((a + c) / 2), y: Math.round((c - a) / 2) };
    return p.x >= 0 && p.y >= 0 && p.x < b.width && p.y < b.height ? p : null;
  }
  polygon(points, fill, stroke) {
    const c = this.ctx;
    c.beginPath();
    points.forEach((p, i) => (i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1])));
    c.closePath();
    if (fill) {
      c.fillStyle = fill;
      c.fill();
    }
    if (stroke) {
      c.strokeStyle = stroke;
      c.lineWidth = 1;
      c.stroke();
    }
  }
  diamond(p, size, fill, stroke) {
    this.polygon(
      [
        [p.x, p.y - size * 0.51],
        [p.x + size, p.y],
        [p.x, p.y + size * 0.51],
        [p.x - size, p.y],
      ],
      fill,
      stroke,
    );
  }
  draw(t) {
    if (!this.w) return;
    const c = this.ctx;
    c.clearRect(0, 0, this.w, this.h);
    if (!this.battle) return;
    const b = this.battle.board;
    const p0 = this.project({ x: (b.width - 1) / 2, y: (b.height - 1) / 2 });
    const gradient = c.createRadialGradient(
      p0.x,
      p0.y,
      10,
      p0.x,
      p0.y,
      this.w * 0.48,
    );
    gradient.addColorStop(0, "#73945410");
    gradient.addColorStop(1, "#00000000");
    c.fillStyle = gradient;
    c.fillRect(0, 0, this.w, this.h);
    // Quiet dust and surveying marks give every content set the same visual world.
    c.fillStyle = "#c6e5a026";
    for (let i = 0; i < 24; i++) {
      const x = (i * 137.7) % this.w,
        y =
          (i * 83.3 + (this.reduced ? 0 : t * 0.002 * (1 + (i % 3)))) % this.h;
      c.fillRect(x, y, 1, 1);
    }
    const same = (a, b) => a && b && a.x === b.x && a.y === b.y;
    const targets =
      this.mode === "move"
        ? this.battle.moves
        : this.battle.targets[this.mode] || [];
    for (let sum = 0; sum < b.width + b.height - 1; sum++)
      for (let x = 0; x < b.width; x++) {
        const y = sum - x;
        if (y < 0 || y >= b.height) continue;
        const cell = { x, y },
          p = this.project(cell),
          s = this.tile * 0.94;
        const blocked = b.obstacles.some((q) => same(q, cell));
        const zone = this.battle.zones.find((q) => same(q.position, cell));
        const valid = targets.some((q) => same(q, cell));
        const hovered = same(this.hover, cell);
        const preview = this.preview.some((q) => same(q, cell));
        const base = (x + y) % 2 ? "#29372b" : "#2d3b2e";
        this.polygon(
          [
            [p.x - s, p.y],
            [p.x, p.y + s * 0.51],
            [p.x + s, p.y],
            [p.x + s, p.y + 9],
            [p.x, p.y + s * 0.51 + 9],
            [p.x - s, p.y + 9],
          ],
          "#101b14",
          "#35483255",
        );
        this.diamond(p, s, blocked ? "#344338" : base, "#a3bd8617");
        if (zone) {
          this.diamond(p, s * 0.87, "#b89dd329", "#c9afef66");
          c.fillStyle = "#ceb7e2";
          c.font = `${Math.max(9, s * 0.35)}px Georgia`;
          c.textAlign = "center";
          c.fillText("✧", p.x, p.y + 4);
        }
        if (valid)
          this.diamond(
            p,
            s * 0.9,
            this.mode === "move" ? "#c6e5a014" : "#dfaa9225",
            this.mode === "move" ? "#c6e5a055" : "#dfaa9277",
          );
        if (preview) this.diamond(p, s * 0.8, "#c6e5a033", "#dcefc399");
        if (hovered) this.diamond(p, s, "#ffffff12", "#edf4d7bb");
        if (blocked) {
          const height = s * 0.55;
          this.polygon(
            [
              [p.x - s * 0.7, p.y - height],
              [p.x, p.y + s * 0.36 - height],
              [p.x, p.y + s * 0.36],
              [p.x - s * 0.7, p.y],
            ],
            "#445247",
          );
          this.polygon(
            [
              [p.x, p.y + s * 0.36 - height],
              [p.x + s * 0.7, p.y - height],
              [p.x + s * 0.7, p.y],
              [p.x, p.y + s * 0.36],
            ],
            "#25332a",
          );
          this.diamond(
            { x: p.x, y: p.y - height },
            s * 0.7,
            "#53604e",
            "#82927633",
          );
        }
        if (s > 18) {
          c.font = "7px monospace";
          c.fillStyle = "#a4b68e55";
          c.textAlign = "center";
          if (y === b.height - 1)
            c.fillText(String(x), p.x - 10, p.y + s * 0.51 + 22);
          if (x === b.width - 1) c.fillText(String(y), p.x + s + 12, p.y + 8);
        }
      }
    const units = [...this.battle.units].sort(
      (a, b) => a.position.x + a.position.y - (b.position.x + b.position.y),
    );
    for (const unit of units) {
      let pos = unit.position;
      if (this.motion?.id === unit.id) {
        const m = this.motion,
          f = Math.min(1, (t - m.start) / m.duration);
        pos = {
          x: m.from.x + (m.to.x - m.from.x) * f,
          y: m.from.y + (m.to.y - m.from.y) * f,
        };
      }
      this.drawUnit(unit, this.project(pos), t);
    }
    this.effects = this.effects.filter((f) => t - f.start < f.duration);
    for (const f of this.effects) {
      const p = this.project(f.position),
        age = (t - f.start) / f.duration;
      c.globalAlpha = 1 - age;
      if (f.text) {
        c.font = `600 ${f.critical ? 26 : 19}px ${"system-ui"}`;
        c.textAlign = "center";
        c.fillStyle = f.color;
        c.shadowColor = "#000";
        c.shadowBlur = 6;
        c.fillText(f.text, p.x, p.y - 48 - age * 34);
        c.shadowBlur = 0;
      } else if (f.burst) {
        c.fillStyle = f.color;
        c.strokeStyle = f.color;
        c.shadowColor = f.color;
        c.shadowBlur = 12;
        const center = { x: p.x, y: p.y - this.tile * 0.6 };
        if (f.source && age < 0.5) {
          const from = this.project(f.source, this.tile * 0.6);
          c.lineWidth = 3 * (1 - age);
          c.beginPath();
          c.moveTo(from.x, from.y);
          c.lineTo(center.x, center.y);
          c.stroke();
        }
        for (let i = 0; i < 12; i++) {
          const angle = (i * Math.PI) / 6;
          const distance = this.tile * (0.15 + age * 0.9);
          const x = center.x + Math.cos(angle) * distance;
          const y =
            center.y +
            Math.sin(angle) * distance * (f.heal ? 0.8 : 0.65) -
            (f.heal ? age * 24 : 0);
          this.diamond({ x, y }, Math.max(1, 3 * (1 - age)), f.color);
        }
        c.shadowBlur = 0;
      } else {
        c.strokeStyle = f.color;
        c.lineWidth = 2;
        c.beginPath();
        c.ellipse(
          p.x,
          p.y,
          this.tile * (0.4 + age),
          this.tile * (0.2 + age * 0.5),
          0,
          0,
          Math.PI * 2,
        );
        c.stroke();
      }
      c.globalAlpha = 1;
    }
  }
  drawUnit(u, p, t) {
    const c = this.ctx,
      s = this.tile;
    const col = u.team === "player" ? "#9bced4" : "#e1b196";
    const active = u.id === this.battle.current && !this.battle.over;
    const bob = this.reduced ? 0 : Math.sin(t * 0.0018 + u.id.length) * 2;
    c.fillStyle = "#0005";
    c.beginPath();
    c.ellipse(p.x, p.y + 3, s * 0.43, s * 0.2, 0, 0, Math.PI * 2);
    c.fill();
    if (!u.alive) {
      this.diamond(p, s * 0.35, "#525c51", "#a0a99555");
      c.strokeStyle = "#adba9d";
      c.beginPath();
      c.moveTo(p.x - 4, p.y - 3);
      c.lineTo(p.x + 4, p.y + 3);
      c.moveTo(p.x + 4, p.y - 3);
      c.lineTo(p.x - 4, p.y + 3);
      c.stroke();
      return;
    }
    if (active || u.id === this.selected) {
      c.strokeStyle = active ? "#c6e5a0" : col;
      c.lineWidth = active ? 1.5 : 1;
      c.beginPath();
      c.ellipse(p.x, p.y, s * 0.53, s * 0.27, 0, 0, Math.PI * 2);
      c.stroke();
      if (active) {
        c.fillStyle = "#c6e5a0";
        c.beginPath();
        c.moveTo(p.x - 4, p.y - s * 1.12 - 8);
        c.lineTo(p.x + 4, p.y - s * 1.12 - 8);
        c.lineTo(p.x, p.y - s * 1.12 - 2);
        c.fill();
      }
    }
    const height = Math.max(18, Math.min(s * 0.9, 55)),
      width = height * 0.36,
      y = p.y + bob;
    this.polygon(
      [
        [p.x - width, y - 3],
        [p.x - width * 0.5, y - height * 0.63],
        [p.x, y - height * 0.8],
        [p.x, y + 5],
      ],
      u.team === "player" ? "#4b8186" : "#a5785e",
      col + "66",
    );
    this.polygon(
      [
        [p.x, y - height * 0.8],
        [p.x + width * 0.5, y - height * 0.63],
        [p.x + width, y - 3],
        [p.x, y + 5],
      ],
      u.team === "player" ? "#284b52" : "#604939",
      col + "44",
    );
    c.shadowColor = col;
    c.shadowBlur = active ? 13 : 5;
    this.diamond({ x: p.x, y: y - height * 0.89 }, width * 0.63, col, col);
    c.shadowBlur = 0;
    if (u.boss) {
      c.strokeStyle = "#f1dfa9";
      c.lineWidth = 1.5;
      c.beginPath();
      c.arc(p.x, y - height * 0.9, width * 0.95, Math.PI, Math.PI * 2);
      c.stroke();
    }
    c.fillStyle = "#0c1713";
    c.fillRect(p.x - 18, p.y + 13, 36, 3);
    c.fillStyle = col;
    c.fillRect(p.x - 18, p.y + 13, 36 * Math.max(0, u.hp / u.max_hp), 3);
    c.font = "9px system-ui";
    c.textAlign = "center";
    c.fillStyle = "#d6dfcf";
    c.fillText(
      u.id.length > 14 ? u.id.slice(0, 12) + "…" : u.id,
      p.x,
      p.y + 29,
    );
    if (u.statuses.length) {
      c.fillStyle = "#ceb7e2";
      c.font = "9px system-ui";
      c.fillText("•".repeat(Math.min(5, u.statuses.length)), p.x, p.y + 39);
    }
  }
  async animate(
    events,
    { fast = false, reduced = false, sound = () => {} } = {},
  ) {
    if (!this.battle) return;
    const delay = (ms) =>
      new Promise((r) => setTimeout(r, reduced ? 0 : fast ? ms * 0.4 : ms));
    for (const e of events) {
      const u = this.battle.units.find(
        (u) => u.id === (e.target_id || e.unit_id),
      );
      const duration = fast ? 100 : 240;
      const flash = (text, color, critical = false) => {
        if (u)
          this.effects.push({
            position: { ...u.position },
            start: performance.now(),
            duration: reduced ? 0 : 800,
            text,
            color,
            critical,
          });
      };
      if (e.type === "MovedEvent" && u) {
        this.motion = {
          id: u.id,
          from: e.origin,
          to: e.destination,
          start: performance.now(),
          duration: reduced ? 0.01 : duration,
        };
        sound("move");
        await delay(240);
        u.position = e.destination;
        this.motion = null;
      } else if (
        [
          "DamagedEvent",
          "HealedEvent",
          "HpLostEvent",
          "HpCappedEvent",
        ].includes(e.type) &&
        u
      ) {
        u.hp = e.remaining_hp;
        const heal = e.type === "HealedEvent";
        flash(
          (heal ? "+" : "−") + (e.damage ?? e.amount_healed ?? e.hp_lost),
          heal ? "#c6e5a0" : "#efb89f",
          e.result?.is_critical,
        );
        if (!reduced) {
          const source = this.battle.units.find(
            (other) => other.id === e.source_id,
          );
          const colors = {
            fire: "#f4b076",
            ice: "#a6def0",
            lightning: "#e4d99d",
            wind: "#b5d8b0",
          };
          this.effects.push({
            position: { ...u.position },
            source: source ? { ...source.position } : null,
            start: performance.now(),
            duration: fast ? 280 : 600,
            burst: true,
            heal,
            color: heal ? "#c6e5a0" : colors[e.element] || "#efc8ad",
          });
        }
        sound(heal ? "heal" : "hit");
        await delay(340);
      } else if (e.type === "KOEvent" && u) {
        u.alive = false;
        flash("KO", "#e1b196");
        sound("ko");
        await delay(350);
      } else if (e.type === "StatusAppliedEvent" && u) {
        u.statuses.push({ id: e.status_id });
        flash("＋ " + e.status_id, "#cfb7e1");
        sound("status");
        await delay(230);
      } else if (e.type === "StatusRemovedEvent" && u) {
        u.statuses = u.statuses.filter((s) => s.id !== e.status_id);
        flash("− " + e.status_id, "#cfb7e1");
        await delay(150);
      } else if (e.type === "ZoneCreatedEvent") {
        this.battle.zones = this.battle.zones.filter(
          (z) => z.position.x !== e.cell.x || z.position.y !== e.cell.y,
        );
        this.battle.zones.push({ position: e.cell, id: e.zone_id });
        this.effects.push({
          position: e.cell,
          start: performance.now(),
          duration: reduced ? 0 : 600,
          color: "#cfb7e1",
        });
        sound("status");
        await delay(140);
      } else if (e.type === "ZoneRemovedEvent") {
        this.battle.zones = this.battle.zones.filter(
          (z) => z.position.x !== e.cell.x || z.position.y !== e.cell.y,
        );
      } else if (e.type === "TurnStartedEvent") {
        this.battle.current = e.unit_id;
      } else if (e.type === "BattleEndedEvent") {
        sound("victory");
        await delay(350);
      }
    }
  }
}

export class Sound {
  constructor() {
    this.enabled = false;
    this.volume = 0.35;
    this.context = null;
  }
  play(kind) {
    if (!this.enabled) return;
    try {
      this.context ??= new (window.AudioContext || window.webkitAudioContext)();
      this.context.resume();
      const c = this.context,
        t = c.currentTime;
      const notes = {
        move: [180, 130],
        select: [440, 660],
        hit: [130, 45],
        heal: [440, 554, 660],
        status: [330, 495],
        ko: [180, 110, 55],
        turn: [330, 440],
        victory: [330, 440, 554, 660],
      }[kind] || [440];
      notes.forEach((freq, i) => {
        const o = c.createOscillator(),
          g = c.createGain(),
          at = t + i * 0.07;
        o.type = kind === "hit" ? "triangle" : "sine";
        o.frequency.setValueAtTime(freq, at);
        o.frequency.exponentialRampToValueAtTime(freq * 0.7, at + 0.16);
        g.gain.setValueAtTime(0, at);
        g.gain.linearRampToValueAtTime(this.volume * 0.16, at + 0.01);
        g.gain.exponentialRampToValueAtTime(0.0001, at + 0.28);
        o.connect(g);
        g.connect(c.destination);
        o.start(at);
        o.stop(at + 0.3);
      });
    } catch {
      this.enabled = false;
    }
  }
}
