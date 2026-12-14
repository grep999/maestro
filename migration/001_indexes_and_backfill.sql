-- Phase 3 migration: backfill cycle tags, dedupe open assignments, add indexes.
-- Run against the COPY first (see RUNBOOK Phase 3). Idempotent except steps that
-- only make sense pre-cutover; re-runs raise on the unique index only if violated.

BEGIN IMMEDIATE;

-- 1. Backfill per-cycle packet tags for legacy rows (packets belong to current cycle).
UPDATE workflows SET grounding_cycle = cycle WHERE grounding <> '{}';
UPDATE workflows SET momentum_cycle  = cycle WHERE momentum  <> '{}';
UPDATE workflows SET mastery_cycle   = cycle WHERE mastery   <> '{}';
UPDATE workflows SET candidate_submitted = 1
  WHERE stage IN ('MASTERY', 'REPETITION') AND momentum <> '{}';

-- 2. Dedupe open assignments: keep newest per (workflow, stage, role), cancel the rest.
UPDATE assignments SET status = 'CANCELLED'
  WHERE status IN ('PROPOSED', 'ACCEPTED', 'RUNNING')
    AND id NOT IN (
      SELECT id FROM (
        SELECT id,
               ROW_NUMBER() OVER (PARTITION BY workflow_id, stage, role
                                  ORDER BY created_at DESC, id DESC) AS rn
        FROM assignments
        WHERE status IN ('PROPOSED', 'ACCEPTED', 'RUNNING')
      ) WHERE rn = 1
    );

-- 3. Indexes (R2).
CREATE INDEX IF NOT EXISTS idx_events_wf ON events(workflow_id, seq);
CREATE INDEX IF NOT EXISTS idx_work_items_wf ON work_items(workflow_id, status);
CREATE INDEX IF NOT EXISTS idx_assignments_wf ON assignments(workflow_id, status);
CREATE UNIQUE INDEX IF NOT EXISTS uq_assignments_open
  ON assignments(workflow_id, stage, role)
  WHERE status IN ('PROPOSED', 'ACCEPTED', 'RUNNING');

COMMIT;
