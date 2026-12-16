/** How the poller talks to the page. */
export interface PollerOptions {
  /** Milliseconds between two checks. */
  interval: number;
  /** One check; the poller does not start another until it settles. */
  check: () => Promise<void>;
  /** Whether the page is visible; nothing is checked while it is not. */
  visible: () => boolean;
}

/**
 * Runs a check on a timer while the page is visible, never two at a time, and
 * once more when the page becomes visible again.
 */
export class Poller {
  readonly #options: PollerOptions;
  #timer: ReturnType<typeof setInterval> | null = null;
  #pending = false;

  constructor(options: PollerOptions) {
    this.#options = options;
  }

  /** Starts the timer and listens for the page becoming visible. */
  start(): void {
    if (this.#timer !== null) return;
    this.#timer = setInterval(() => void this.tick(), this.#options.interval);
    document.addEventListener("visibilitychange", this.#onVisibility);
  }

  /** Stops the timer. A check already under way still ends. */
  stop(): void {
    if (this.#timer !== null) clearInterval(this.#timer);
    this.#timer = null;
    document.removeEventListener("visibilitychange", this.#onVisibility);
  }

  /** Checks now, unless the page is hidden or a check is still pending. */
  async tick(): Promise<void> {
    if (this.#pending || !this.#options.visible()) return;
    this.#pending = true;
    try {
      await this.#options.check();
    } catch (error) {
      // A failed check must not end the polling; the next one tries again.
      console.error("Change check failed", error);
    } finally {
      this.#pending = false;
    }
  }

  readonly #onVisibility = () => void this.tick();
}
