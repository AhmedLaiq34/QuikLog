-- Keep the received transcription alongside any owner-edited input.
ALTER TABLE public.ledger_drafts ADD COLUMN original_transcript text;
