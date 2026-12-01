"use client";

import clsx from "clsx";
import { Mic, Pause, Play, RotateCcw, Square, Turtle, Volume2 } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import type { Audio } from "@/lib/types";

/**
 * Plays native-speaker audio when a recording exists. If none has been recorded yet,
 * it can fall back to the browser's built-in speech synthesis, clearly labelled as a
 * synthetic voice that is NOT a native Emirati speaker.
 */
export function AudioPlayer({ audio, text, compact, className }: { audio: Audio | null | undefined; text?: string; compact?: boolean; className?: string }) {
  const el = useRef<HTMLAudioElement | null>(null);
  const [playing, setPlaying] = useState(false);
  const [slow, setSlow] = useState(false);
  const [synthAvailable, setSynthAvailable] = useState(false);
  const [played, setPlayed] = useState(false);

  useEffect(() => {
    if (audio || !text || typeof window === "undefined" || !("speechSynthesis" in window)) return;
    const check = () => setSynthAvailable(window.speechSynthesis.getVoices().some((v) => v.lang.toLowerCase().startsWith("ar")));
    check();
    window.speechSynthesis.addEventListener?.("voiceschanged", check);
    return () => window.speechSynthesis.removeEventListener?.("voiceschanged", check);
  }, [audio, text]);

  const playSynth = useCallback(() => {
    if (!text) return;
    const synth = window.speechSynthesis;
    synth.cancel();
    const u = new SpeechSynthesisUtterance(text);
    const voices = synth.getVoices();
    u.voice = voices.find((v) => v.lang === "ar-AE") ?? voices.find((v) => v.lang.toLowerCase().startsWith("ar")) ?? null;
    u.lang = u.voice?.lang ?? "ar";
    u.rate = slow ? 0.6 : 0.9;
    u.onend = () => setPlaying(false);
    u.onerror = () => setPlaying(false);
    setPlaying(true);
    synth.speak(u);
  }, [text, slow]);

  const play = useCallback(() => {
    setPlayed(true);
    if (audio && el.current) {
      el.current.playbackRate = slow ? 0.7 : 1;
      el.current.currentTime = 0;
      el.current.play().catch(() => setPlaying(false));
      return;
    }
    playSynth();
  }, [audio, slow, playSynth]);


  if (!audio && !(text && synthAvailable)) {
    return compact ? null : (
      <p className={clsx("text-xs text-ink-500", className)}>Native-speaker audio hasn&apos;t been recorded for this yet.</p>
    );
  }

  return (
    <div className={clsx("flex flex-wrap items-center gap-2", className)}>
      {audio && (
        <audio ref={el} src={audio.url} preload="none" onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} onEnded={() => setPlaying(false)} />
      )}
      <button type="button" onClick={playing && audio ? () => el.current?.pause() : play}
        className={clsx("grid place-items-center rounded-full bg-emerald-700 text-ivory-50 shadow-soft transition hover:bg-emerald-800 active:scale-95", compact ? "size-9" : "size-12")}
        aria-label={playing ? "Pause" : played ? "Replay" : "Play pronunciation"}>
        {playing && audio ? <Pause className="size-4" /> : played ? <RotateCcw className="size-4" /> : compact ? <Volume2 className="size-4" /> : <Play className="size-5 translate-x-px" />}
      </button>
      <button type="button" onClick={() => setSlow((s) => !s)} aria-pressed={slow}
        className={clsx("inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-medium ring-1 transition", slow ? "bg-emerald-50 text-emerald-800 ring-emerald-200" : "text-ink-600 ring-ink-200 hover:bg-ink-100")}
        aria-label="Slower playback">
        <Turtle className="size-3.5" /> {compact ? "" : "Slower"}
      </button>
      {!audio && !compact && <span className="text-xs text-saffron-700">Synthetic preview voice. Not a native Emirati speaker.</span>}
      {audio && audio.native_speaker && !compact && <span className="text-xs text-emerald-700">Native Emirati speaker</span>}
    </div>
  );
}

/**
 * Record-and-compare: learners record themselves and listen back next to the reference.
 * Nothing is scored automatically; Al Ramsa does not fabricate pronunciation assessments.
 */
export function RecordCompare({ reference, referenceText }: { reference: Audio | null; referenceText?: string }) {
  const [recording, setRecording] = useState(false);
  const [url, setUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const rec = useRef<MediaRecorder | null>(null);

  useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);

  const start = async () => {
    setError(null);
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setError("Recording isn't supported in this browser.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const chunks: Blob[] = [];
      const mr = new MediaRecorder(stream);
      mr.ondataavailable = (e) => chunks.push(e.data);
      mr.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        setUrl((old) => { if (old) URL.revokeObjectURL(old); return URL.createObjectURL(new Blob(chunks, { type: mr.mimeType })); });
      };
      rec.current = mr;
      mr.start();
      setRecording(true);
    } catch {
      setError("Microphone access was blocked.");
    }
  };
  const stop = () => {
    rec.current?.stop();
    setRecording(false);
  };

  return (
    <div className="rounded-2xl bg-ivory-50 p-4 ring-1 ring-ink-200/70">
      <p className="text-sm font-medium text-ink-800">Practise saying it</p>
      <p className="mt-0.5 text-xs text-ink-500">Record yourself, then compare with the reference. Your recording stays on this device.</p>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <AudioPlayer audio={reference} text={referenceText} compact />
        {recording ? (
          <button type="button" onClick={stop} className="inline-flex items-center gap-2 rounded-full bg-coral-600 px-4 py-2 text-sm font-semibold text-white"><Square className="size-3.5" /> Stop</button>
        ) : (
          <button type="button" onClick={start} className="inline-flex items-center gap-2 rounded-full bg-white px-4 py-2 text-sm font-semibold text-ink-900 ring-1 ring-ink-200 hover:bg-ink-100"><Mic className="size-4 text-coral-600" /> Record</button>
        )}
        {url && <audio controls src={url} className="h-9 max-w-full" />}
      </div>
      {error && <p className="mt-2 text-xs text-coral-600">{error}</p>}
    </div>
  );
}
