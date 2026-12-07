// Audio playback for the agent's voice: gapless PCM16 scheduling and an immediate stop for barge-in.
const LEAD_S = 0.03; // scheduling margin so the first chunk is not already late

/** Plays server linear16 mono PCM gaplessly by scheduling each chunk at the end of the previous one. */
export class PcmPlayer {
  private nextTime = 0;
  private sources = new Set<AudioBufferSourceNode>();
  private odd: number | null = null; // trailing byte when a chunk splits a sample

  constructor(private ctx: AudioContext, private sampleRate: number) {}

  get playing(): boolean {
    return this.sources.size > 0;
  }

  enqueue(pcm: ArrayBuffer): void {
    let bytes = new Uint8Array(pcm);
    if (this.odd !== null) {
      const joined = new Uint8Array(bytes.length + 1);
      joined[0] = this.odd;
      joined.set(bytes, 1);
      bytes = joined;
      this.odd = null;
    }
    if (bytes.length % 2) {
      this.odd = bytes[bytes.length - 1] ?? 0;
      bytes = bytes.subarray(0, bytes.length - 1);
    }
    const n = bytes.length / 2;
    if (n === 0) return;
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.length);
    const buffer = this.ctx.createBuffer(1, n, this.sampleRate);
    const ch = buffer.getChannelData(0);
    for (let i = 0; i < n; i++) ch[i] = view.getInt16(i * 2, true) / 32768;
    const src = this.ctx.createBufferSource();
    src.buffer = buffer;
    src.connect(this.ctx.destination);
    const at = Math.max(this.nextTime, this.ctx.currentTime + LEAD_S);
    src.onended = () => this.sources.delete(src);
    src.start(at);
    this.nextTime = at + buffer.duration;
    this.sources.add(src);
  }

  /** Barge-in: silence everything scheduled, immediately. */
  stop(): void {
    const all = [...this.sources];
    this.sources.clear();
    this.odd = null;
    this.nextTime = 0;
    for (const s of all) {
      s.onended = null;
      try {
        s.stop();
      } catch {
        // already ended
      }
    }
  }
}
