// Runs in the AudioWorkletGlobalScope: downsamples the 128-sample mono blocks there and posts whole 16 kHz frames.
import { createFramer } from "./resample";

declare const sampleRate: number;
declare class AudioWorkletProcessor {
  readonly port: MessagePort;
}
declare function registerProcessor(name: string, ctor: new () => AudioWorkletProcessor): void;

class CaptureProcessor extends AudioWorkletProcessor {
  private push = createFramer(sampleRate, (pcm) => this.port.postMessage(pcm, [pcm]));
  process(inputs: Float32Array[][]): boolean {
    const ch = inputs[0]?.[0];
    if (ch) this.push(ch);
    return true;
  }
}
registerProcessor("capture-processor", CaptureProcessor);
