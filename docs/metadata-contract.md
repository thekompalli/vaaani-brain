# Brain Metadata Contract

Every Capsule, Chunk, Fact, Commitment, Decision, and Graph Edge must preserve enough metadata to answer:

- What is this?
- Where did it come from?
- Who or what is it about?
- Where does it live?
- What else is it linked to?
- When was it captured, learned, and valid?
- Is it current or historical?
- Is it approved?
- Can it be used in live meeting Packs?
- What source proves it?

## Capsule Metadata

```json
{
  "source_type": "text_note",
  "source_app": "mobile_share_sheet",
  "captured_at": "2026-05-04T14:00:00Z",
  "occurred_at": null,
  "space_id": "work",
  "home_thread_id": "work_inbox",
  "linked_thread_ids": [],
  "participants": [],
  "entity_mentions": [],
  "privacy_level": "normal",
  "pii_status": "unknown",
  "redaction_status": "not_required",
  "allow_in_vaaani": true,
  "pack_eligible": true,
  "realtime_eligible": true,
  "approval_state": "not_required",
  "routing_status": "inbox",
  "processing_status": "pending"
}
```

## One Home, Many Links

Each Capsule has exactly one `home_thread_id`. It can have many `linked_thread_ids`. This keeps the Brain structured while still allowing relationship-rich recall.

## Pack Eligibility

`allow_in_vaaani`, `pack_eligible`, and `realtime_eligible` are intentionally separate.

- `allow_in_vaaani`: usable by normal Brain AI features.
- `pack_eligible`: allowed inside prepared meeting Packs.
- `realtime_eligible`: allowed during active live assistant sessions.

## High-Impact Review

Facts and commitments should enter review when they affect current truth, money, deadlines, legal/medical/financial claims, privacy, ownership, or identity merging.

