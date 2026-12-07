// State machine for one voice call: start the mic, connect the socket, go live, end, and decide which failures are retried.
import { startCapture as realStartCapture, type Capture } from "./audio/capture";
import { PcmPlayer } from "./audio/player";
import type { ServerEvent } from "./callEvents";
import { CallSocket, callUrl } from "./callSocket";

/** What the talk page shows. `error` ends the call; `idle` may carry the reason the last call ended. */
export type CallState =
  | { status: "idle"; endedReason?: string }
  | { status: "connecting"; attempt: number }
  | { status: "live"; conversationId: string }
  | { status: "ending" }
  | { status: "error"; message: string };

/** Inputs for one call: the app, an optional socket URL override, token accessors, and state and event callbacks. */
export interface CallOptions {
  appId: string;
  url?: string;
  getToken: () => string | null;
  refresh: () => Promise<string | null>;
  onState: (s: CallState) => void;
  onEvent: (ev: ServerEvent) => void;
}
interface Player { enqueue(pcm: ArrayBuffer): void; stop(): void; readonly playing: boolean }
/** Browser APIs the controller uses. `realDeps` is the browser implementation. */
export interface CallDeps {
  startCapture: (onFrame: (pcm: ArrayBuffer) => void) => Promise<Capture>;
  makePlayer: (ctx: AudioContext, rate: number) => Player;
  supported: () => boolean;
}
/** Browser implementation of CallDeps. `supported` checks every API the call path needs. */
export const realDeps: CallDeps = {
  startCapture: realStartCapture,
  makePlayer: (ctx, rate) => new PcmPlayer(ctx, rate),
  supported: () =>
    typeof navigator !== "undefined" && !!navigator.mediaDevices?.getUserMedia &&
    typeof AudioContext !== "undefined" && typeof AudioWorkletNode !== "undefined" && typeof WebSocket !== "undefined",
};

const MAX_CONNECT_ATTEMPTS = 4;
const BACKOFF_BASE_MS = 500;
const SIGN_IN = "Your session expired. Please sign in again and retry.";
const CLOSE_MESSAGES: Record<number, string> = {
  4400: "The call could not start (bad handshake). Reload the page and retry.",
  4401: SIGN_IN,
  4403: "This app is not available for calls (inactive or missing an orchestrator agent).",
  4408: "The server did not receive credentials in time. Retry.",
  4413: "Audio frame too large; the call was closed. Retry.",
  1011: "The voice service had an internal problem. Wait a moment, then start a new call.",
  4429: "Too many calls or too much audio at once, so the server closed the call. End other calls and try again in a moment.",
};
// Only a dropped network is worth retrying: every other close may already have created a conversation.
const NETWORK_CLOSES = new Set([1001, 1006, 1015]);
export const CALL_ENDED_TEXT = "Call ended.";
const NORMAL_ENDS: Record<number, string> = { 1000: CALL_ENDED_TEXT, 4000: "Call reached its maximum length.", 4001: "Call ended after silence." };

/** User-facing text for a failed microphone request, chosen by the DOMException name. */
export function micErrorMessage(e: unknown): string {
  const name = e instanceof DOMException ? e.name : "";
  if (name === "NotAllowedError" || name === "SecurityError") {
    return "Microphone blocked. Click the lock icon in the address bar and allow microphone access for this site, then press Start again.";
  }
  if (name === "NotFoundError" || name === "OverconstrainedError") return "No microphone found. Connect one and retry.";
  if (name === "NotReadableError") return "The microphone is in use by another app. Close it and retry.";
  return "Could not start the microphone. Check your audio device and retry.";
}

/** idle -> connecting -> live -> ending -> idle, or error. Reconnects only before the call is live. */
export class CallController {
  private socket: CallSocket | null = null;
  private capture: Capture | null = null;
  private player: Player | null = null;
  private timer: ReturnType<typeof setTimeout> | undefined;
  private live = false;
  private ending = false;
  private failed = false;
  private attempt = 0;
  private authRetried = false;

  constructor(private o: CallOptions, private deps: CallDeps = realDeps) {}

  async start(): Promise<void> {
    if (!this.deps.supported()) {
      return this.fail("This browser cannot run voice calls (needs microphone, Web Audio and WebSocket). Use a recent Chrome, Edge, Firefox or Safari over HTTPS.");
    }
    this.o.onState({ status: "connecting", attempt: 1 });
    try {
      this.capture = await this.deps.startCapture((pcm) => this.live && this.socket?.sendAudio(pcm));
    } catch (e) {
      return this.fail(micErrorMessage(e));
    }
    if (this.ending || this.failed) {
      // The call was cancelled while the browser mic prompt was open.
      this.capture.stop();
      this.capture = null;
      return;
    }
    this.connect();
  }

  end(): void {
    if (this.ending || this.failed) return;
    this.ending = true;
    clearTimeout(this.timer);
    this.o.onState({ status: "ending" });
    if (this.live && this.socket) this.socket.end();
    else this.finish({ status: "idle" });
  }

  /** Leaving the page: drop everything now, no goodbye handshake. */
  dispose(): void {
    this.ending = true;
    this.finish({ status: "idle" });
  }

  private connect() {
    this.attempt++;
    this.o.onState({ status: "connecting", attempt: this.attempt });
    this.socket = new CallSocket({
      url: this.o.url ?? callUrl(),
      appId: this.o.appId,
      getToken: this.o.getToken,
      refresh: this.o.refresh,
      onEvent: (ev) => this.onEvent(ev),
      onAudio: (pcm) => this.player?.enqueue(pcm),
      onClose: (code) => this.onClose(code),
    });
    this.socket.connect();
  }

  private onEvent(ev: ServerEvent) {
    if (ev.type === "ready" && this.capture) {
      this.live = true;
      this.player = this.deps.makePlayer(this.capture.ctx, ev.output_sample_rate);
      this.o.onState({ status: "live", conversationId: ev.conversation_id });
    } else if (ev.type === "audio.stop" && ev.reason === "barge_in") {
      // The caller interrupted: stop playback now instead of letting queued agent audio finish.
      this.player?.stop();
    } else if (ev.type === "error" && ev.code === "auth_failed") {
      this.fail(SIGN_IN);
    }
    this.o.onEvent(ev);
  }

  private onClose(code: number) {
    if (this.failed || (this.ending && !this.live)) return;
    if (this.live || this.ending) {
      // A mid-call drop is never retried silently: the caller must see it.
      const normal = NORMAL_ENDS[code];
      if (normal || this.ending) return this.finish({ status: "idle", endedReason: normal });
      return this.fail(CLOSE_MESSAGES[code] ?? "The connection dropped and the call ended. Check your network and start a new call.");
    }
    // An expired token gets one refresh and one reconnect. A second 4401 falls through to the sign-in message.
    if (code === 4401 && !this.authRetried) {
      this.authRetried = true;
      void this.o.refresh().then((t) => (this.ending || this.failed ? undefined : t ? this.connect() : this.fail(SIGN_IN)));
      return;
    }
    const known = CLOSE_MESSAGES[code];
    if (known) return this.fail(known);
    if (!NETWORK_CLOSES.has(code)) return this.fail("The call could not start. Wait a moment, then start a new call.");
    if (this.attempt >= MAX_CONNECT_ATTEMPTS) return this.fail("Could not reach the voice server. Check your network and retry.");
    // Exponential backoff between network retries: 500 ms, then 1 s, then 2 s, within MAX_CONNECT_ATTEMPTS.
    this.timer = setTimeout(() => this.connect(), BACKOFF_BASE_MS * 2 ** (this.attempt - 1));
  }

  private fail(message: string) {
    this.failed = true;
    this.finish({ status: "error", message });
  }

  private finish(s: CallState) {
    clearTimeout(this.timer);
    this.live = false;
    this.player?.stop();
    this.capture?.stop();
    this.socket?.close();
    this.player = this.capture = this.socket = null;
    this.o.onState(s);
  }
}
