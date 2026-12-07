export class FakeSource {
  buffer: FakeBuffer | null = null;
  startedAt: number | null = null;
  stopped = false;
  onended: (() => void) | null = null;
  connect() {}
  start(when: number) {
    this.startedAt = when;
  }
  stop() {
    this.stopped = true;
    this.onended?.();
  }
}
export class FakeBuffer {
  data: Float32Array;
  constructor(public length: number, public sampleRate: number) {
    this.data = new Float32Array(length);
  }
  get duration() {
    return this.length / this.sampleRate;
  }
  getChannelData() {
    return this.data;
  }
}
export class FakeAudioContext {
  currentTime = 0;
  sampleRate = 48000;
  destination = {};
  sources: FakeSource[] = [];
  closed = false;
  audioWorklet = { addModule: async () => {} };
  createBuffer(_ch: number, length: number, rate: number) {
    return new FakeBuffer(length, rate);
  }
  createBufferSource() {
    const s = new FakeSource();
    this.sources.push(s);
    return s;
  }
  createMediaStreamSource() {
    return { connect() {}, disconnect() {} };
  }
  async resume() {}
  async close() {
    this.closed = true;
  }
}
export class FakeWorkletNode {
  static last: FakeWorkletNode | null = null;
  port: { onmessage: ((e: { data: Float32Array }) => void) | null } = { onmessage: null };
  constructor() {
    FakeWorkletNode.last = this;
  }
  connect() {}
  disconnect() {}
  emit(samples: Float32Array) {
    this.port.onmessage?.({ data: samples });
  }
}
