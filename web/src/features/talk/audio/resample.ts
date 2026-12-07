export const TARGET_RATE = 16000;

/** Averaging decimator (a cheap low-pass) from `inRate` to 16 kHz, clamped to int16. */
export function downsampleTo16k(input: Float32Array, inRate: number): Int16Array {
  const ratio = inRate / TARGET_RATE;
  const out = new Int16Array(Math.floor(input.length / ratio));
  for (let i = 0; i < out.length; i++) {
    const from = Math.floor(i * ratio);
    const to = Math.max(from + 1, Math.floor((i + 1) * ratio));
    let sum = 0;
    for (let j = from; j < to; j++) sum += input[j] ?? 0;
    const v = Math.round((sum / (to - from)) * 32768);
    out[i] = Math.max(-32768, Math.min(32767, v));
  }
  return out;
}
