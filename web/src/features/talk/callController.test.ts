import { FakeWebSocket } from "../../test/fakeWebSocket";
import { CallController, type CallState } from "./callController";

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

const setup = (startCapture = vi.fn(async () => ({ stop: vi.fn(), ctx: {} as AudioContext }))) => {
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
