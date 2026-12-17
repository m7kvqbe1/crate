import { readFileSync } from "node:fs";
import { describe as group, expect, it, vi } from "vitest";
import { mixDocument } from "../test/fixtures";
import { BROWSER_TYPES, Player, type Playing } from "./player.svelte";

const QUEUE = ["/music/a.mp3", "/music/b.mp3", "/music/c.mp3"];

function loaded(path: string): { player: Player; audio: HTMLAudioElement } {
  const audio = new Audio();
  const player = new Player(() => 30, vi.fn(), audio);
  player.playTrack(path, QUEUE);
  return { player, audio };
}

group("stepping through clips", () => {
  it.each([
    ["/music/c.mp3", 1, 12],
    ["/music/a.mp3", -1, 0],
  ])("stays on %s and keeps playing when stepping %i off the end", (path, offset, time) => {
    const { player, audio } = loaded(path);
    player.seek(12);
    player.step(offset);
    expect(player.path).toBe(path);
    expect(audio.currentTime).toBe(time);
    expect(audio.paused).toBe(false);
  });

  it("moves along the queue", () => {
    const { player, audio } = loaded("/music/b.mp3");
    player.step(1);
    expect(player.path).toBe("/music/c.mp3");
    expect(audio.src).toMatch(/path=%2Fmusic%2Fc\.mp3&length=30$/);
  });
});

group("reordering the queue", () => {
  it("steps through the new order without stopping the track that's playing", () => {
    const { player, audio } = loaded("/music/b.mp3");
    const source = audio.src;
    player.requeue(["/music/c.mp3", "/music/b.mp3", "/music/a.mp3"]);
    expect([audio.src, audio.paused]).toEqual([source, false]);
    player.step(1);
    expect(player.path).toBe("/music/a.mp3");
  });

  it("keeps the queue it has when the playing track isn't in the new one", () => {
    const { player } = loaded("/music/b.mp3");
    player.requeue(["/music/d.mp3", "/music/a.mp3"]);
    player.step(1);
    expect(player.path).toBe("/music/c.mp3");
  });
});

group("stepping through a mix", () => {
  it.each([
    [100, 1, 245],
    [400, 1, 400],
    [246, -1, 0],
    [300, -1, 245],
  ])("from %is, stepping %i goes to %is", (from, offset, to) => {
    const audio = new Audio();
    const player = new Player(() => 30, vi.fn(), audio);
    player.playMix(mixDocument(), from);
    player.step(offset);
    expect(audio.currentTime).toBe(to);
    expect(audio.paused).toBe(false);
  });
});

group("stopping", () => {
  it("keeps the clock at zero when the audio reports where it was after stopping", () => {
    const audio = new Audio();
    const player = new Player(() => 30, vi.fn(), audio);
    player.playMix(mixDocument(), 27);
    audio.dispatchEvent(new Event("timeupdate"));
    player.stop();
    audio.dispatchEvent(new Event("timeupdate"));
    expect([player.playing, player.time]).toEqual([null, 0]);
  });
});

group("playback trouble", () => {
  it.each([
    ["NotSupportedError", true, "Couldn't play that. Is the file still there?"],
    ["NotAllowedError", false, "Couldn't play that. Is Crate Dig still running?"],
    ["AbortError", false, null],
  ])("explains play() failing with %s (media error first: %s)", async (name, mediaError, message) => {
    const audio = new Audio();
    vi.spyOn(audio, "play").mockImplementation(() => {
      if (mediaError) {
        audio.dispatchEvent(new Event("error"));
      }
      return Promise.reject(new DOMException("Refused", name));
    });
    const player = new Player(() => 30, vi.fn(), audio);
    player.playTrack("/music/a.mp3", QUEUE);
    await new Promise((resolve) => setTimeout(resolve));
    expect(player.error).toBe(message);
  });
});

group("restoring", () => {
  it.each<[string, Playing, number, RegExp]>([
    [
      "a clip",
      { kind: "track", path: "/music/b.mp3", queue: QUEUE, from: null, clip: 60 },
      12,
      /path=%2Fmusic%2Fb\.mp3&length=60$/,
    ],
    [
      "a whole track the browser plays",
      { kind: "track", path: "/music/b.flac", queue: [], from: null, clip: "full" },
      90,
      /length=full$/,
    ],
    ["a mix", { kind: "mix", mix: mixDocument() }, 300, /mix\.mp3$/],
  ])("loads %s paused at its position and carries on from there", (_label, playing, at, source) => {
    const audio = new Audio();
    const play = vi.spyOn(audio, "play");
    const player = new Player(() => 30, vi.fn(), audio);
    player.restore(playing, at);
    expect([audio.src, audio.currentTime, player.time, player.paused]).toEqual([
      expect.stringMatching(source),
      at,
      at,
      true,
    ]);
    expect(play).not.toHaveBeenCalled();
    player.toggle();
    expect([audio.currentTime, audio.paused]).toEqual([at, false]);
  });

  it("leaves the same file types to the browser as the server does", () => {
    const review = readFileSync(`${import.meta.dirname}/../../../src/crate/review.py`, "utf8");
    const served = review.match(/^BROWSER_TYPES = \{(.*)\}$/m)?.[1] ?? "";
    expect(BROWSER_TYPES).toEqual([...served.matchAll(/"(\.\w+)":/g)].map(([, type]) => type));
  });

  it("waits for play before fetching a whole track that has to be converted", () => {
    const audio = new Audio();
    const player = new Player(() => 30, vi.fn(), audio);
    player.restore({ kind: "track", path: "/music/a.m4a", queue: [], from: null, clip: "full" }, 75);
    expect([audio.getAttribute("src"), player.path, player.time]).toEqual([null, "/music/a.m4a", 75]);
    player.seek(80);
    player.toggle();
    expect(audio.src).toMatch(/path=%2Fmusic%2Fa\.m4a&length=full$/);
    expect([audio.currentTime, audio.paused]).toEqual([80, false]);
  });

  it.each([
    ["empties the deck quietly when the file fails to load before it's played", false, [null, null]],
    [
      "says so when the file fails once it's been played",
      true,
      ["/music/b.mp3", "Couldn't play that. Is the file still there?"],
    ],
  ])("%s", (_label, played, expected) => {
    const audio = new Audio();
    const player = new Player(() => 30, vi.fn(), audio);
    player.restore({ kind: "track", path: "/music/b.mp3", queue: QUEUE, from: null, clip: 30 }, 5);
    if (played) {
      player.toggle();
    }
    audio.dispatchEvent(new Event("error"));
    expect([player.path, player.error]).toEqual(expected);
  });
});
