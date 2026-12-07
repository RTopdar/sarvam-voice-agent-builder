import { FakeWebSocket } from "../../test/fakeWebSocket";
import { CallSocket } from "./callSocket";

beforeEach(() => {
  FakeWebSocket.instances = [];
  vi.stubGlobal("WebSocket", FakeWebSocket);
});
afterEach(() => vi.unstubAllGlobals());

const make = (over: Partial<ConstructorParameters<typeof CallSocket>[0]> = {}) => {
  const onEvent = vi.fn(), onAudio = vi.fn(), onClose = vi.fn();
  const sock = new CallSocket({
    url: "ws://h/api/v1/ws/conversations", appId: "app1", getToken: () => "tok", refresh: async () => "tok2",
    onEvent, onAudio, onClose, ...over,
  });
  sock.connect();
  const ws = FakeWebSocket.instances[0] as FakeWebSocket;
  return { ws, onEvent, onAudio, onClose, sock };
};

it("CallSocket sends auth first and the URL has no token", () => {
  const { ws } = make();
  ws.open();
  expect(ws.texts[0]).toEqual({ type: "auth", token: "tok", app_id: "app1" });
  expect(ws.url).not.toContain("tok");
});

it("CallSocket answers auth.expiring with auth.refresh", async () => {
  const { ws } = make();
  ws.open();
  ws.serverJson({ type: "auth.expiring", expires_in_s: 30 });
  await vi.waitFor(() => expect(ws.texts[1]).toEqual({ type: "auth.refresh", token: "tok2" }));
});

it("audio after audio.stop for the same turn is dropped", () => {
  const { ws, onAudio } = make();
  ws.open();
  ws.serverAudio();
  ws.serverJson({ type: "audio.stop", turn_id: "t", reason: "barge_in" });
  ws.serverAudio();
  ws.serverJson({ type: "audio.start", turn_id: "t2", agent_id: "a" });
  ws.serverAudio();
  expect(onAudio).toHaveBeenCalledTimes(2);
});

it("sendAudio only sends while open, close reports the code", () => {
  const { ws, sock, onClose } = make();
  sock.sendAudio(new ArrayBuffer(2));
  expect(ws.sent).toHaveLength(0);
  ws.open();
  sock.sendAudio(new ArrayBuffer(2));
  expect(ws.sent).toHaveLength(2);
  ws.serverClose(4401);
  expect(onClose).toHaveBeenCalledWith(4401);
});

it("a malformed JSON frame is ignored and the socket keeps working", () => {
  const { ws, onEvent } = make();
  ws.open();
  expect(() => ws.onmessage?.({ data: "{not json" })).not.toThrow();
  ws.serverJson({ type: "speech.start" });
  expect(onEvent).toHaveBeenCalledTimes(1);
});

it("the token is only ever in the auth message, never in the URL", () => {
  const { ws } = make({ getToken: () => "SECRET-abc123" });
  ws.open();
  expect(ws.url).not.toContain("SECRET");
  expect(ws.texts[0]).toMatchObject({ token: "SECRET-abc123" });
});

it("only audio for the current turn plays: stragglers between stop and the next start are dropped", () => {
  const { ws, onAudio } = make();
  ws.open();
  ws.serverJson({ type: "audio.start", turn_id: "t1", agent_id: "a" });
  ws.serverAudio(2);
  ws.serverJson({ type: "audio.stop", turn_id: "t1", reason: "barge_in" });
  ws.serverAudio(4);
  ws.serverJson({ type: "audio.start", turn_id: "t2", agent_id: "a" });
  ws.serverAudio(6);
  expect(onAudio.mock.calls.map((c) => (c[0] as ArrayBuffer).byteLength)).toEqual([2, 6]);
});
