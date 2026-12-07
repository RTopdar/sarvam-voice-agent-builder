import { FakeAudioContext } from "../../../test/fakeAudio";
import { PcmPlayer } from "./player";

const make = () => {
  const ctx = new FakeAudioContext();
  return { ctx, player: new PcmPlayer(ctx as unknown as AudioContext, 24000) };
};

it("player schedules chunks back to back", () => {
  const { ctx, player } = make();
  ctx.currentTime = 1;
  player.enqueue(new Int16Array(2400).buffer); // 0.1 s
  player.enqueue(new Int16Array(2400).buffer);
  const [a, b] = ctx.sources;
  expect(b?.startedAt).toBeCloseTo((a?.startedAt ?? 0) + 0.1);
  expect(player.playing).toBe(true);
});

it("player.stop stops all scheduled sources", () => {
  const { ctx, player } = make();
  player.enqueue(new Int16Array(240).buffer);
  player.enqueue(new Int16Array(240).buffer);
  player.stop();
  expect(ctx.sources.every((s) => s.stopped)).toBe(true);
  expect(player.playing).toBe(false);
});
