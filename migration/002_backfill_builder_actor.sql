-- Phase 3b: backfill builder_actor for rows delivered before the independence gate existed.
-- Source of truth is the append-only event log (actor of the latest MOMENTUM_DELIVERED).
-- Idempotent: only touches NULL builder_actor rows.

BEGIN IMMEDIATE;

UPDATE workflows
SET builder_actor = (
  SELECT e.actor FROM events e
  WHERE e.workflow_id = workflows.id AND e.event_type = 'MOMENTUM_DELIVERED'
  ORDER BY e.seq DESC LIMIT 1
)
WHERE builder_actor IS NULL
  AND EXISTS (
    SELECT 1 FROM events e
    WHERE e.workflow_id = workflows.id AND e.event_type = 'MOMENTUM_DELIVERED'
  );

COMMIT;
