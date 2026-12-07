import { downsampleTo16k } from "./resample";

it("downsample 48k to 16k has a third of the samples and preserves a DC level", () => {
  const out = downsampleTo16k(new Float32Array(4800).fill(0.5), 48000);
  expect(out.length).toBe(1600);
  expect(new Set(out)).toEqual(new Set([16384]));
});

it("downsample clamps to int16", () => {
  const out = downsampleTo16k(Float32Array.from([2, 2, 2, -2, -2, -2]), 48000);
  expect(Array.from(out)).toEqual([32767, -32768]);
});
