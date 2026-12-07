/** Minimal WebSocket stand-in; install with vi.stubGlobal("WebSocket", FakeWebSocket). */
export class FakeWebSocket {
  static instances: FakeWebSocket[] = [];
  static readonly OPEN = 1;
  readonly OPEN = 1;
  binaryType = "blob";
  readyState = 0;
  sent: (string | ArrayBuffer)[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((e: { data: unknown }) => void) | null = null;
  onclose: ((e: { code: number; reason: string }) => void) | null = null;
  onerror: (() => void) | null = null;
  constructor(public url: string) {
    FakeWebSocket.instances.push(this);
  }
  send(data: string | ArrayBuffer) {
    this.sent.push(data);
  }
  close(code = 1000) {
    this.readyState = 3;
    this.onclose?.({ code, reason: "" });
  }
  // test drivers
  open() {
    this.readyState = 1;
    this.onopen?.();
  }
  serverJson(ev: object) {
    this.onmessage?.({ data: JSON.stringify(ev) });
  }
  serverAudio(bytes = 4) {
    this.onmessage?.({ data: new ArrayBuffer(bytes) });
  }
  serverClose(code: number) {
    this.close(code);
  }
  get texts() {
    return this.sent.filter((s): s is string => typeof s === "string").map((s) => JSON.parse(s) as Record<string, unknown>);
  }
}
