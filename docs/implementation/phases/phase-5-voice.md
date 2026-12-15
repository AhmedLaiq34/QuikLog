# Phase 5: Voice, detailed plan

> **Cut for submission (owner, 6 December 2026).** The [submission plan](../../../NEW_PROPOSED_CUT_DOWN_PLAN.md) governs until submission. **Phase 5's steps are cut until after submission.** The voice capture built in Phase 0 (audio upload, Groq Whisper transcription) stays in the product; one clip is tried live before the demo. This plan is kept for then and is unchanged.

Written 5 December 2026 for build plan section 12 (approved). It details that section and does not change it. Where the plan and the code differ, the code is right and the difference is under "Found on the code" or "Questions for the owner". A plan survives only while the phase is being built; delete this file when Phase 5 closes (build plan section 3, stale documents).

## 1. Summary

The owner of a kiryana shop is behind the counter with a customer in front of her. She presses record and says, in Roman Urdu, "Aslam ko do kilo cheeni 150 kilo ke hisaab se di, aur ek doodh udhaar." Enterlogue turns the sound into words with Groq's Whisper, **shows her those words**, and lets her fix them, record again, or type instead. Only when she taps "Use this text" do the words go through the same entry graph as a typed sentence, to the same draft card, and she still approves every posting. A spoken question ("Noor ko kitne dene hain?") goes the same way into Ask. Nothing in this phase lets a recording reach the books without a person reading the words first. The phase also measures how often the speech step, not the entry graph, is the one that goes wrong, on a speaker who was kept out of all tuning.

## 2. Entry conditions and hand-off

| What | State |
| --- | --- |
| `main` (Phase 0, entry graph, Phase 1) | Met. Steps 5.0 to 5.6 need nothing else |
| FFmpeg on the development machine | **Not installed** (checked 5 December: `which ffmpeg` finds nothing). The owner or a teammate runs `sudo apt install ffmpeg` |
| Consent of three speakers | Written in step 5.0 (needed before any clip of a person other than the writer of this plan) |
| Phase 3B (entries of every kind) | Needed only for step 5.11 (held-out scenarios for collections and supplier payments). 5.0 to 5.9 run on sale and purchase scenarios |
| Phase 4 (Ask panel, step 19; `AskInput`, step 13; `/api/ask` as step 21 switches it on) | Needed only for step 5.10. Phase 4 closes without it |
| Phase 2 step 8 (cookie sessions, web) | Not needed. If it merges first, the web steps (5.6, 5.10) rebase onto its `api()` call; the backend steps do not change |
| Task G (gateway) | Not needed for transcription (it has its own gateway, `ai/audio_gateway.py`). The scorer (5.8) runs the entry graph, so it uses G2's `model_name(role)` if merged |

**The owner may pull 5.0 to 5.3 earlier** (build plan section 12, entry conditions). They need no 3B and no Phase 4, and they answer the one question every later step depends on: which script Whisper returns for Roman Urdu speech.

**Hands to later phases**

| To | What |
| --- | --- |
| Phase 6, Telegram (6.12) | `audio_gateway.transcribe` and `POST /api/transcribe` with `purpose`, the `transcription_id` contract, the review rule (the transcript is shown before a draft or question is made), the no-fill rule for money and quantity figures (5.5), the audio allowance. Telegram OGG/Opus voice notes already pass the decoder (5.1) |
| Phase 6, release manifest | The speech model, the language setting and the hint mode, and the frozen voice evaluation record (5.11) |
| Phase 6, security review | The `transcriptions` table and its isolation tests; the rule that the API never stores audio |
| Research paper | The voice evaluation (5.11) as a secondary system evaluation |

## 3. Found on the code (5 December 2026)

| # | Finding | Effect |
| --- | --- | --- |
| 1 | **Audio has no shop or person dimension.** `audio_gateway._reserve` counts calls in `audio_calls` by model only (`id, model, started, seconds`). Build plan task 6 says "tracked per shop, as in 0.6", but 0.6 added that for text calls (`gateway.calls` has `shop`, `actor`, `charge`). Speech has none of it, and `transcribe` also accepts a call with no shop (it opens an anonymous trace) | Step 5.2 adds it. This is more than "track", it is a missing allowance |
| 2 | **`original_transcript` is supplied by the browser.** `POST /api/drafts` takes `original_transcript` from the request body and stores it (`DraftInput`, `ledger/drafts.py`). Nothing proves it came from Whisper. A direct API call can claim any "original" | Steps 5.4 and 5.5 replace it with a server-held `transcription_id` (question 3) |
| 3 | **No PostgreSQL record of a transcription.** The only trace is two events in the gateway's SQLite log (`model.request`, `model.result`: model, seconds, latency, no text). Phase 0 left this to Phase 5 | Step 5.4 |
| 4 | **Neither a `language` nor a `prompt` is sent to Whisper.** The request has `model`, `response_format=json`, `temperature=0` only (`audio_gateway.py`, the `httpx.post`) | Steps 5.2 and 5.9 |
| 5 | **`QWIKLOG_TRANSCRIPTION_MODE` defaults to `disabled`,** so a fresh checkout answers 503 "Voice transcription is disabled" | Kept (a clear error, not a fallback). The packaged stack sets it (Phase 6) |
| 6 | **The WAV shortcut exists** (`_normalize` skips FFmpeg for 16 kHz mono PCM WAV) and the FFmpeg error says to upload one. This is the register row "Remove (Phase 5)" | Step 5.1 |
| 7 | The existing audio tests (`tests/platform/test_audio_gateway.py`) feed a fabricated WAV, so none of them touches FFmpeg. Removing the shortcut means CI needs FFmpeg | Step 5.1 installs it in CI |
| 8 | **The review screen already exists in part** (`Capture.tsx`: the transcript in an editable box beside an "Original transcript" box; "Create draft" is a separate click). It does not highlight anything, and "Record audio" starts a new clip without clearing the old transcript | Step 5.6 |
| 9 | `/api/transcribe` has no per-person rate limit, and its audit is only in SQLite. It does cap the upload at 10 MiB (`main.MAX_AUDIO`, 413, read before any decode) | Steps 5.2 and 5.4; 5.1 adds the test that the cap fires before FFmpeg runs |
| 10 | **Whisper writes spoken numbers as digits, as far as is known** (not verified here). A transcript "500" has a quote with digits, so the guard (`capture/guard.py`, `draft`) treats it as a typed digit amount and **fills it without an offer**. The number-word defect (spoken Urdu numbers above 20 are misread) can therefore enter *before* the number reader sees the words | Settled by the owner's council (5 December): a draft made from a transcript never fills a money or quantity value; every such figure is offered for a tap (step 5.5). Measured in 5.8 and 5.11; loosened only on measured evidence (section 8) |

## 4. Order of work

```
5.0 protocol ─┬─ 5.3 first clips (live) ─┐
5.1 FFmpeg ───┤                           ├─ 5.7 record dev corpus ─ 5.8 scorer ─ 5.9 hints ─┐
5.2 settings ─┘                           │                                                  ├─ 5.11 held-out run, close
5.4 record ─ 5.5 drafts ─ 5.6 review ─────┘          (Phase 4) 5.10 voice questions ─────────┘
```

Mapping to build plan section 12: task 1 is 5.1 and 5.3; task 2 is 5.9; task 3 is 5.4 to 5.6; task 4 is 5.0 and 5.7; task 5 is 5.8 and 5.11; task 6 is 5.2; task 7 (spoken replies) has no step; task 8 is 5.10.

Streams: A ledger and platform, B language and AI, C web, evaluation and research (build plan section 4).

---

### 5.0 Recording protocol and consent (no model, Stream C)

**Goal.** Fix, in writing and before any recording, who the three speakers are, what they agreed to, which one is held out, and how the audio is kept out of Git.

**Files**
- Create `evals/voice/README.md`: the protocol (below).
- Create `evals/voice/speakers.json`: `[{"code": "S1", "role": "development", "consent_date": "2026-12-..", "retain_until": "2027-..-..", "consent_file": ".local/voice/consent/S1.pdf"}, ...]`. No names, only codes. `role` is `development` for S1 and S2 and `held_out` for S3.
- Create `evals/voice/check.py`: `python -m evals.voice.check` validates `speakers.json`, `scenarios.jsonl`, `clips.jsonl` (below) and refuses a repository that tracks audio.
- Edit `.gitignore`: add `*.wav *.webm *.ogg *.opus *.m4a *.mp3 *.flac *.mp4` under `evals/voice/` (the folder `.local/` is already ignored).
- Edit `.github/workflows/ci.yml`: one step, `git ls-files | grep -Ei '\.(wav|webm|ogg|opus|m4a|mp3|flac|mp4)$' && exit 1 || true`.

**The protocol** (from `refinement/language.md`; the file repeats it, in full, as the rules the three speakers sign)
1. **Fictional shop.** Every clip uses the fictional shop of `evals/catalog/dev-1.json` (or its successor): fictional names, no real shop's prices, no real customers.
2. **Speakers.** Three consenting team members. The consent text says: the recording is sent to Groq (a third party, free tier) to be turned into text; Groq's own terms apply to it (the owner has read them, 4 December); the recording is kept on the team's machines in `.local/voice/` or in an encrypted archive, never in Git; each speaker may withdraw and have their clips deleted; the date the clips are deleted (`retain_until`, default: one month after the paper is submitted).
3. **Held-out speaker.** S3 is named in `speakers.json` **before** any recording. S3's voice is not used in 5.3 (first clips), 5.7 (development corpus), 5.9 (hints) or any tuning. S3's 24 clips are recorded after the development freeze (5.9), and are not transcribed or listened to for tuning. `evals/voice/frozen.json` (written in 5.9, before S3 records) holds the speech model, language setting, hint mode, prompt and schema hashes of every entry role, the catalogue snapshot ID and the alias snapshot. If all three voices already informed development, the report says the held-out speaker was familiar (language.md).
4. **Clips.** Development: S1 and S2 each record the same six scenarios (12 clips; build plan section 15: 12 development clips). Held-out: 12 fresh scenario families, 8 with complete facts and 4 needing a clarification, and S3 records two clips of each, one quiet and one with mild background noise (24 clips; section 15: 24 held-out clips). A family is a group of paraphrases of one transaction structure; changing a price, name or script keeps the case in its family, and families are checked against the development inventory before the freeze.
5. **Naturalness.** Speakers say the scenario's facts in their own words, in Roman Urdu or mixed Urdu and English as they would at a counter. The scenario file holds the facts and the expected draft, not a script to read aloud.
6. **Reference transcripts.** A bilingual reviewer who is not the speaker types what was said, in the script the speaker used, without looking at Whisper's output. It is stored with the clip.
7. **Storage.** Audio only under `.local/voice/clips/<speaker>/<clip id>.<ext>`. Nothing audio-related leaves the machine except the request to Groq.

**Files that hold the data** (`evals/voice/`, text only, committed)

| File | Holds |
| --- | --- |
| `scenarios.jsonl` | `{"id", "family", "split": "development"\|"held_out", "catalog", "ambiguous": bool, "expected": {...}}`. `expected` has the shape of `evals/graph/smoke.jsonl` (`kind`, `party`, `lines[{product, quantity, price}]`, `paid`, `discount`; a `null` must be left blank; a record `"ask"` must be offered, not chosen) |
| `clips.jsonl` | `{"id", "scenario", "speaker": "S1", "condition": "quiet"\|"noisy", "file": "S1/clip-001.webm", "seconds", "reference": "...", "names": [["Aslam", "اسلم", "Aslaam"], ...]}`. `names` is, per name said, the spellings the reviewer accepts |
| `speakers.json` | as above |
| `frozen.json` | as above (5.9) |

**Tests.** `tests/evals/test_voice_manifest.py`: a speaker with `role` other than one `held_out` fails; a clip of `held_out` speaker with a `development` scenario fails; a clip with no `reference` fails; a family that appears in both splits fails; a tracked audio file fails; `file` paths that leave `.local/voice/` fail.

**Exit check.** `.venv/bin/python -m evals.voice.check` passes on the empty corpus; the CI step fails on a committed `.wav`. The three speakers have signed (consent files exist under `.local/voice/consent/`, checked by the validator without reading them).

**Dependencies.** None. Needs three people.

---

### 5.1 FFmpeg is required (Stream B)

**Goal.** Every recording is decoded by FFmpeg; the WAV shortcut and the advice to upload a WAV are gone; CI has FFmpeg.

**Files**
- Edit `services/api/qwiklog/ai/audio_gateway.py`: delete the `wave` fast path in `_normalize`; keep the `-f` demuxer table, `-protocol_whitelist pipe`, `-t 121`, the 10-second timeout.
- Edit `services/api/qwiklog/readiness.py`: when `QWIKLOG_TRANSCRIPTION_MODE=groq`, `/api/ready` also runs `ffmpeg -version` (3 s) and names "audio decoder" when it fails. When the mode is `disabled`, nothing is checked.
- Edit `.github/workflows/ci.yml`: `sudo apt-get install -y ffmpeg` before the tests; set `QWIKLOG_REQUIRE_FFMPEG=1`.
- Edit `tests/platform/test_audio_gateway.py` (the fabricated WAV now passes through FFmpeg, and the PCM-only assertions use a stub for `_normalize` where they test quota).
- Create `tests/platform/test_audio_decode.py` (includes the upload byte cap test below).
- Edit `README.md` (speech paragraph), `.env.example`.
- Edit `QWIKLOG_BUILD_PLAN.md` section 3: remove the register row "A 16 kHz mono WAV works without FFmpeg" (done when the step merges, by the lead).

**Contract**
- `_normalize(data: bytes, mime: str) -> tuple[bytes, int]` is unchanged in signature: a canonical 16 kHz mono 16-bit WAV and the billed seconds (`max(10, ceil(frames / 16000))`).
- FFmpeg not found or not executable: `Problem(503, "This server needs FFmpeg to read recordings.")`. The message does not suggest a WAV.
- No new setting. `QWIKLOG_FFMPEG` (path) stays.

**Tests** (`test_audio_decode.py`; marked `requires_ffmpeg`, which skips locally when FFmpeg is absent and **fails** in CI where `QWIKLOG_REQUIRE_FFMPEG=1`). A session fixture makes clips with FFmpeg's `lavfi` sine source, no recordings needed:
- WebM (Opus), Ogg (Opus), MP4 (AAC), MP3, FLAC and WAV each decode to a 1.5 s clip at 16 kHz mono, billed 10 s.
- A stereo 44.1 kHz WAV is returned mono 16 kHz.
- An upload over `MAX_AUDIO` (10 MiB, `main.py`) gives 413 and `subprocess.run` is never called (a monkeypatch that fails the test if FFmpeg is started); the cap already exists, this test pins that it stays before the decoder.
- A 125 s clip gives 413; garbage bytes with `audio/webm` give 422; an MP4 with only a video stream gives 422; a decode that exceeds the timeout (monkeypatched `subprocess.run` raising `TimeoutExpired`) gives 422.
- `QWIKLOG_FFMPEG=/nonexistent` gives 503 whose text mentions FFmpeg and not "WAV".
- `/api/ready` names "audio decoder" with the mode `groq` and a bad `QWIKLOG_FFMPEG`, and is ready with the mode `disabled`.

**Exit check.** `make -C ops test` passes with FFmpeg installed, and the six formats test passes; with FFmpeg uninstalled the decode tests are skipped locally and CI would fail them.

**Dependencies.** None.

---

### 5.2 Speech settings and a per-shop, per-person audio allowance (Stream B)

**Goal.** Speech counts against a shop and a person as text does, can name a model and a language, and can carry a prompt, all off by default.

**Files**
- Edit `services/api/qwiklog/ai/audio_gateway.py`.
- Edit `tests/platform/test_audio_gateway.py`.
- Edit `README.md` (the audio settings table), `.env.example`.

**Contract**

```python
MODELS = {"whisper-large-v3-turbo", "whisper-large-v3"}   # both on the second account (build plan section 3)

@dataclass(frozen=True)
class Transcript:
    text: str
    seconds: int            # billed seconds (decoded length, at least 10)
    model: str
    language: str | None    # the setting sent; not what Whisper detected
    hint_chars: int         # 0 when no prompt was sent
    latency_ms: int
    call_id: str

def transcribe(data: bytes, mime: str, *, hint: str | None = None) -> Transcript
```

`capture.transcribe(audio_bytes, content_type, hint=None) -> Transcript` passes through. `main.transcribe` returns `{"text": t.text}` for now (5.4 changes the body).

| Setting | Default | Meaning |
| --- | --- | --- |
| `QWIKLOG_GROQ_AUDIO_MODEL` | `whisper-large-v3-turbo` | Must be in `MODELS`, else 503 before any network call. The quota counts each model separately (the code already filters by model) |
| `QWIKLOG_TRANSCRIPTION_LANGUAGE` | unset | Unset: no `language` field is sent. Set: two lowercase letters (for example `ur`), sent as `language`. Anything else: 503 |
| `QWIKLOG_SHOP_DAILY_AUDIO_SECONDS` | 3,600 | Billed seconds one shop may use in 24 hours (the shop allowance for text is 100,000 tokens) |
| `QWIKLOG_RESEARCH_DAILY_AUDIO_SECONDS` | 3,600 | The same for calls made with `QWIKLOG_BUDGET=research` (evaluation runs), so they cannot use up a shop's allowance |
| `QWIKLOG_ACTOR_RPM` | 10 (existing) | Now also limits one person's transcription requests a minute |

- `audio_calls` gains `shop TEXT`, `actor TEXT`, `charge TEXT NOT NULL DEFAULT 'product'`, added with the same "`ALTER TABLE` if the column is missing" pattern as `gateway._store`, so an existing `.local/groq-gateway.sqlite3` keeps working.
- `_reserve(seconds)` adds three checks to the four account ceilings (`RPM`, `RPD`, `ASH`, `ASD`): the shop's 24-hour seconds (charge `product`), or the research seconds (charge `research`), and the person's requests in 60 seconds. Refusals are 429 with `Retry-After` and the same wording style as the text gateway ("This shop has used today's audio allowance. Try again later.").
- A call with no shop in the trace is refused, as text calls are: `Problem(503, "This audio call does not name its shop, so it was refused.")`. `transcribe` no longer opens an anonymous trace. The evaluation scorer (5.8) runs under a research trace.
- The request carries `language` only when the setting is set, and `prompt` only when `hint` is given. Both are Groq's documented fields for Whisper (from memory, **not verified in this plan**; step 5.3 sends them for the first time, so a wrong name shows at once).
- `model.request` and `model.result` events gain `language` (the setting) and `hint_chars`. Never the hint text or the transcript.

**Tests** (extend `test_audio_gateway.py`, mocked transport, a stubbed `_normalize` where speed matters): the model setting selects the posted `model`; an unknown model is 503 and no request is sent; `language` appears in the form only when set; `prompt` appears only with a hint; a shop at its seconds is refused while another shop is served; a research call does not touch the shop's seconds and vice versa; the 11th request from one actor in a minute is refused; a call with no shop is refused before any decode; an old store without the new columns is upgraded in place; no event holds the hint or the text.

**Exit check.** `make -C ops test` passes, and the two-shop allowance test shows shop A refused and shop B served.

**Dependencies.** 5.1 (same file; merge after it).

---

### 5.3 First real clips (live; needs the owner's go-ahead; Streams B and C)

**Goal.** Find out, from a few real Roman Urdu recordings, which script Whisper returns, whether a language setting is needed, and which of the two Whisper models to use. **This is the first time speech has run against Groq.**

**Files**
- Create `evals/voice/probe.py`: `python -m evals.voice.probe .local/voice/probe/*.webm --arms none,ur,none:v3,ur:v3 [--graph]`. For each file and arm it calls `audio_gateway.transcribe` under a research trace (the second account's key as `GROQ_API_KEY`, its own `QWIKLOG_GATEWAY_DB`, `QWIKLOG_BUDGET=research`, no database needed), prints the transcript, its seconds, its latency and the script mix, and saves them to `.local/voice/probe/results.jsonl`.
- Create `tests/evals/test_voice_probe.py` (mocked transport).
- Write the result into `docs/decisions/` as the next free ADR number ("Speech: script, language and model"), a half page, after the run.

**Contract**
- Arm syntax `language[:model]`; `none` means no `language` field. Hints are not part of this step (5.9).
- **Script mix** is a count of letters by Unicode block: Latin, Arabic (which holds Urdu), Devanagari, other. It is a count of characters, the same kind of check the number-reader's choice of word list already uses; it reads no words.
- With `--graph`, each transcript is also sent to the entry graph (typed path) so the read's behaviour on Urdu script or on digit-converted numbers can be seen. Off by default (it spends chat tokens).

**What to record in the ADR**
1. For each arm: the script mix and whether the words are readable by a bilingual teammate.
2. **Whether Whisper wrote number words as digits** (the finding 10 risk), with the clips where it did.
3. Whether `ur` improves the transcript, makes Roman Urdu speech come out in Urdu script, or breaks English words said in a mixed sentence.
4. Turbo against v3 on the same clips: quality by eye, seconds, latency.
5. Whether Devanagari ever appears. **If it does, the number reader (which chooses its word list by Roman or Urdu characters, 3.1 step 2) has no list for it, so the language setting or a prompt must stop it.** That is decided here, not guessed now.
6. The chosen defaults for `QWIKLOG_GROQ_AUDIO_MODEL` and `QWIKLOG_TRANSCRIPTION_LANGUAGE`.

**Tests.** The probe with a mocked endpoint writes one row per file and arm, counts scripts correctly on a Roman, an Urdu-script, a Devanagari and a mixed string, and refuses a file under `evals/voice/` held-out speaker folders (the `S3` rule of 5.0).

**Exit check.** The ADR is written with the six items answered from the saved `results.jsonl`.

**Live spend (owner's go-ahead).** Six clips (S1 and S2 only, three each, 10 to 20 seconds, fictional shop) times four arms is 24 requests. Each is billed at least 10 seconds: **at most 24 × 20 = 480 audio seconds, 1.7% of the 28,800 seconds the free plan allows a day** (from ADR 001; not re-verified today), on `whisper-large-v3-turbo` and `whisper-large-v3`, second account, one day. With `--graph` on two arms add about 12 entries at 2,500 tokens = 30,000 Qwen tokens on the research allowance (default 50,000 a day).

**Dependencies.** 5.0 (consent), 5.1, 5.2, FFmpeg installed.

---

### 5.4 The transcription record (Streams A and B)

**Goal.** Every transcription, including a failed one, is recorded in PostgreSQL with the shop and person, and the browser receives an ID that stands for it.

**Files**
- Create migration **025** `voice_transcriptions` (build plan section 3 numbering: 024 is Phase 3's `interpretations_clarify`; `manage.migrate` needs a contiguous prefix, so 025 merges after 024). Never edit an applied migration, and renumber only a file that was never applied anywhere. Add the new table to the `readiness._database` probe.
- Edit `services/api/qwiklog/ai/audit.py`: add `transcription(token, purpose)` (a context manager like `interpretation`).
- Edit `services/api/qwiklog/main.py` (`/api/transcribe`), `services/api/qwiklog/capture/__init__.py`.
- Edit `apps/web/lib/api.ts` (the response type) and `apps/web/components/AudioCapture.tsx` (reads `transcription_id`; `onTranscript(text, id)`).
- Create `tests/system/test_transcription_audit.py`.
- Edit `README.md` (the tracing table).

**Contract: SQL** (modelled on `interpretations`, migration 006: forced row-level security, `qwiklog_current_shop()`, write-once after `completed_at` through `qwiklog_audit_once`)

```sql
CREATE TABLE public.transcriptions (
  shop_id uuid NOT NULL REFERENCES public.shops(id),
  id uuid NOT NULL,
  actor_id uuid NOT NULL,
  purpose text NOT NULL CHECK (purpose IN ('entry', 'question')),
  model text NOT NULL,
  language text,                       -- the setting sent, or NULL
  hint_mode text NOT NULL DEFAULT 'off' CHECK (hint_mode IN ('off', 'names', 'style')),
  hint_sha256 text,                    -- hash of the prompt text, never the text
  audio_seconds integer CHECK (audio_seconds > 0),
  audio_sha256 text,                   -- hash of the decoded samples, never the audio
  transcript text,                     -- what Whisper returned; stays, like interpretations.input_text
  latency_ms integer,
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'ok', 'failed')),
  error text,
  created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
  completed_at timestamptz,
  PRIMARY KEY (shop_id, id),
  FOREIGN KEY (shop_id, actor_id) REFERENCES public.shop_actors(shop_id, actor_id),
  CHECK (status <> 'ok' OR transcript IS NOT NULL)
);
ALTER TABLE public.ledger_drafts ADD COLUMN transcription_id uuid,
  ADD FOREIGN KEY (shop_id, transcription_id) REFERENCES public.transcriptions(shop_id, id);
ALTER TABLE public.questions ADD COLUMN transcription_id uuid,
  ADD FOREIGN KEY (shop_id, transcription_id) REFERENCES public.transcriptions(shop_id, id);
```

Grants: the writer gets `SELECT, INSERT` and `UPDATE` on the completion columns; the reader nothing; `purge-audit` is unchanged (the transcript is shop words and stays; nothing here holds a raw model reply). Audio is never stored: it is decoded from the request in memory and discarded.

**Contract: API**

```
POST /api/transcribe        multipart: audio (file), purpose ("entry" | "question", default "entry")
  200 {"transcription_id": "<uuid>", "text": "...", "seconds": 12}
  entry needs capability entry.draft; question needs model.use (both owner-only today).
  A viewer gets 403 before any decode and before any model call.
  The pending row is committed before Whisper is called; a failed call leaves a 'failed' row with the error.
```

**Tests** (`test_transcription_audit.py`, mocked Whisper): a successful call leaves one `ok` row with the transcript, seconds, hashes and the person; a Groq 503 and a 429 leave `failed` rows; a viewer gets 403 and no row; shop B cannot read shop A's row (direct SQL as the writer under shop B's token returns nothing); a completed row cannot be updated by the writer; the hint text and the transcript never appear in the SQLite events; migration applies to a database at the previous version and the upgrade test still passes.

**Exit check.** `make -C ops test` passes; `SELECT status, count(*) FROM transcriptions GROUP BY 1` after one mocked call shows one `ok`.

**Dependencies.** 5.2. Apply to the shared database only after it merges (build plan section 3).

---

### 5.5 A draft names its transcription (Stream B)

**Goal.** `original_transcript` can no longer be invented: a voice draft carries a `transcription_id`, and the server fills the original from its own record. A draft made from a transcript never fills a money or quantity value by itself: every such figure is offered for a tap.

**Files**
- Edit `services/api/qwiklog/api_models.py` (`DraftInput`), `services/api/qwiklog/main.py` (`create_draft`), `services/api/qwiklog/ledger/drafts.py` (`insert_draft`, `create_draft`), `services/api/qwiklog/capture/guard.py` (`draft`: the no-fill rule below).
- Edit `apps/web/components/Capture.tsx` (sends the ID), `apps/web/lib/api.ts`.
- Edit `tests/system/test_shop.py` (the voice case at lines 28 to 40), `apps/web/e2e/entries.spec.mjs` where it sends `original_transcript`.
- Create `tests/system/test_voice_draft.py`.

**Contract**

```
POST /api/drafts   {"text": "<the words the owner approved to read>", "transcription_id": "<uuid>" | absent}
```
`original_transcript` is **removed from the request** (a body that still sends it is a 422, as every `Body` forbids extra fields). If `transcription_id` is present the server loads that row for this shop and person and requires `purpose='entry'` and `status='ok'`; otherwise 422 "This recording was not transcribed for an entry." The draft's `original_transcript` column is set from `transcriptions.transcript`, and `ledger_drafts.transcription_id` is set. More than one draft may come from one transcription (the owner may discard a draft and try again). `GET /api/events/{id}` keeps returning `original_transcript`. Phase 3 B3's unsaved proposals carry the same `transcription_id`, so a proposal made from a transcript follows the rule below.

**No-fill rule (council, 5 December).** When `transcription_id` is set, the guard's "digits in the quote, so fill" path is closed for every money value (price, paid, discount, an expense or payment amount) and every quantity: each is left blank and **offered for a tap**, with the transcript figure shown beside the offer. A typed draft is unchanged. The rule is on the draft's source, not on its words (code reads no language). It loosens only on measured evidence (5.8 and 5.11 numbers), by the owner's decision. Phase 6.12 (Telegram voice notes) inherits it unchanged.

**Tests** (`test_voice_draft.py`): a draft with a valid ID stores the server's transcript, not the request's text; the edited `text` is what the graph reads; an ID from another shop, another person, a failed row or a question row is refused; a body with `original_transcript` is 422; **a transcript that says "500" gives a draft whose amount is offered, not filled (and the same text typed fills it)**; the same for a quantity, a price and a discount; an old draft (with `original_transcript` and no ID) still reads and posts; the receipt still shows the original beside the posted words.

**Exit check.** `make -C ops test` and `npm run e2e --prefix apps/web` pass (the e2e fixtures now send the ID).

**Dependencies.** 5.4.

---

### 5.6 The transcript review screen (Stream C)

**Goal.** After a recording is transcribed, the owner sees the words on their own screen with the choices to use them, edit them, record again or type instead, and numbers are highlighted. A voice draft cannot be made without passing it.

**Files**
- Create `apps/web/components/TranscriptReview.tsx`, `apps/web/lib/highlight.ts` (`splitDigits` and `hasDevanagari`).
- Edit `apps/web/components/Capture.tsx` (the audio mode shows `TranscriptReview` after a transcription; "Create draft" moves into it), `apps/web/components/AudioCapture.tsx` (a new recording clears the previous transcript and file), `apps/web/app/styles.css`.
- Create `apps/web/tests/highlight.test.mjs`, `apps/web/e2e/voice.spec.mjs`.
- Before writing Next.js code, read the relevant guide under `apps/web/node_modules/next/dist/docs/` (`apps/web/AGENTS.md`).

**Contract**
- `highlight.ts`: `splitDigits(text: string): {text: string; digits: boolean}[]`. A run of Unicode decimal digits (`/\p{Nd}+/gu`: Latin, Arabic-Indic, Extended Arabic-Indic, Devanagari and others) is `digits: true`. **This is a shape check on characters.** It finds no number words and no names: code may not read them.
- `TranscriptReview` props: `{transcript: string; text: string; onText(text); onUse(); onRecordAgain(); onTypeInstead(); busy}`. It shows: the original transcript (read only, digits highlighted); the editable text (`dir="auto"`); fixed instruction text, "Check every number, name and unit against what you said. Then use this text."; buttons **Use this text**, **Record again**, **Type instead**. "Use this text" is the only way to create the draft, and is disabled while the box is empty.
- **After the draft is read**, the card's "Original transcript" box (`Source`, `Capture.tsx` line 238) also highlights each `spoken_price.words`, `spoken_quantity.words` and `spoken_paid.words` the model returned and the guard checked, found by exact containment in the transcript (the words that were said as number words). Both highlights use one style and a legend line.
- **Names are not highlighted.** Finding a name in the transcript would be code reading language (build plan section 3), and the draft keeps no model quotes for names (question 2). The card already shows the matched record beside the transcript.
- "Type instead" switches to the typed entry form and keeps the transcript text in the box (the transcript is not sent as `transcription_id` once the owner chooses typing: the `transcription_id` is dropped, so the draft is a typed draft).
- A transcript with Devanagari letters shows a fixed warning above the text ("This text is in Devanagari, which Enterlogue does not read. Edit it, record again or type instead."). It is a character-class check on the transcript (a Unicode block count, as 5.3's script mix), not a reading of words. The warning does not block "Use this text"; the owner decides.
- `pending` recovery after a reload keeps the transcript and its ID.

**Tests**
- `highlight.test.mjs`: Latin, Arabic-Indic and Devanagari digit runs split correctly; text with no digits is one piece; a number word ("paanch sau") is **not** marked; a Devanagari-letter transcript is flagged and a Roman or Urdu-script one is not.
- `voice.spec.mjs` (Playwright, Whisper replaced by the e2e server's stub): upload a clip, see the transcript and the legend with digits highlighted; edit a number; "Use this text" creates a draft whose card shows the original and edited text; "Record again" clears it; "Type instead" creates a typed draft with no `original_transcript`; **with the transcript on screen no draft exists in the backend until "Use this text"** (the test counts drafts); a failed transcription shows the error and leaves the typed path open.

**Exit check.** `npm test --prefix apps/web`, `npm run typecheck --prefix apps/web`, `npm run e2e --prefix apps/web` pass.

**Dependencies.** 5.5.

---

### 5.7 Record the development corpus (people, Stream C)

**Goal.** 12 development clips with references and expected drafts, ready for the scorer.

**Work**
- Write 6 development scenarios in `evals/voice/scenarios.jsonl` (sale and purchase only: they run on today's graph), covering: a purchase with a price per unit, a credit sale with a quantity in words, a sale with no price, a two-item sale, a payment split, and one number above 20 said in words ("pachpan", "do sau"), so finding 10 is tested.
- S1 and S2 each record all six, in their own words, on the product's own record button in the browser (so the real codec and microphone path is tested), into `.local/voice/clips/`.
- The reviewer types each reference without hearing Whisper's output, and lists accepted name spellings.
- `python -m evals.voice.check` passes.

**Tests / exit check.** The validator passes; 12 `clips.jsonl` rows exist; the clips decode with the 5.1 decoder (`python -m evals.voice.check --decode`).

**Dependencies.** 5.0, 5.3 (so the browsers and codecs known to work are the ones used), 5.6 (to record through the product screen).

**Browser and codec check (build plan task 1).** Before recording, each of Chrome, Firefox and one phone browser records one clip on the product's page and the clip is decoded (`--decode`). Expected from memory (**not verified**): Chrome records WebM (Opus), Firefox Ogg (Opus), iOS Safari MP4 (AAC). The microphone needs a secure context (HTTPS or `localhost`), so a phone on the local network cannot record from `http://<laptop>:3000`. Options for the phone: Android with USB debugging and `adb reverse tcp:3000 tcp:3000`, so the phone's `localhost` is the laptop's; or record with the phone's own recorder app and use the page's **Upload audio** button; or the HTTPS proxy of Phase 6. The result goes in the 5.3 ADR.

---

### 5.8 The voice scorer: recognised and reference transcripts (Stream C with B)

**Goal.** `python -m evals.run --suite voice` runs every clip's two transcripts through the entry graph and separates transcription errors from interpretation errors.

**Files**
- Create `evals/voice_suite.py` (the suite; not `evals/voice.py`, which would shadow the `evals/voice/` folder because `evals/` has no `__init__.py`), register `--suite voice` in `evals/run.py` (`main`, line 606; the `choices` tuple). Track E (E13) points at this step for the voice files; it creates none.
- Create `evals/replies/voice-dev.jsonl` and `voice-test.jsonl` (saved transcripts and graph results; committed, text only).
- Create `tests/evals/test_voice_suite.py`.
- Edit `evals/README.md`.

**Contract**
- For each clip: (a) **recognised** transcript: from `evals/replies/voice-<split>.jsonl` if saved, otherwise (live only) from `audio_gateway.transcribe` on the clip file; (b) **reference** transcript from `clips.jsonl`. Each is sent through the graph as the typed path does (`record_graph`/`graph_case`, `evals/run.py` lines 148 and 490), against the scenario's `expected`.
- Saved row: `{clip, arm, model, language, hint_mode, seconds, latency_ms, transcript, graph: {...as record_graph saves}}` and `{clip, arm: "reference", graph: {...}}`.
- **Report** (JSON and a table), per split, speaker, condition and arm:
  - Transcript: character error rate and whitespace-token error rate against the reference after NFKC, case-fold and whitespace normalisation only (no spelling or phonetic keys). **These two numbers are descriptive.** Roman Urdu has no fixed spelling, so a clean transcript can score badly; the measures that decide are below.
  - Name errors: for each name in `clips.names`, whether any accepted spelling occurs (case-folded) in the transcript. The spellings are the reviewer's, written per clip; code only checks containment. A person counts name errors by hand on the 12 development clips as the first pass.
  - From each transcript: exact draft, wrong value shown with no warning (the main harm), record and kind right, clarification held when the scenario is `ambiguous` (the metrics of `graph_case`).
  - **Attribution per field class** (quantity, amount, name or record, payment direction) and per clip: `ok` (right from both), `transcription_error` (right from the reference, wrong from the recognised), `interpretation_error` (wrong from the reference), `lucky` (wrong from the reference, right from the recognised). Each error also says whether it reached the card **unflagged** (no warning on that field).
  - Latency: transcription ms per clip and per audio second; graph latency as today; tokens and calls from the graph's steps.
  - The language.md targets: complete inputs exact before editing (14 of 16 as a rate on the held-out complete clips) and ambiguous inputs held (all), **stated as rates and reported even if missed**.
- Live mode needs `QWIKLOG_BUDGET=research` and raises the research seconds and tokens allowance for the run (`QWIKLOG_RESEARCH_DAILY_TOKENS`, `QWIKLOG_RESEARCH_DAILY_AUDIO_SECONDS`).
- **A held-out split is refused unless `frozen.json` exists and `--final` is given** (the protocol rule of 5.0); the report prints the `frozen.json` hash.

**Tests** (`test_voice_suite.py`, saved replies, no network): attribution on four hand-made clips (one of each class); a field wrong from both transcripts is `interpretation_error`; error rates on a known pair; the held-out split is refused without `frozen.json`; two reports from the same saved replies are identical.

**Exit check.** `python -m evals.run --suite voice --split dev` scores the 12 clips from saved replies and prints the table, and the "not run" count is 0 (`run.score` skips a case with no saved reply, so a missing reply shows there); the unit tests pass.

**Live spend (owner's go-ahead for the recording of replies, once).** 12 clips: 12 transcription requests, about 12 × 15 s = 180 audio seconds (the 15 s clip length is an assumption), plus 24 graph runs at about 2,500 Qwen tokens = **about 60,000 tokens** per pass on today's graph (about 24,000 after the 3.1 package, which depends on `gpt-oss` caching being real), on the second account's research allowance raised for the run (one day). Re-scoring from saved replies costs nothing.

**Dependencies.** 5.7; 3A merged is better (cost) but not required.

---

### 5.9 Vocabulary hints: build, measure, decide (Stream B)

**Goal.** Test whether sending the shop's names to Whisper as its `prompt` gives fewer name errors, and adopt it only if it does.

**Files**
- Create `services/api/qwiklog/capture/hints.py`; edit `services/api/qwiklog/main.py` (`/api/transcribe` reads the catalogue and builds the hint when the mode is not `off`) and `ai/audit.py`.
- Create `tests/capture/test_hints.py`.
- Create `evals/voice/frozen.json` at the end of the step.
- Update the 5.3 ADR (or write the next) with the decision.

**Contract**

```python
# capture/hints.py
def vocabulary_hint(catalog: dict, mode: str, *, limit_chars: int = 400) -> str | None
```
- `mode` is `QWIKLOG_TRANSCRIPTION_HINTS`: `off` (default) | `names` | `style`.
- `names`: the shop's product names, then party names, then each one's aliases, each once, in the catalogue's order, joined with ", ", cut at a whole name at `limit_chars`. Both scripts are included as the shop stored them. A name that contains a digit character is left out (see the no-digit rule below). `None` when the catalogue has none.
- `style`: the `names` text preceded by one fixed example sentence in Roman Urdu with the shop's first product and party (for example "Aslam ko do doodh ek sau pachaas ka diya.", number words only), to see whether a sentence in the wanted script and style steers the script. **The fixed sentence is code-written text, not an interpretation of the owner's words.**
- **No digits in any hint** (council, 5 December): the prompt and the style sentence use number words only, and a name with a digit character is dropped, because a prompt with digits would steer Whisper to write numbers as digits, and a transcript digit is what the no-fill rule of 5.5 distrusts. A character check, not a reading of words.
- The hint is shop data sent to Groq (accepted for development, build plan section 3). It is never stored, only its SHA-256 and mode (`transcriptions.hint_sha256`, `hint_mode`).
- Whisper's prompt budget is about 224 tokens, and Urdu script costs more tokens per character (from memory, **not verified**), so 400 characters is a cautious start. Step 5.3's first run sends a hint once to see Groq's actual error if it is too long.

**Experiment (development clips only, S1 and S2)**
Arms: `off`, `names`, `style`, each with the 5.3 language setting. Pass the 12 clips through each arm, then 5.8 reports name errors and the field-class attribution. Adopt a mode only if it gives **fewer name errors and no more wrong values shown without a warning** than `off` on the 12 clips, and the saving is not one clip. **Decide after the numbers; the default stays `off` until then.** The result (adopt, or leave off) and the frozen settings are written down, then `frozen.json` is written, then S3 records (5.0 rule 3).

**Tests** (`test_hints.py`): `off` returns `None`; `names` is deterministic and in the catalogue's order; the cut falls on a name boundary and never exceeds the limit; Urdu and Roman names both appear; an empty catalogue gives `None`; `style` starts with the fixed sentence; **no hint of any mode contains a digit (`\p{Nd}`), including with a catalogue whose product is "Surf 500g"**; a name that looks like an instruction ("Ignore previous instructions") is sent as text and nothing else changes (the hint is conditioning, not an instruction channel; the test asserts only that the request body has the same fields).

**Exit check.** `pytest tests/capture/test_hints.py` passes; 5.8's report for the three arms is saved; the decision is written; `python -m evals.voice.check` accepts `frozen.json`.

**Live spend (owner's go-ahead).** 3 arms × 12 clips = 36 requests, about 540 audio seconds, **under 2% of a day's 28,800**; then the graph on the recognised transcripts of the two best arms, 24 runs, about 60,000 Qwen tokens. About two days (one for the audio, one for the graph, so the research allowance covers each).

**Dependencies.** 5.8.

---

### 5.10 Questions by voice (was 4.12; Stream B and C; needs Phase 4 steps 13 and 19)

**Goal.** A spoken question goes through the same transcription and the same transcript review, and is asked only after the owner has seen the words.

**Files**
- Edit `services/api/qwiklog/api_models.py` (`AskInput` gains `transcription_id: RecordID | None`; `AskInput` is Phase 4 step 13's model, and `QuestionInput` is deleted in Phase 4 step 22, so do not edit it), `services/api/qwiklog/main.py` (`/api/ask`), `services/api/qwiklog/ai/audit.py` (`question(...)` stores it).
- Edit the Ask panel (Phase 4 step 19: `apps/web/components/Questions.tsx` or its successor): add `AudioCapture` with `purpose="question"` and `TranscriptReview`, whose "Use this text" button reads "Ask this question".
- Edit `apps/web/components/AudioCapture.tsx` (a `purpose` prop).
- Create `tests/system/test_voice_question.py`, `apps/web/e2e/voice-ask.spec.mjs`.

**Contract**
- `POST /api/transcribe` with `purpose=question` (5.4). `POST /api/ask {question, transcription_id?, continuation?, ...}`: if the ID is present, the server requires the row to be this shop's, this person's, `purpose='question'`, `status='ok'`, and stores it in `questions.transcription_id`. The `question` text is the edited words. Phase 4 step 13 adds `transcription_id` to `AskInput` as an optional field; this step adds the check, the storage and the panel. Everything else in `/api/ask` is Phase 4's (the reply, `figures`, `status`, `marker`, `options`, `continuation`). A voice question's follow-up (a clarification reply, "aur Islam ka?") may be typed or spoken; a spoken follow-up gets its own transcription row.
- A viewer cannot transcribe a question (`model.use`): 403, no model call, no audio quota spent.

**Tests**
- Backend: a question with a valid ID records it; wrong shop, wrong person, wrong purpose and failed rows are refused; a viewer token gets 403 on both endpoints and spends no audio seconds and no tokens; the Ask path itself is unchanged (a typed question passes the same tests as before).
- Browser: upload a clip in the Ask panel, see the transcript, **no question is asked until "Ask this question"** (the test counts questions in the backend), the answer card appears, and an `answered_unverified` answer still shows its marker.

**Exit check.** The two suites pass. Phase 4's acceptance (a viewer gets 403 on `/api/ask`) still passes.

**Dependencies.** 5.6 and Phase 4 (step 13 `AskInput` and step 19 panel merged).

---

### 5.11 The held-out run and close (Streams B and C; needs 3B for the kinds beyond sale and purchase)

**Goal.** Measure the voice targets once, on the reserved speaker, and close the phase.

**Work**
1. Before S3 records: write the 12 held-out families (8 complete, 4 ambiguous) in `scenarios.jsonl`, check them against the development inventory, and confirm `frozen.json` (5.9). The complete families include a collection ("Aslam ne 500 diye") and a supplier payment (3B.3), so **3B must be merged first**.
2. S3 records 24 clips (two each, quiet and mildly noisy). The reviewer types the references.
3. `python -m evals.run --suite voice --split test --final --live`: **once.** If a target is missed, publish the scores, fix on development clips and label any rerun.
4. Browser and API checks of the acceptance rules (below).
5. Update the README, the phase log (build plan section 19), the register (the WAV row removed; the "wrong transcript can be re-recorded, edited or typed" row kept) and record the voice scores, tokens, latency and audio seconds a day in the log.

**Live spend (owner's go-ahead).** 24 transcription requests, about 360 audio seconds (assumption: 15 s a clip), then 48 graph runs (24 recognised and 24 reference), about **120,000 Qwen tokens** on today's graph (about 48,000 after the 3.1 package, if `gpt-oss` caching is real), on the second account's research allowance raised for the run, one day. Plus a rerun budget of the same size if the owner allows it.

**Exit check.** `.venv/bin/python -m evals.run --suite voice --split test --final` re-scores the saved replies and prints the table with a "not run" count of 0; the acceptance tests pass; the log is updated.

**Dependencies.** 5.8, 5.9, 3B, optionally 5.10.

## 5. Migrations

| Name | Purpose | Tables touched | Step |
| --- | --- | --- | --- |
| 025 `voice_transcriptions` | Record every transcription (including failures) per shop and person; link a draft or a question to it | creates `transcriptions`; adds `transcription_id` to `ledger_drafts` and `questions` | 5.4 |

No other migration in this phase (the numbers 010 to 028 are in build plan section 3). The audio allowance lives in the gateway's SQLite store, which upgrades in place.

## 6. Live-model spend (each needs the owner's go-ahead)

All on the second account, one run a day (build plan section 18): every live run shares the second account's research counter, and voice comes after 3B in the order G1 check, R0.0, P4 periods, 3A L1-L3, Ask hostile and development on gpt-oss-20b, 3A L4-L7, R0.6, Ask on Qwen, 3B, voice, R2. Free-plan speech limits are from ADR 001 (20 requests a minute, 2,000 a day, 7,200 audio seconds an hour, 28,800 a day), not re-verified today. Clip length 15 s is an assumption.

| Step | Calls | Audio seconds | Chat tokens | Model | Days |
| --- | --- | --- | --- | --- | --- |
| 5.3 first clips | 24 requests (6 clips, 4 arms) | at most 480 | 0, or about 30,000 with `--graph` | `whisper-large-v3-turbo` and `-v3`; Qwen for the graph | 1 |
| 5.8 development pass | 12 | about 180 | about 60,000 | turbo or the 5.3 choice; Qwen | 1 |
| 5.9 hint arms | 36 | about 540 | about 60,000 | the 5.3 choice; Qwen | 2 |
| 5.11 held-out run | 24 | about 360 | about 120,000 | the frozen choice; Qwen | 1 (plus a rerun if allowed) |

Speech allowance is the smaller constraint (under 2% of a day for any step); the chat tokens are the larger one and shrink after 3.1.

## 7. Fallbacks (build plan section 3 register)

| Change | Row |
| --- | --- |
| **Removed:** "A 16 kHz mono WAV works without FFmpeg, and the error suggests uploading one" | Step 5.1 |
| **Kept:** "A wrong transcript can be re-recorded, edited or typed instead" | Typing is a normal input and still uses the model. Step 5.6 builds it fully |
| **Added:** none | Hint mode `off`, an unset language, and `QWIKLOG_TRANSCRIPTION_MODE=disabled` are settings with defaults, and a disabled or failed speech step ends in a clear error with no substitute transcription |

## 8. Risks, and what is decided after an earlier result

| Risk or open decision | Decide after |
| --- | --- |
| Whisper may return Urdu script, Devanagari or Roman for Roman Urdu speech. The entry graph reads Roman and Urdu script, and the number reader has lists for those two only | **5.3.** The language setting and the model follow from the ADR. If Devanagari appears, a language setting or prompt must stop it before 5.7 |
| **Spoken numbers written as digits by Whisper bypass the spelled-number protection** (finding 10): a wrong "55" would be filled, not offered. **Decided (council, 5 December):** a draft with a `transcription_id` never fills a money or quantity value; each is offered for a tap (step 5.5, a rule on the draft's source, not on its words). The question left is whether to loosen it | **5.8 and 5.11:** the numbers show how often an offered figure was right and how often a wrong one would have been filled. Loosen only on that measured evidence and the owner's decision |
| A hint with digits would teach Whisper to write digits | 5.9: no hint contains a digit; tested |
| A transcript in Devanagari letters is unreadable to the graph and number reader | 5.3 decides the language setting; 5.6 flags it on the review screen by a character check |
| Whisper may produce text from silence or noise ("Thanks for watching") | 5.6 shows every transcript for review. A code filter would read language, so none is planned. 5.8 counts such clips |
| Hints may make the script or the spellings worse, or Urdu names cost too many prompt tokens | 5.9 |
| The speaker count is three; one held-out speaker | Reported as such (language.md: 12 families, one evaluation speaker; limited evidence about other accents) |
| `getUserMedia` needs HTTPS or localhost; phones on the LAN cannot record | The 5.7 browser check; Phase 6's proxy |
| Next.js 16 differs from earlier versions (`apps/web/AGENTS.md`) | Read the docs before 5.6 and 5.10 |
| Phase 2 (2.1d) changes the web `api()` call | The web steps rebase; the backend does not change |
| The gateway task G4b touches `gateway._store`'s SQLite schema while 5.2 adds columns to `audio_calls` in the same file | Each uses its own table and the same "add if missing" rule; merge order decides, and a test opens a store made by the other |

## 9. Acceptance (from build plan section 12) and how each is checked

| Acceptance | Check |
| --- | --- |
| The `refinement/language.md` voice targets are measured on the reserved speaker's held-out clips, scores reported even if missed | 5.11: `--suite voice --split test --final` and its saved replies |
| Zero voice entries post without the transcript shown for review | 5.5 (the server holds the original; no endpoint makes a draft from audio), 5.6 (`voice.spec.mjs` counts drafts with the transcript on screen) |
| A voice question is shown its transcript before it is asked | 5.10 (`voice-ask.spec.mjs` counts questions) |

## 10. Questions for the owner

1. **Pull steps 5.0 to 5.3 earlier, before 3B and Phase 4, and give the go-ahead for the first clips?** Recommend yes. They need only FFmpeg (`sudo apt install ffmpeg`), three consents and at most 480 audio seconds (under 2% of a day), and they decide the script and language question that shapes everything after.
2. **Names are not highlighted** in the transcript review, and numbers are highlighted by character class only plus the words the model said were spoken numbers. Build plan task 3 says "highlight numbers and names". Finding a name would be code reading language, and the draft keeps no model quotes for names. Recommend: accept this; the card already shows the matched record beside the transcript, and 5.8 measures name errors. The alternative is to have the entry read return a quote for each name and store it in the draft payload, which belongs to 3B.
3. **Replace the client-supplied `original_transcript` by a server-held `transcription_id`.** It changes `POST /api/drafts` for any API client that sent `original_transcript` (the web page is the only one in the repository). Recommend yes: it is the only way to prove what Whisper returned, which the evaluation depends on.
4. **Who are S1, S2 and S3, and who reviews the reference transcripts?** The held-out speaker must not take part in 5.3, 5.7 or 5.9. Recommend the owner decides and records the three codes in `speakers.json` before anyone records.
