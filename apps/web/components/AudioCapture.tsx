"use client";

import { useEffect, useRef, useState } from "react";
import { FileAudio, Mic, Square, Upload } from "lucide-react";
import { api } from "../lib/api";

interface Props {
  token: string;
  active: boolean;
  disabled: boolean;
  onTranscript: (text: string) => void;
  onBusy: (busy: boolean) => void;
}

export default function AudioCapture({
  token,
  active,
  disabled,
  onTranscript,
  onBusy,
}: Props) {
  const [stage, setStage] = useState<
    "idle" | "permission" | "recording" | "transcribing"
  >("idle");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState("");
  const recorder = useRef<MediaRecorder | null>(null);
  const stream = useRef<MediaStream | null>(null);
  const mounted = useRef(true);
  const recordingSession = useRef(0);
  const locked = useRef(false);
  const controller = useRef<AbortController | null>(null);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      controller.current?.abort();
      if (recorder.current?.state === "recording") recorder.current.stop();
      stream.current?.getTracks().forEach((track) => track.stop());
    };
  }, []);

  // Navigating away from entry ends the recording and retains the selected clip.
  useEffect(() => {
    if (!active) {
      recordingSession.current++;
      if (recorder.current?.state === "recording") recorder.current.stop();
    }
  }, [active]);

  function finish() {
    locked.current = false;
    if (mounted.current) {
      setStage("idle");
      onBusy(false);
    }
  }

  async function transcribe(audio: File) {
    if (locked.current || disabled) return;
    if (!audio.size || audio.size > 10 * 1024 * 1024) {
      setError("Choose an audio recording between 1 byte and 10 MiB.");
      return;
    }
    locked.current = true;
    onBusy(true);
    setError("");
    setStage("transcribing");
    const request = new AbortController();
    controller.current = request;
    try {
      const data = new FormData();
      // Browsers often give audio-only WebM and MP4 files a video or generic MIME type.
      const knownTypes: Record<string, string> = {
        webm: "audio/webm",
        mp4: "audio/mp4",
        m4a: "audio/mp4",
        mp3: "audio/mpeg",
        wav: "audio/wav",
        flac: "audio/flac",
        ogg: "audio/ogg",
      };
      const suffix = audio.name.split(".").pop()?.toLowerCase() ?? "";
      const mime = audio.type.startsWith("audio/")
        ? audio.type
        : knownTypes[suffix];
      data.append(
        "audio",
        mime && mime !== audio.type ? audio.slice(0, audio.size, mime) : audio,
        audio.name,
      );
      const result = await api<{ text: string }>(token, "/api/transcribe", {
        method: "POST",
        body: data,
        signal: request.signal,
      });
      if (!result.text?.trim())
        throw new Error(
          "The recording produced an empty transcript. Try another clip.",
        );
      if (mounted.current) onTranscript(result.text);
    } catch (cause) {
      if (mounted.current)
        setError(
          cause instanceof Error
            ? cause.message
            : "Transcription failed. Try again.",
        );
    } finally {
      controller.current = null;
      finish();
    }
  }

  async function record() {
    if (locked.current || disabled) return;
    if (
      !navigator.mediaDevices?.getUserMedia ||
      typeof MediaRecorder === "undefined"
    ) {
      setError(
        "Recording needs a supported browser on HTTPS or localhost. You can upload an audio file here.",
      );
      return;
    }
    locked.current = true;
    onBusy(true);
    setStage("permission");
    setError("");
    const session = recordingSession.current;
    try {
      const mic = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (!mounted.current || recordingSession.current !== session) {
        mic.getTracks().forEach((track) => track.stop());
        finish();
        return;
      }
      stream.current = mic;
      const type = [
        "audio/webm;codecs=opus",
        "audio/mp4",
        "audio/ogg;codecs=opus",
      ].find((candidate) => MediaRecorder.isTypeSupported(candidate));
      const device = new MediaRecorder(
        mic,
        type ? { mimeType: type } : undefined,
      );
      recorder.current = device;
      const chunks: BlobPart[] = [];
      device.ondataavailable = (event) => {
        if (event.data.size) chunks.push(event.data);
      };
      device.onstop = () => {
        mic.getTracks().forEach((track) => track.stop());
        recorder.current = null;
        stream.current = null;
        if (!mounted.current) return;
        const mime = device.mimeType.split(";")[0];
        const ext =
          mime === "audio/mp4" ? "m4a" : mime === "audio/ogg" ? "ogg" : "webm";
        if (chunks.length)
          setFile(new File(chunks, `shop-entry.${ext}`, { type: mime }));
        else
          setError("The recording was empty. Record again or upload a clip.");
        finish();
      };
      device.onerror = () => {
        if (mounted.current)
          setError(
            "The microphone stopped recording. Check the microphone and record again.",
          );
        if (device.state !== "inactive") device.stop();
      };
      device.start();
      setStage("recording");
    } catch (cause) {
      stream.current?.getTracks().forEach((track) => track.stop());
      recorder.current = null;
      stream.current = null;
      if (mounted.current)
        setError(
          cause instanceof Error
            ? cause.message
            : "Could not open the microphone.",
        );
      finish();
    }
  }

  return (
    <div className="audio-controls stack">
      <div className="toolbar">
        {stage === "recording" ? (
          <button
            type="button"
            className="btn secondary"
            onClick={() => {
              if (recorder.current?.state === "recording")
                recorder.current.stop();
            }}
          >
            <Square size={15} aria-hidden /> Stop recording
          </button>
        ) : (
          <button
            type="button"
            className="btn secondary"
            onClick={record}
            disabled={disabled || stage !== "idle"}
          >
            <Mic size={16} aria-hidden />{" "}
            {stage === "permission" ? "Opening microphone…" : "Record audio"}
          </button>
        )}
        <button
          type="button"
          className="btn secondary"
          disabled={disabled || stage !== "idle"}
          onClick={() => input.current?.click()}
        >
          <Upload size={16} aria-hidden /> Upload audio
        </button>
        <input
          type="file"
          ref={input}
          aria-label="Audio file"
          accept="audio/*,.m4a,.webm,.ogg,.mp3,.wav,.mp4,.flac"
          hidden
          onChange={(e) => {
            const selected = e.currentTarget.files?.[0];
            if (selected) {
              setFile(selected);
              setError("");
            }
            e.currentTarget.value = "";
          }}
        />
      </div>
      {stage === "recording" && (
        <p role="status" className="notice">
          Recording from your microphone…
        </p>
      )}
      {file && (
        <div className="toolbar">
          <span className="audio-name">
            <FileAudio size={16} aria-hidden /> {file.name}
          </span>
          <button
            type="button"
            className="btn secondary"
            onClick={() => transcribe(file)}
            disabled={disabled || stage !== "idle"}
          >
            {stage === "transcribing" ? "Transcribing…" : "Transcribe audio"}
          </button>
        </div>
      )}
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
    </div>
  );
}
