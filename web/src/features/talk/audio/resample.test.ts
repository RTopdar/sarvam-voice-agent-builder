import { createDownsampler, createFramer, downsampleTo16k, FRAME_SAMPLES } from "./resample";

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

const framed = (rate: number, blocks: number, input = new Float32Array(blocks * 128)) => {
  const frames: Int16Array[] = [];
  const push = createFramer(rate, (pcm) => frames.push(new Int16Array(pcm)));
  for (let i = 0; i < blocks; i++) push(input.subarray(i * 128, (i + 1) * 128));
  return frames;
};

it("posts one whole frame per 12 blocks at 48 kHz", () => {
  expect(framed(48000, 11)).toHaveLength(0);
  expect(framed(48000, 12).map((f) => f.length)).toEqual([FRAME_SAMPLES]);
  expect(framed(48000, 375)).toHaveLength(31); // 1 s = 16000 samples
});

it("framing 128-sample blocks at 44.1 kHz carries the fractional phase exactly", () => {
  const input = Float32Array.from({ length: 345 * 128 }, (_, i) => Math.sin(i / 20));
  const frames = framed(44100, 345, input);
  expect(frames).toHaveLength(31);
  // Reference in integer arithmetic (44100 / 16000 = 441 / 160): output k averages input [k*441/160, (k+1)*441/160).
  const expected = Array.from({ length: 31 * FRAME_SAMPLES }, (_, k) => {
    const window = input.subarray(Math.floor((k * 441) / 160), Math.floor(((k + 1) * 441) / 160));
    return Math.round((window.reduce((sum, v) => sum + v, 0) / window.length) * 32768);
  });
  expect(frames.flatMap((f) => Array.from(f))).toEqual(expected);
});
