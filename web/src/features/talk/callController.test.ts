import { FakeWebSocket } from "../../test/fakeWebSocket";
import type { Capture } from "./audio/capture";
import { CallController, type CallDeps, type CallState } from "./callController";

const READY = { type: "ready", conversation_id: "c1", output_sample_rate: 24000, max_call_s: 600 };
beforeEach(() => {
  FakeWebSocket.instances = [];
  vi.stubGlobal("WebSocket", FakeWebSocket);
  vi.useFakeTimers();
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const setup = (startCapture: CallDeps["startCapture"] = vi.fn(async () => ({ stop: vi.fn(), ctx: {} as AudioContext }))) => {
  const states: CallState[] = [];
  const player = { enqueue: vi.fn(), stop: vi.fn(), playing: false };
  const ctl = new CallController(
    { appId: "a", url: "ws://h/x", getToken: () => "t", refresh: async () => null, onState: (s) => states.push(s), onEvent: vi.fn() },
    { startCapture, makePlayer: () => player, supported: () => true },
  );
  return { ctl, states, player, startCapture, last: () => states[states.length - 1] };
};

it("goes idle -> connecting -> live on ready and flushes the player on barge-in", async () => {
  const { ctl, player, last } = setup();
  await ctl.start();
  const ws = FakeWebSocket.instances[0] as FakeWebSocket;
  ws.open();
  ws.serverJson(READY);
  expect(last()).toEqual({ status: "live", conversationId: "c1" });
  ws.serverJson({ type: "audio.stop", turn_id: "t", reason: "barge_in" });
  expect(player.stop).toHaveBeenCalled();
});

it("retries with backoff before the call starts, never after", async () => {
  const { ctl, last } = setup();
  await ctl.start();
  FakeWebSocket.instances[0]?.close(1006);
  await vi.advanceTimersByTimeAsync(600);
  expect(FakeWebSocket.instances).toHaveLength(2);
  const ws = FakeWebSocket.instances[1] as FakeWebSocket;
  ws.open();
  ws.serverJson(READY);
  ws.close(1006);
  await vi.advanceTimersByTimeAsync(60_000);
  expect(FakeWebSocket.instances).toHaveLength(2);
  expect(last()).toMatchObject({ status: "error" });
});

it("explains a denied microphone", async () => {
  const denied = vi.fn(async () => {
    throw new DOMException("no", "NotAllowedError");
  });
  const { ctl, last } = setup(denied);
  await ctl.start();
  expect(last()).toMatchObject({ status: "error", message: expect.stringContaining("allow microphone access") });
});

it("auth_failed error and 4401 close ask the user to sign in again", async () => {
  const { ctl, last } = setup();
  await ctl.start();
  const ws = FakeWebSocket.instances[0] as FakeWebSocket;
  ws.open();
  ws.serverJson({ type: "error", code: "auth_failed", message: "x" });
  expect(last()).toMatchObject({ status: "error", message: expect.stringContaining("sign in") });
});

describe("lifecycle fixes", () => {
  it("end() while the mic prompt is open leaves no socket and no live mic", async () => {
    let release: (c: { stop: () => void; ctx: AudioContext }) => void = () => undefined;
    const stop = vi.fn();
    const { ctl } = setup(vi.fn(() => new Promise<Capture>((r) => { release = r; })));
    const started = ctl.start();
    ctl.end();
    release({ stop, ctx: {} as AudioContext });
    await started;
    expect(stop).toHaveBeenCalled();
    expect(FakeWebSocket.instances).toHaveLength(0);
  });

  it("4401 before ready refreshes the token once and reconnects once, then fails", async () => {
    const refresh = vi.fn(async () => "fresh");
    const states: CallState[] = [];
    const ctl = new CallController(
      { appId: "a", url: "ws://h/x", getToken: () => "t", refresh, onState: (s) => states.push(s), onEvent: vi.fn() },
      { startCapture: async () => ({ stop: vi.fn(), ctx: {} as AudioContext }), makePlayer: () => ({ enqueue: vi.fn(), stop: vi.fn(), playing: false }), supported: () => true },
    );
    await ctl.start();
    FakeWebSocket.instances[0]?.close(4401);
    await vi.advanceTimersByTimeAsync(0);
    expect(refresh).toHaveBeenCalledTimes(1);
    expect(FakeWebSocket.instances).toHaveLength(2);
    FakeWebSocket.instances[1]?.close(4401);
    await vi.advanceTimersByTimeAsync(5000);
    expect(refresh).toHaveBeenCalledTimes(1);
    expect(FakeWebSocket.instances).toHaveLength(2);
    expect(states[states.length - 1]).toMatchObject({ status: "error", message: expect.stringContaining("sign in") });
  });

  it.each([
    [4403, "not available for calls"],
    [4429, "Too many calls"],
    [1011, "internal problem"],
  ])("close %i before ready fails with an actionable message and never retries", async (code, text) => {
    const { ctl, last } = setup();
    await ctl.start();
    FakeWebSocket.instances[0]?.close(code);
    await vi.advanceTimersByTimeAsync(60_000);
    expect(FakeWebSocket.instances).toHaveLength(1);
    expect(last()).toMatchObject({ status: "error", message: expect.stringContaining(text) });
  });

  it("1011 mid-call is an error and never retried", async () => {
    const { ctl, last } = setup();
    await ctl.start();
    const ws = FakeWebSocket.instances[0] as FakeWebSocket;
    ws.open();
    ws.serverJson(READY);
    ws.close(1011);
    await vi.advanceTimersByTimeAsync(60_000);
    expect(FakeWebSocket.instances).toHaveLength(1);
    expect(last()).toMatchObject({ status: "error", message: expect.stringContaining("internal problem") });
  });

  it("max length close 4000 ends the call with a reason", async () => {
    const { ctl, last } = setup();
    await ctl.start();
    const ws = FakeWebSocket.instances[0] as FakeWebSocket;
    ws.open();
    ws.serverJson(READY);
    ws.close(4000);
    expect(last()).toEqual({ status: "idle", endedReason: "Call reached its maximum length." });
  });

  it("dispose closes the socket and stops the mic at once", async () => {
    const stop = vi.fn();
    const { ctl } = setup(vi.fn(async () => ({ stop, ctx: {} as AudioContext })));
    await ctl.start();
    const ws = FakeWebSocket.instances[0] as FakeWebSocket;
    ws.open();
    ws.serverJson(READY);
    ctl.dispose();
    expect(stop).toHaveBeenCalled();
    expect(ws.readyState).toBe(3);
  });
});
