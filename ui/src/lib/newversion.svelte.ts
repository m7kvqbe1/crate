import { tick } from "svelte";
import { losing } from "./actions";
import { api } from "./api";
import { quitReason } from "./quitting";
import { updater } from "./pipeline.svelte";
import { askShell, desktop } from "./session.svelte";
import { sources } from "./sources.svelte";
import { failure, store } from "./store.svelte";
import { usb } from "./usb.svelte";
import {
  due,
  heldBack,
  holdUp,
  isNews,
  NOT_CHECKED,
  notInstalled,
  OFF,
  shellProblem,
  stamp,
  UNCHECKED,
  UP_TO_DATE,
  type Known,
  type News,
} from "./news";

export class NewVersion {
  news = $state.raw<Known>(OFF);
  problem = $state<string | null>(null);
  checking = $state(false);
  installing = $state(false);
  #tried: string | undefined;
  #soon = false;

  get shown(): boolean {
    return this.news.state !== "off";
  }

  get everyDay(): boolean {
    return store.settings.newVersions !== false;
  }

  get version(): string | null {
    return this.news.state === "available" ? this.news.version : null;
  }

  get blocked(): string | null {
    return this.news.state === "available" ? (this.news.blocked ?? null) : null;
  }

  get waiting(): string | null {
    return holdUp(quitReason(losing()));
  }

  #failed(version: string, problem: string): void {
    store.flash(notInstalled(version), "error", null, { full: problem, restart: true });
  }

  async load(): Promise<void> {
    if (!desktop()) {
      return;
    }
    const reply = await askShell("new_version").catch(() => OFF);
    this.hear(isNews(reply) ? reply : OFF, false);
  }

  hear(news: News, asked: boolean): void {
    if (news.state === "failed") {
      this.news = this.shown ? this.news : UNCHECKED;
      this.problem = news.problem;
      if (asked) {
        store.flash(NOT_CHECKED, "error", null, { full: news.problem });
      }
      return;
    }
    this.news = news;
    this.problem = null;
    if (news.state === "available") {
      void this.#lookAround();
    }
    if (asked && news.state === "latest") {
      store.flash(UP_TO_DATE);
    }
  }

  async check(asked = true): Promise<void> {
    if (!this.shown || this.checking) {
      return;
    }
    this.checking = true;
    try {
      const reply = await askShell("new_version_check");
      this.hear(isNews(reply) ? reply : OFF, asked);
    } catch (error) {
      this.hear(
        { state: "failed", problem: shellProblem(error, "Couldn't check for a new version.") },
        asked,
      );
    } finally {
      this.checking = false;
    }
  }

  async install(): Promise<void> {
    const version = this.version;
    if (!version) {
      return;
    }
    if (this.blocked) {
      this.#failed(version, this.blocked);
      return;
    }
    if (this.#holdsUp() || this.installing) {
      return;
    }
    this.installing = true;
    this.problem = null;
    try {
      await this.#lookAround();
      if (this.#holdsUp()) {
        return;
      }
      await askShell("new_version_install");
    } catch (error) {
      this.problem = shellProblem(error, `Couldn't install Crate ${version}.`);
      this.#failed(version, this.problem);
    } finally {
      this.installing = false;
    }
  }

  #holdsUp(): boolean {
    const reason = quitReason(losing());
    if (reason) {
      const held = heldBack(reason);
      store.flash(held.text, "error", null, { full: held.full, restart: true });
    }
    return reason !== null;
  }

  async #lookAround(): Promise<void> {
    await Promise.all([usb.load(), updater.poll()]);
    await tick();
  }

  daily(now = Date.now()): void {
    const asleep =
      !this.shown ||
      !this.everyDay ||
      !store.prefsLoaded ||
      sources.status === null ||
      sources.welcome ||
      this.checking ||
      this.installing ||
      Boolean(this.waiting);
    if (asleep || !(this.#soon || due(this.#tried ?? store.settings.newVersionChecked, now))) {
      return;
    }
    const soon = this.#soon;
    this.#soon = false;
    this.#tried = stamp(now);
    void this.#checkDaily(this.#tried, soon);
  }

  async #checkDaily(at: string, soon: boolean): Promise<void> {
    await this.#lookAround();
    if (this.waiting) {
      this.#tried = undefined;
      this.#soon = soon;
      return;
    }
    const saved = await api.saveSettings({ newVersionChecked: at }).catch(() => null);
    if (saved) {
      store.settings = saved;
    }
    await this.check(false);
  }

  async keep(on: boolean): Promise<void> {
    if (on === this.everyDay) {
      return;
    }
    try {
      store.settings = await api.saveSettings({ newVersions: on });
    } catch (error) {
      store.flash(failure(error, "Couldn't save the daily check for a new version"), "error");
      return;
    }
    this.#soon = on;
    this.daily();
  }
}

export const newVersion = new NewVersion();
