// React hook that runs a voice call and exposes its state, transcript, mic level and timers to the talk page.
import { useCallback, useEffect, useReducer, useRef, useState } from "react";
import { useStore } from "react-redux";
import { refreshAccessToken } from "../../api/baseApi";
import type { RootState } from "../../app/store";
import { createLevelStore } from "./MicMeter";
import { CallController, realDeps, type CallState } from "./callController";
import type { ServerEvent } from "./callEvents";
import { emptyTranscript, transcriptReducer, type TranscriptState } from "./transcriptReducer";

/** What the call is doing right now, in terms the status line can phrase plainly. */
export type Phase = "listening" | "thinking" | "speaking";
/** The agent that is speaking, or was named in a handoff. `name` is set only once it is known. */
export interface Speaker { id: string; name?: string }
type TranscriptAction = ServerEvent | { type: "reset" };
const reducer = (s: TranscriptState, a: TranscriptAction) => (a.type === "reset" ? emptyTranscript : transcriptReducer(s, a));
// About 12 level updates a second, which is the rate MicMeter can show without re-rendering the page.
const LEVEL_EVERY_MS = 80;
// Loudness of a 16-bit PCM frame on a 0..1 scale. An RMS of 8000 or more fills the meter.
const rms = (pcm: ArrayBuffer) => {
  const s = new Int16Array(pcm);
  let sum = 0;
  for (const v of s) sum += v * v;
  return Math.min(1, Math.sqrt(sum / (s.length || 1)) / 8000);
};

/** Runs calls for one app. `start` ends any call still in progress first; `end` asks the server to finish the call. */
export function useCall(appId: string) {
  const store = useStore<RootState>();
  const [call, setCall] = useState<CallState>({ status: "idle" });
  const [transcript, dispatch] = useReducer(reducer, emptyTranscript);
  const [phase, setPhase] = useState<Phase>("listening");
  const [callerTalking, setCallerTalking] = useState(false);
  const [speaker, setSpeaker] = useState<Speaker | null>(null);
  const [level] = useState(createLevelStore);
  const [notice, setNotice] = useState<string | null>(null);
  const [maxCallS, setMaxCallS] = useState(0);
  const [elapsed, setElapsed] = useState(0);
  const ctl = useRef<CallController | null>(null);
  const lastLevel = useRef(0);
  const live = call.status === "live";

  const onEvent = useCallback((ev: ServerEvent) => {
    dispatch(ev);
    switch (ev.type) {
      case "ready": setMaxCallS(ev.max_call_s); setPhase("listening"); break;
      case "speech.start": setCallerTalking(true); break;
      case "speech.end": setCallerTalking(false); setPhase("thinking"); break;
      case "audio.start": setPhase("speaking"); setSpeaker({ id: ev.agent_id }); break;
      case "agent.text.delta": setSpeaker((s) => (s?.id === ev.agent_id ? s : { id: ev.agent_id })); break;
      case "handoff": setSpeaker({ id: ev.to_agent.id, name: ev.to_agent.name }); break;
      case "audio.stop": setPhase("listening"); break;
      case "error": if (ev.code !== "auth_failed") setNotice(ev.message); break;
      default:
    }
  }, []);

  const start = useCallback(async () => {
    ctl.current?.end();
    dispatch({ type: "reset" });
    setElapsed(0);
    level.set(0);
    setNotice(null);
    setSpeaker(null);
    const c = new CallController(
      {
        appId,
        getToken: () => store.getState().auth.accessToken,
        refresh: refreshAccessToken,
        onState: setCall,
        onEvent,
      },
      {
        ...realDeps,
        startCapture: (onFrame) =>
          realDeps.startCapture((pcm) => {
            const now = Date.now();
            if (now - lastLevel.current >= LEVEL_EVERY_MS) {
              lastLevel.current = now;
              level.set(rms(pcm));
            }
            onFrame(pcm);
          }),
      },
    );
    ctl.current = c;
    await c.start();
  }, [appId, onEvent, store, level]);

  const end = useCallback(() => ctl.current?.end(), []);

  useEffect(() => {
    if (!live) return;
    const t = setInterval(() => setElapsed((e) => e + 1), 1000);
    return () => clearInterval(t);
  }, [live]);

  useEffect(() => () => ctl.current?.dispose(), []);

  return { call, transcript, phase, callerTalking, speaker, level, notice, maxCallS, elapsed, start, end };
}
