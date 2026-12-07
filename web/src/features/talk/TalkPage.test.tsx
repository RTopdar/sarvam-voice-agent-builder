import { act, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { FakeAudioContext, FakeWorkletNode } from "../../test/fakeAudio";
import { FakeWebSocket } from "../../test/fakeWebSocket";
import { json, renderRoute, stubApi } from "../../test/utils";
import TalkPage from "./TalkPage";

const app = (o: object) => ({ id: "a1", name: "Bank", slug: "bank", general_instruction: "", default_language: "en-IN", orchestrator_agent_id: "g1", history_window: 20, is_active: true, created_at: "x", updated_at: "x", agent_count: 1, ready: true, ...o });
const agent = { id: "g1", app_id: "a1", name: "Asha", slug: "asha", languages: ["hi-IN"], voice: { model: "bulbul:v3", speaker: "anushka" }, is_orchestrator: true };
const READY = { type: "ready", conversation_id: "c1", output_sample_rate: 24000, max_call_s: 600 };
const audioCtxs: FakeAudioContext[] = [];
class RecordingContext extends FakeAudioContext {
  constructor() {
    super();
    audioCtxs.push(this);
  }
}
const track = { stop: vi.fn() };
let getUserMedia = vi.fn();

beforeEach(() => {
  FakeWebSocket.instances = [];
  audioCtxs.length = 0;
  getUserMedia = vi.fn(async () => ({ getTracks: () => [track] }));
  Object.defineProperty(navigator, "mediaDevices", { value: { getUserMedia }, configurable: true });
  vi.stubGlobal("WebSocket", FakeWebSocket);
  vi.stubGlobal("AudioContext", RecordingContext);
  vi.stubGlobal("AudioWorkletNode", FakeWorkletNode);
  stubApi({
    "GET /admin/apps": () => json([app({}), app({ id: "a2", name: "Draft", ready: false, orchestrator_agent_id: null })]),
    "GET /admin/apps/a1/agents": () => json([agent]),
  });
});
afterEach(() => vi.unstubAllGlobals());

const mount = (at = "/talk/a1") => renderRoute("/talk/:appId?", <TalkPage />, at);
const ws = () => FakeWebSocket.instances[0] as FakeWebSocket;
async function startCall() {
  mount();
  await userEvent.click(await screen.findByRole("button", { name: /start call/i }));
  await vi.waitFor(() => expect(FakeWebSocket.instances).toHaveLength(1));
  act(() => { ws().open(); ws().serverJson(READY); });
}
const send = (ev: object) => act(() => ws().serverJson(ev));

it("only ready apps are selectable", async () => {
  mount("/talk");
  const draft = await screen.findByRole("option", { name: /Draft.*needs an orchestrator/ });
  expect(draft).toBeDisabled();
  expect(screen.getByRole("option", { name: "Bank" })).toBeEnabled();
});

it("first run empty state links to apps", async () => {
  stubApi({ "GET /admin/apps": () => json([app({ ready: false })]) });
  mount("/talk");
  expect(await screen.findByText(/No app is ready/i)).toBeInTheDocument();
  expect(screen.getByRole("link", { name: /Bank/ })).toHaveAttribute("href", "/apps/a1");
});

it("empty state does not favour an app by its name", async () => {
  stubApi({ "GET /admin/apps": () => json([app({ ready: false }), app({ id: "a2", name: "Demo Bank", ready: false })]) });
  mount("/talk");
  expect(await screen.findByRole("link", { name: /add an orchestrator/ })).toHaveAttribute("href", "/apps/a1");
});

it("shows the 3 step strip, headphones advice and the speaking agent's voice", async () => {
  mount();
  expect(await screen.findByText("1 Pick an app")).toBeInTheDocument();
  expect(screen.getByText("3 Press Start and speak")).toBeInTheDocument();
  expect(await screen.findByText(/Use headphones/)).toBeInTheDocument();
  expect(await screen.findByText(/Asha/)).toBeInTheDocument();
  expect(screen.getByText(/anushka/)).toBeInTheDocument();
});

it("start requests mic then opens socket, with plain status transitions", async () => {
  await startCall();
  expect(getUserMedia).toHaveBeenCalled();
  expect(ws().texts[0]).toMatchObject({ type: "auth", app_id: "a1" });
  expect(screen.getByRole("status")).toHaveTextContent("Listening — speak now");
  send({ type: "speech.end" });
  expect(screen.getByRole("status")).toHaveTextContent("Agent is thinking…");
  send({ type: "audio.start", turn_id: "t1", agent_id: "g1" });
  expect(screen.getByRole("status")).toHaveTextContent("Agent is speaking — talk to interrupt");
  send({ type: "call.ended", reason: "client_end" });
  act(() => ws().serverClose(1000));
  expect(screen.getByRole("status")).toHaveTextContent("Call ended");
});

it("mic denied shows message and opens no socket", async () => {
  getUserMedia.mockRejectedValue(new DOMException("no", "NotAllowedError"));
  mount();
  await userEvent.click(await screen.findByRole("button", { name: /start call/i }));
  expect(await screen.findByRole("alert")).toHaveTextContent(/Microphone blocked.*lock icon/);
  expect(FakeWebSocket.instances).toHaveLength(0);
});

it("partial then final renders one caller line", async () => {
  await startCall();
  send({ type: "transcript.partial", utterance_id: 1, text: "hel" });
  send({ type: "transcript.partial", utterance_id: 1, text: "hello" });
  const log = within(screen.getByRole("log"));
  expect(log.getAllByText("hello")).toHaveLength(1);
  send({ type: "transcript.final", utterance_id: 1, text: "hello there", language: "en-IN" });
  expect(log.queryByText("hello")).not.toBeInTheDocument();
  expect(log.getAllByText("hello there")).toHaveLength(1);
});

it("streams agent text with whitespace, names the agent and shows a handoff banner", async () => {
  await startCall();
  send({ type: "agent.text.delta", turn_id: "t1", agent_id: "g1", text: "Hi " });
  send({ type: "agent.text.delta", turn_id: "t1", agent_id: "g1", text: "there" });
  expect(screen.getByText("Hi there")).toHaveStyle({ whiteSpace: "pre-wrap" });
  send({ type: "handoff", turn_id: "t1", from_agent: { id: "g1", name: "Asha" }, to_agent: { id: "g2", name: "Loans" }, announcement: "One moment, Loans will help" });
  const banner = within(screen.getByRole("log")).getByRole("note");
  expect(banner).toHaveTextContent("Asha → Loans");
  expect(banner).toHaveTextContent("One moment, Loans will help");
});

it("turn chips show computed cost and gap, with plain-language tooltips; unpriced says price unknown", async () => {
  await startCall();
  send({ type: "agent.text.delta", turn_id: "t1", agent_id: "g1", text: "A" });
  send({ type: "turn.done", turn_id: "t1", cost_inr: "0.42", interrupted: false,
    latency: { gap_ms: 850, llm_ttft_ms: 300, eos_ms: 120, greet_ms: 700 },
    usage: [{ stage: "llm", model_id: "m", units: { input_tokens: 10, output_tokens: 5, reasoning_tokens: 2 }, cost_inr: "0.4", estimated: false }] });
  send({ type: "agent.text.delta", turn_id: "t2", agent_id: "g1", text: "B" });
  send({ type: "turn.done", turn_id: "t2", cost_inr: null, interrupted: false, latency: {}, usage: [] });
  const chips = screen.getAllByRole("list", { name: "Turn numbers" });
  expect(within(chips[0] as HTMLElement).getByText("₹0.42 computed")).toBeInTheDocument();
  expect(within(chips[0] as HTMLElement).getByText("gap 850 ms")).toBeInTheDocument();
  expect(within(chips[0] as HTMLElement).getByText("LLM TTFT 300 ms")).toBeInTheDocument();
  expect(within(chips[0] as HTMLElement).getByText("tokens 10 in / 5 out / 2 reasoning")).toBeInTheDocument();
  expect(within(chips[1] as HTMLElement).getByText("price unknown")).toBeInTheDocument();
  expect(screen.getByText("gap 850 ms").closest("li")).toHaveAttribute("aria-label", expect.stringContaining("Under 1 second feels natural"));
  const strip = screen.getByLabelText("Latest timings");
  expect(strip).toHaveTextContent("Greeting");
  expect(strip).toHaveTextContent(/700\s*ms/);
});

it("barge-in flushes the player and tags the bubble interrupted", async () => {
  await startCall();
  act(() => ws().serverAudio());
  const source = audioCtxs[0]?.sources[0];
  send({ type: "agent.text.delta", turn_id: "t1", agent_id: "g1", text: "Long answer" });
  send({ type: "audio.stop", turn_id: "t1", reason: "barge_in" });
  expect(source?.stopped).toBe(true);
  expect(screen.getByText("interrupted")).toBeInTheDocument();
});

it("end call sends end and stops capture", async () => {
  track.stop.mockClear();
  await startCall();
  await userEvent.click(screen.getByRole("button", { name: /end call/i }));
  expect(ws().texts).toContainEqual({ type: "end" });
  send({ type: "call.ended", reason: "client_end" });
  act(() => ws().serverClose(1000));
  expect(track.stop).toHaveBeenCalled();
});

it("close 4401 shows session expired", async () => {
  await startCall();
  act(() => ws().serverClose(4401));
  expect(await screen.findByRole("alert")).toHaveTextContent(/sign in again/i);
});

it("timer counts up against max call length", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  try {
    await startCall();
    expect(screen.getByText("00:00 / 10:00")).toBeInTheDocument();
    await act(async () => { await vi.advanceTimersByTimeAsync(3000); });
    expect(screen.getByText("00:03 / 10:00")).toBeInTheDocument();
  } finally {
    vi.useRealTimers();
  }
});

it("explains the numbers in a collapsible panel", async () => {
  mount();
  await userEvent.click(await screen.findByText("What do these numbers mean?"));
  expect(screen.getByText(/Response gap/)).toBeVisible();
});

it("the streaming log is not a live region; finals are announced once in a polite hidden region", async () => {
  await startCall();
  expect(screen.getByRole("log")).toHaveAttribute("aria-live", "off");
  send({ type: "agent.text.delta", turn_id: "t1", agent_id: "g1", text: "Hel" });
  expect(screen.getByTestId("announcer")).toHaveTextContent("");
  send({ type: "transcript.final", utterance_id: 1, text: "my balance", language: null });
  expect(screen.getByTestId("announcer")).toHaveAttribute("aria-live", "polite");
  expect(screen.getByTestId("announcer")).toHaveTextContent("You said: my balance");
});

it("shows why a call ended (maximum length)", async () => {
  await startCall();
  act(() => ws().serverClose(4000));
  expect(await screen.findByText(/maximum length/i)).toBeInTheDocument();
});

it("shows non-fatal server errors with the server message", async () => {
  await startCall();
  send({ type: "error", code: "stt_unavailable", message: "Speech recognition is busy, try again." });
  expect(screen.getByRole("alert")).toHaveTextContent("Speech recognition is busy, try again.");
});

it("explains why Start is disabled until an app is picked", async () => {
  mount("/talk");
  expect(await screen.findByText(/Pick an app above/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /start call/i })).toBeDisabled();
});

it("leaving the page closes the socket and mic immediately", async () => {
  track.stop.mockClear();
  const { unmount } = mount();
  await userEvent.click(await screen.findByRole("button", { name: /start call/i }));
  await vi.waitFor(() => expect(FakeWebSocket.instances).toHaveLength(1));
  act(() => { ws().open(); ws().serverJson(READY); });
  unmount();
  expect(ws().readyState).toBe(3);
  expect(track.stop).toHaveBeenCalled();
});
