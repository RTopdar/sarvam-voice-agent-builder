// Microphone capture for a call: the mic goes through an AudioWorklet that emits 16 kHz PCM16 frames.
import workletUrl from "./capture-worklet.ts?worker&url";

/** A running capture. `ctx` is the AudioContext, and `stop()` releases the mic and closes the context. */
export interface Capture {
  stop(): void;
  ctx: AudioContext;
}

/** Mic to 16 kHz mono PCM16 frames of FRAME_SAMPLES. Nothing is recorded or persisted. */
export async function startCapture(onFrame: (pcm: ArrayBuffer) => void): Promise<Capture> {
  // Echo cancellation keeps the agent's own voice out of the mic. The Talk page asks for headphones for the same reason.
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 },
  });
  const ctx = new AudioContext();
  try {
    await ctx.audioWorklet.addModule(workletUrl);
    await ctx.resume();
    const source = ctx.createMediaStreamSource(stream);
    const node = new AudioWorkletNode(ctx, "capture-processor");
    node.port.onmessage = (e: MessageEvent<ArrayBuffer>) => onFrame(e.data);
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
