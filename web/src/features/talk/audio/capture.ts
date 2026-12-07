import workletUrl from "./capture-worklet.ts?worker&url";
import { createDownsampler, TARGET_RATE } from "./resample";

export const FRAME_SAMPLES = 512; // 32 ms at 16 kHz, the VAD window the server expects

export interface Capture {
  stop(): void;
  ctx: AudioContext;
}

/** Mic to 16 kHz mono PCM16 frames of FRAME_SAMPLES. Nothing is recorded or persisted. */
export async function startCapture(onFrame: (pcm: ArrayBuffer) => void): Promise<Capture> {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 },
  });
  const ctx = new AudioContext();
  try {
    await ctx.audioWorklet.addModule(workletUrl);
    await ctx.resume();
    const source = ctx.createMediaStreamSource(stream);
    const node = new AudioWorkletNode(ctx, "capture-processor");
    const downsample = createDownsampler(ctx.sampleRate);
    let pending = new Int16Array(0);
    node.port.onmessage = (e: MessageEvent<Float32Array>) => {
      const next = downsample(e.data);
      const merged = new Int16Array(pending.length + next.length);
      merged.set(pending);
      merged.set(next, pending.length);
      let off = 0;
      for (; off + FRAME_SAMPLES <= merged.length; off += FRAME_SAMPLES) {
        onFrame(merged.slice(off, off + FRAME_SAMPLES).buffer);
      }
      pending = merged.slice(off);
    };
    source.connect(node); // no connection to destination: the mic is never played back
    return {
      ctx,
      stop() {
        node.port.onmessage = null;
        source.disconnect();
        node.disconnect();
        stream.getTracks().forEach((t) => t.stop());
        void ctx.close();
      },
    };
  } catch (e) {
    stream.getTracks().forEach((t) => t.stop());
    void ctx.close();
    throw e;
  }
}

export { TARGET_RATE };
