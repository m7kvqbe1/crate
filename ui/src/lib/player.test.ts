import { describe as group, expect, it, vi } from "vitest";
import { mixDocument } from "../test/fixtures";
import { Player } from "./player.svelte";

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
    ["NotAllowedError", false, "Couldn't play that. Is crate still running?"],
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
