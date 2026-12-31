# Evaluating strike suggestions

How we measure whether the CV suggestions are any good, and what we know so far.
The command is `strikelens-cv evaluate` ([cv/README.md](../cv/README.md#evaluation)).

## Matching rule

The truth is the analyst's **confirmed** tags. A suggestion matches a tag when:

- both name the same fighter, and
- their times are at most **700 ms** apart (`--tolerance-ms`). An analyst presses the
  first key a little before or after contact, and ADR 0011 used the same number.

Each suggestion and each tag is used once. When several pairings are possible, the one
with the most matches wins, then the one closest in time. Tags outside the marked
rounds or inside a replay or non-fight segment are left out, as in the stats.

## What is reported

| Number | Meaning |
|---|---|
| Precision | Share of suggestions that match a strike |
| Recall | Share of strikes that have a suggestion |
| F1 | The two combined |
| Per weapon | The same, counting only matches that also name the right weapon |
| Found | Share of a weapon's strikes with a suggestion, whatever weapon it named |
| Timing error | Suggestion time minus tag time. Median, and what 90% are within |
| Review | Confirmed, rejected (with reasons), pending, and strikes added by hand |

A value that cannot be worked out, such as precision with no suggestions, is shown as
`n/a`, never 0.

## Getting a fair score

1. **Tag the round completely.** Every strike, also the ones no model suggested. In a
   half-tagged round, a correct suggestion with no tag yet counts as wrong.
2. **Make the suggestions without `--post`.** With it, moments that already have a tag
   are skipped, so the model looks worse than it is.
3. **Use a fight the model was not trained on.** Settings chosen on a fight count as
   training on it.
4. **Expect recall to flatter a model whose suggestions were reviewed.** Strikes that no
   model suggested are easy to overlook. Tagging one round without suggestions first
   avoids this.

Confirming a suggestion keeps the model's own time, so those tags would show a timing
error of 0. They are left out of the timing numbers.

## First numbers (2026-12-31)

Madness 5, round 1, only the first 91 seconds (0:37 to 2:08), which is as far as the
review had got: 20 confirmed strikes.

| Model | Suggested | Matched | Precision | Recall | F1 | Median timing error |
|---|---|---|---|---|---|---|
| `motion-baseline@1` | 32 | 9 | 28% | 45% | 35% | 400 ms |
| `geometry@1` | 14 | 6 | 43% | 30% | 35% | 50 ms |

`geometry@1` named the right weapon in 2 of its 6 matches.

**Do not quote these as the accuracy of StrikeLens.** They are a first check that the
measurement works:

- Twenty strikes from one fighter pair are too few. One match more or less moves recall
  by 5 points.
- All 20 were confirmed from an earlier draft, and none were added by hand, so strikes
  the draft missed are not in the truth. Precision may be too low, recall too high.
- Suggestions placed at random would also match some strikes. With 32 suggestions and a
  700 ms tolerance, roughly a quarter of the strikes would be matched by luck.

What they do suggest: neither model is good enough to save an analyst much time yet, and
when `geometry@1` finds a strike it places it much closer to the moment of contact.

## Still needed

- One completely tagged round, then one completely tagged fight (#16, #27).
- A trained model (#24), scored here on a fight it has not seen (#28).
