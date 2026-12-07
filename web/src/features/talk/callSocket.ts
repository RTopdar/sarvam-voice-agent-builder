import type { ClientMsg, ServerEvent } from "./callEvents";

/** WebSocket endpoint for calls on this origin; wss when the page is served over https. */
export const callUrl = () =>
  `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/v1/ws/conversations`;

// After asking the server to end, give it this long to close before the socket is closed locally.
const END_GRACE_MS = 2000;

/** Credentials, the app id, and the callbacks for one CallSocket. */
export interface CallSocketOptions {
  url: string;
  appId: string;
  getToken: () => string | null;
  refresh: () => Promise<string | null>;
  onEvent: (ev: ServerEvent) => void;
  onAudio: (pcm: ArrayBuffer) => void;
  onClose: (code: number) => void;
}

/** One WebSocket call connection. Auth is the first message; the token never touches the URL. */
export class CallSocket {
  private ws: WebSocket | null = null;
  private dropAudio = false; // between audio.stop and the next audio.start, stragglers are stale

  constructor(private o: CallSocketOptions) {}

  connect(): void {
    const ws = new WebSocket(this.o.url);
    ws.binaryType = "arraybuffer";
    this.ws = ws;
    ws.onopen = () => this.send({ type: "auth", token: this.o.getToken() ?? "", app_id: this.o.appId });
    ws.onmessage = (e: MessageEvent) => {
      if (typeof e.data !== "string") {
        if (!this.dropAudio) this.o.onAudio(e.data as ArrayBuffer);
        return;
      }
      let ev: ServerEvent;
      try {
        ev = JSON.parse(e.data) as ServerEvent;
      } catch {
        return; // a malformed frame must not kill the call
      }
      if (ev.type === "audio.stop") this.dropAudio = true;
      else if (ev.type === "audio.start") this.dropAudio = false;
      else if (ev.type === "auth.expiring") void this.refreshToken();
      this.o.onEvent(ev);
    };
    ws.onclose = (e: CloseEvent) => this.o.onClose(e.code);
  }

  sendAudio(pcm: ArrayBuffer): void {
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(pcm);
  }

  /** Ask the server to end; force-close if it does not within a short grace period. */
  end(): void {
    this.send({ type: "end" });
    const ws = this.ws;
    setTimeout(() => ws?.readyState === WebSocket.OPEN && ws.close(1000), END_GRACE_MS);
  }

  close(): void {
    this.ws?.close(1000);
  }

  // The server warns before the token expires; refreshing on the open socket keeps the call running without a reconnect.
  private async refreshToken() {
    const token = await this.o.refresh();
    if (token) this.send({ type: "auth.refresh", token });
  }

  private send(m: ClientMsg) {
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify(m));
  }
}
