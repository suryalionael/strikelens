import type { Corner, Outcome, RejectReason, Tag, Target, Weapon } from '../api/types'
import { isFormControl } from '../player/keys'
import type { HotkeyAction } from './hotkeys'

/** How far before a suggestion the video starts, so the strike is seen coming. */
export const LEAD_MS = 1000

/**
 * Why a suggestion is wrong (#74). Each key rejects at once, in place of X. The keys
 * are ones no tagging or player key uses.
 */
export const REJECT_REASONS: readonly { reason: RejectReason; key: string; label: string }[] = [
  { reason: 'feint', key: 'f', label: 'Feint' },
  { reason: 'no_strike', key: 's', label: 'No strike' },
  { reason: 'wrong_fighter', key: 'o', label: 'Other fighter' },
  { reason: 'duplicate', key: 'd', label: 'Duplicate' },
]

/** A reason is a review key of its own: it rejects the suggestion for that reason. */
export type ReviewKey = 'next' | 'previous' | 'confirm' | 'reject' | RejectReason

/** What the analyst has set on the current suggestion before confirming it. */
export interface ReviewEdits {
  fighter?: Corner
  weapon?: Weapon
  outcome?: Outcome
  target?: Target
}

interface KeyInput {
  key: string
  ctrlKey: boolean
  metaKey: boolean
  altKey: boolean
  shiftKey: boolean
  target: EventTarget | null
}

/** Map a key to a review action, or null. The keys are listed in docs/tag-schema.md. */
export function reviewKeyAction(event: KeyInput): ReviewKey | null {
  if (event.ctrlKey || event.metaKey || event.altKey) return null
  if (isFormControl(event.target)) return null
  if (event.key === 'Tab') return event.shiftKey ? 'previous' : 'next'
  if (event.shiftKey) return null
  if (event.key === 'Enter') return 'confirm'
  const key = event.key.toLowerCase()
  if (key === 'x') return 'reject'
  return REJECT_REASONS.find((r) => r.key === key)?.reason ?? null
}

const isSuggestion = (tag: Tag) => tag.source === 'cv'

/** Which round to review: one round number, or null for the whole fight. */
export type RoundFilter = number | null

const inRound = (tag: Tag, round: RoundFilter) => round === null || tag.round === round

/** Pending CV suggestions at or above the confidence filter, in video order. */
export function pendingSuggestions(
  tags: readonly Tag[],
  minConfidence: number,
  round: RoundFilter = null,
): Tag[] {
  return tags
    .filter((t) => isSuggestion(t) && t.status === 'pending' && inRound(t, round))
    .filter((t) => (t.confidence ?? 0) >= minConfidence)
    .sort((a, b) => a.timestamp_ms - b.timestamp_ms || a.id.localeCompare(b.id))
}

/** How many CV suggestions above the filter have been confirmed or rejected. */
export function reviewProgress(
  tags: readonly Tag[],
  minConfidence: number,
  round: RoundFilter = null,
): { reviewed: number; total: number } {
  const inFilter = tags.filter(
    (t) => isSuggestion(t) && inRound(t, round) && (t.confidence ?? 0) >= minConfidence,
  )
  return {
    reviewed: inFilter.filter((t) => t.status !== 'pending').length,
    total: inFilter.length,
  }
}

/**
 * The suggestion to move to: the next (or previous) pending one by video time from
 * `fromMs`. Wraps around at the ends. Null when none is pending.
 */
export function stepSuggestion(
  pending: readonly Tag[],
  fromMs: number,
  direction: 1 | -1,
  currentId: string | null = null,
): Tag | null {
  const others = pending.filter((t) => t.id !== currentId)
  if (others.length === 0) return null
  if (direction === 1) return others.find((t) => t.timestamp_ms > fromMs) ?? others[0] ?? null
  return (
    [...others].reverse().find((t) => t.timestamp_ms < fromMs) ?? others[others.length - 1] ?? null
  )
}

/**
 * The round to review when review starts: the last round that started at or before
 * `ms` (so a break counts as the round before it), else the first round. Null when
 * there are no rounds.
 */
export function roundAt(
  rounds: readonly { number: number; start_ms: number }[],
  ms: number,
): number | null {
  const sorted = [...rounds].sort((a, b) => a.start_ms - b.start_ms)
  const started = sorted.filter((r) => r.start_ms <= ms)
  return (started[started.length - 1] ?? sorted[0])?.number ?? null
}

/** Apply a tagging key to the current suggestion's edits. Esc clears them. */
export function editSuggestion(edits: ReviewEdits, action: HotkeyAction): ReviewEdits {
  if (action.field === 'clear') return {}
  if (action.field === 'save') return edits
  return { ...edits, [action.field]: action.value }
}

/** The suggestion as it would be confirmed: its own values with the edits on top. */
export function withEdits(tag: Tag, edits: ReviewEdits): Tag {
  return { ...tag, ...edits }
}

export interface ConfirmPatch {
  fighter: Corner
  weapon: Weapon
  outcome: Outcome
  /** Left out when the analyst set no target. */
  target?: Target
  status: 'confirmed'
}

export type ConfirmPlan = { ok: true; patch: ConfirmPatch } | { ok: false; error: string }

/**
 * The PATCH that confirms a suggestion. A confirmed tag needs a weapon and an
 * outcome (tag.schema.json), so missing ones are named. The target is optional
 * (ADR 0010). The tag keeps `source: cv` and its confidence: only these fields change.
 */
export function planConfirm(tag: Tag, edits: ReviewEdits): ConfirmPlan {
  const merged = withEdits(tag, edits)
  const missing = (['weapon', 'outcome'] as const).filter((f) => merged[f] === null)
  if (missing.length > 0) {
    return { ok: false, error: `Set the ${missing.join(' and ')} first, then press Enter.` }
  }
  const { fighter, weapon, outcome, target } = merged
  if (weapon === null || outcome === null) {
    return { ok: false, error: 'Set the weapon and outcome first.' }
  }
  return {
    ok: true,
    patch: { fighter, weapon, outcome, ...(target ? { target } : {}), status: 'confirmed' },
  }
}
