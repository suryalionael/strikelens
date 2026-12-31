// Mirrors shared/schema/*.json. Field names stay snake_case to match the API.

export type Corner = 'red' | 'blue'
export type Weapon = 'jab' | 'cross' | 'hook' | 'uppercut' | 'kick' | 'knee' | 'elbow' | 'teep'
export type Outcome = 'landed' | 'missed' | 'blocked'
export type Target = 'head' | 'body' | 'legs'
export type TagSource = 'human' | 'cv'
export type TagStatus = 'pending' | 'confirmed' | 'rejected'
export type RejectReason = 'feint' | 'no_strike' | 'wrong_fighter' | 'duplicate'

export interface Fighter {
  id: string
  name: string
  nickname: string | null
  gym: string | null
  country: string | null
}

export interface Round {
  number: number
  start_ms: number
  end_ms: number
}

export type SegmentKind = 'replay' | 'non_fight'

/** Video that is not live fight action. `end_ms` is exclusive. */
export interface Segment {
  kind: SegmentKind
  start_ms: number
  end_ms: number
}

export interface FightResult {
  winner: 'red' | 'blue' | 'draw' | 'no_contest' | null
  method: string | null
  round: number | null
}

export interface Fight {
  id: string
  event: string
  date: string
  red_fighter_id: string
  blue_fighter_id: string
  weight_class: string | null
  scheduled_rounds: number
  video_file: string | null
  rounds: Round[]
  segments: Segment[]
  result: FightResult | null
}

export type FightInput = Omit<Fight, 'id'>

export interface Tag {
  id: string
  fight_id: string
  round: number
  timestamp_ms: number
  fighter: Corner
  weapon: Weapon | null
  outcome: Outcome | null
  target: Target | null
  source: TagSource
  confidence: number | null
  status: TagStatus
  /** Why a CV suggestion was rejected. Null or left out on every other tag. */
  reject_reason?: RejectReason | null
  created_by: string
  created_at: string
}

/** What the tagger sends. The API fills in id, fight_id, and created_at. */
export type TagInput = Omit<Tag, 'id' | 'fight_id' | 'created_at'>

// GET /fights/{id}/stats. Calculated by apps/api/app/stats/core.py.

export interface StatSplit {
  attempts: number
  landed: number
  accuracy: number | null
  strikes_per_minute: number | null
}

export interface RoundSplit extends StatSplit {
  round: number
}

export interface MixEntry {
  attempts: number
  landed: number
  share: number | null
}

export interface TargetEntry {
  count: number
  share: number | null
}

export interface FighterStats {
  totals: StatSplit
  by_round: RoundSplit[]
  weapons: Record<string, MixEntry>
  weapon_groups: Record<string, MixEntry>
  targets_landed: Record<string, TargetEntry>
  targets_attempted: Record<string, TargetEntry>
}

export interface RoundInfo {
  number: number
  start_ms: number
  end_ms: number
  time_s: number
  partial: boolean
}

export interface FightStats {
  fight_id: string
  fight_time_s: number
  rounds: RoundInfo[]
  fighters: Record<Corner, FighterStats>
  uncounted_tags: number
  /** Confirmed tags inside a replay or non-fight segment, so not counted. */
  segment_tags: number
  provisional_rules: string[]
}
