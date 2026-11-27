/**
 * A1 — voice for the Ask screen: record in the browser, transcribe and read aloud
 * through the server (which holds the Sarvam key). Nothing is computed here, and
 * every failure comes back as a reason to show; the text box always stays.
 */
import { ApiError } from "../../lib/api";

export type Transcript = { available: boolean; text: string; language: string; reason: string };
export type Speech = {
  available: boolean; audio_base64: string; mime: string; language: string;
  chars: number; truncated: boolean; reason: string;
};

/** Sarvam's REST call is for audio under 30 s; stop a little before. */
export const MAX_SECONDS = 25;

const FIXTURE_REASON = "fixture mode: voice needs the running server and a Sarvam key";

async function post<T>(path: string, body: object): Promise<T> {
  const r = await fetch(path, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const reply = await r.json();
  if (!r.ok) throw new ApiError(reply.error ?? `${path} failed`, r.status, reply.kind);
  return reply as T;
}

function toBase64(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const fr = new FileReader();
    fr.onload = () => resolve(String(fr.result).split(",", 2)[1] ?? "");
    fr.onerror = () => reject(fr.error);
    fr.readAsDataURL(blob);
  });
}

export async function transcribe(blob: Blob, language: string): Promise<Transcript> {
  if (__USE_FIXTURES__) return { available: false, text: "", language, reason: FIXTURE_REASON };
  return post<Transcript>("/api/voice", {
    audio_base64: await toBase64(blob), language, mime: blob.type || "audio/webm",
  });
}

export async function speak(text: string, language: string): Promise<Speech> {
  if (__USE_FIXTURES__) {
    return { available: false, audio_base64: "", mime: "", language, chars: 0,
             truncated: false, reason: FIXTURE_REASON };
  }
  return post<Speech>("/api/voice/speak", { text, language });
}

/** Whether this browser can record at all (needs a secure origin, e.g. localhost). */
export function canRecord(): boolean {
  return typeof MediaRecorder !== "undefined" && !!navigator.mediaDevices?.getUserMedia;
}

/** One recording: start() asks for the microphone, stop() resolves with the clip. */
export class Recorder {
  private rec: MediaRecorder | null = null;
  private chunks: Blob[] = [];
  private timer: number | undefined;

  async start(onAutoStop: () => void): Promise<void> {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    this.chunks = [];
    this.rec = new MediaRecorder(stream);
    this.rec.ondataavailable = (e) => { if (e.data.size > 0) this.chunks.push(e.data); };
    this.rec.start();
    this.timer = window.setTimeout(onAutoStop, MAX_SECONDS * 1000);
  }

  stop(): Promise<Blob> {
    window.clearTimeout(this.timer);
    const rec = this.rec;
    return new Promise((resolve) => {
      if (!rec || rec.state === "inactive") { resolve(new Blob()); return; }
      rec.onstop = () => {
        rec.stream.getTracks().forEach((t) => t.stop());
        resolve(new Blob(this.chunks, { type: rec.mimeType || "audio/webm" }));
      };
      rec.stop();
    });
  }
}

/** Play a base64 clip; resolves when playback ends. */
export function play(s: Speech): Promise<void> {
  return new Promise((resolve, reject) => {
    const audio = new Audio(`data:${s.mime || "audio/wav"};base64,${s.audio_base64}`);
    audio.onended = () => resolve();
    audio.onerror = () => reject(new Error("the browser could not play the audio"));
    void audio.play().catch(reject);
  });
}
