import { FakeAudioContext, FakeWorkletNode } from "../../../test/fakeAudio";
import { startCapture } from "./capture";

it("startCapture requests processed mic audio and forwards the worklet's frames", async () => {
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
  const pcm = new ArrayBuffer(1024);
  FakeWorkletNode.last?.emit(pcm);
  expect(frames).toEqual([pcm]);
  cap.stop();
  expect(track.stop).toHaveBeenCalled();
  vi.unstubAllGlobals();
});
