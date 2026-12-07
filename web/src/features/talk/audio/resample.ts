export const TARGET_RATE = 16000;

const toInt16 = (v: number) => Math.max(-32768, Math.min(32767, Math.round(v * 32768)));

/** Stateful averaging decimator (a cheap low-pass) to 16 kHz. The fractional position and leftover samples carry across blocks, so any input rate keeps its true ratio. */
export function createDownsampler(inRate: number): (block: Float32Array) => Int16Array {
  const ratio = inRate / TARGET_RATE;
  let rest = new Float32Array(0);
  let pos = 0; // fractional index of the next output window inside `rest`
  return (block) => {
    const buf = new Float32Array(rest.length + block.length);
    buf.set(rest);
    buf.set(block, rest.length);
    const out: number[] = [];
    while (pos + ratio <= buf.length + 1e-9) {
      const from = Math.floor(pos + 1e-9);
      const to = Math.max(from + 1, Math.min(buf.length, Math.floor(pos + ratio + 1e-9)));
      let sum = 0;
      for (let j = from; j < to; j++) sum += buf[j] ?? 0;
      out.push(toInt16(sum / (to - from)));
      pos += ratio;
    }
    const drop = Math.floor(pos + 1e-9);
    rest = buf.slice(drop);
    pos -= drop;
    return Int16Array.from(out);
  };
}

export const downsampleTo16k = (input: Float32Array, inRate: number): Int16Array => createDownsampler(inRate)(input);
