import { createDownsampler, downsampleTo16k } from "./resample";

it("downsample 48k to 16k has a third of the samples and preserves a DC level", () => {
  const out = downsampleTo16k(new Float32Array(4800).fill(0.5), 48000);
  expect(out.length).toBe(1600);
  expect(new Set(out)).toEqual(new Set([16384]));
});

it("downsample clamps to int16", () => {
  const out = downsampleTo16k(Float32Array.from([2, 2, 2, -2, -2, -2]), 48000);
  expect(Array.from(out)).toEqual([32767, -32768]);
});

it("a stream of 128-sample blocks keeps the true 3:1 ratio at 48 kHz", () => {
  const ds = createDownsampler(48000);
  let total = 0;
  for (let i = 0; i < 375; i++) total += ds(new Float32Array(128)).length; // 48000 samples
  expect(total).toBe(16000);
});

it("a stream at 44.1 kHz is not sped up by per-block rounding", () => {
  const ds = createDownsampler(44100);
  let total = 0;
  for (let i = 0; i < 345; i++) total += ds(new Float32Array(128)).length; // 44160 samples = 1.0014 s
  expect(Math.abs(total - 44160 / 2.75625)).toBeLessThanOrEqual(1);
});
