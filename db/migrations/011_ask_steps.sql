-- Ask's steps in the audit (Task G, G4b). One question turn is one interpretations row; each model step, tool
-- run, finish check, reply and reply check is one interpretation_steps row. The new columns are written in the
-- same insert as the rest of the step, so the insert-only grants, the row-level policies and the audit-once
-- trigger need no change. Whichever of 011 and 024 merges second lists every node name.
ALTER TABLE public.interpretation_steps
    DROP CONSTRAINT interpretation_steps_node_check,
    ADD CONSTRAINT interpretation_steps_node_check CHECK (node IN ('read', 'lookup', 'numbers', 'review', 'guard',
        'ask_step', 'ask_tool', 'ask_finish', 'ask_reply', 'ask_guard')),
    ADD COLUMN tool text CHECK (tool IS NULL OR length(tool) BETWEEN 1 AND 64),
    ADD COLUMN args_hash text CHECK (args_hash IS NULL OR args_hash ~ '^[0-9a-f]{64}$');

ALTER TABLE public.questions
    DROP CONSTRAINT questions_disposition_check,
    ADD CONSTRAINT questions_disposition_check CHECK (disposition IN ('pending', 'answered', 'answered_unverified',
        'clarify', 'partial', 'unsupported', 'refused', 'failed'));
