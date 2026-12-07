import { FakeAudioContext, FakeWorkletNode } from "../../../test/fakeAudio";
import { FRAME_SAMPLES, startCapture } from "./capture";

it("startCapture requests processed mic audio and emits 512-sample PCM16 frames", async () => {
  const track = { stop: vi.fn() };
  const getUserMedia = vi.fn(async () => ({ getTracks: () => [track] }));
  vi.stubGlobal("navigator", { mediaDevices: { getUserMedia } });
  vi.stubGlobal("AudioContext", FakeAudioContext);
  vi.stubGlobal("AudioWorkletNode", FakeWorkletNode);
  const frames: ArrayBuffer[] = [];
  const cap = await startCapture((f) => frames.push(f));
  expect(getUserMedia).toHaveBeenCalledWith({
    audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 },
  });
  for (let i = 0; i < 13; i++) FakeWorkletNode.last?.emit(new Float32Array(128)); // 48k: 13 x 128 -> 554 samples
  expect(frames.map((f) => f.byteLength)).toEqual([FRAME_SAMPLES * 2]);
  cap.stop();
  expect(track.stop).toHaveBeenCalled();
  vi.unstubAllGlobals();
});
