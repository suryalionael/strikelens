# StrikeLens user guide

For analysts. No coding needed once StrikeLens is running. If it is not running yet,
whoever set it up can follow [dev-setup.md](dev-setup.md).

In the pictures, the fight, the names, and the numbers are made up.

**Contents:** [Before you start](#before-you-start) ·
[1. Open the video](#1-open-the-video) ·
[2. Set up the fight](#2-set-up-the-fight) ·
[3. Tag strikes](#3-tag-strikes) ·
[4. Review suggestions](#4-review-suggestions) ·
[5. Check the stats](#5-check-the-stats) ·
[6. Export](#6-export) ·
[Hotkey cheat sheet](#hotkey-cheat-sheet) ·
[When something goes wrong](#when-something-goes-wrong)

## Before you start

- You need the fight as a video file on your computer. MP4 works best.
- **The video never leaves your computer.** Only your tags are saved.
- Tags save themselves. There is no save button.

![The tagger with a fight open](img/tagger.png)

## 1. Open the video

1. Click **Choose File** next to **Fight video** and pick the file.
2. Set **Frame rate** to match the file, so the arrow keys move exactly one frame. Byon
   videos on YouTube are usually 25 or 30 fps. If you do not know, leave it.

Each time you come back, pick the file again. The browser does not remember it.

## 2. Set up the fight

**New fight:** under **New fight**, fill in the event, date, and number of rounds, pick
the red and blue fighters (or **New fighter…**), and click **Create fight**.

**Continue a fight:** pick it under **Open a saved fight**. Your tags come back.

Then mark the rounds. A strike outside every marked round is not saved.

1. Move the video to the opening bell and click **Start round 1**.
2. Move it to the closing bell and click **End round 1**. Repeat for each round.
3. To fix a time, type over it, for example `3:59`. ▶ jumps the video there.

If the fight is stopped early, end the last round at the stoppage and leave the rest.

**Replays:** if a replay is shown inside a round, mark it with **Start replay**, then end
it. Strikes inside it are not counted, so nothing is counted twice.

## 3. Tag strikes

A tag is four choices: **who**, **what**, **result**, **where**. One key each.

![The tagging panel with a red kick being entered](img/tagging.png)

Press the first key at the moment of contact: that is the time the tag gets.

| You see | You press |
|---|---|
| Red lands a kick to the body | `Q` `K` `L` `2` |
| Red then misses a jab to the head | `J` `M` `1` |
| Blue's cross is blocked, target not needed | `W` `C` `B` `Enter` |

- The fighter stays selected, so most tags take three keys.
- Keys work in any order. Pressed the wrong one? Press the right one.
- The tag saves when all four are set. `Enter` saves it without a target.
- `Esc` clears a half-finished tag. `Ctrl+Z` (`Cmd+Z` on a Mac) undoes the last change.
- Every key also has a button you can click.

**To fix an older tag,** click its marker on the timeline, or **Edit** in the list of
latest tags. Change it or delete it there.

**A good way to work:** play at 0.5x, pause with `Space` when a combination starts, and
step through it with the arrow keys.

## 4. Review suggestions

If the computer vision step was run for the fight, StrikeLens has marked moments that may
be strikes. **Suggestions count for nothing until you confirm them.**

![A suggestion waiting for review](img/review.png)

1. Click **Review suggestions**. It starts with the round you are watching.
2. Press `Tab`. The video jumps to one second before the next suggestion.
3. It was a strike: set the weapon and result (`J` `L`), then press `Enter`.
4. It was not: press one key to say why.

| Key | Use it when |
|---|---|
| `F` | The fighter faked it |
| `S` | No strike: footwork, a clinch, a set-up |
| `O` | It was a strike, but by the **other** fighter |
| `D` | That strike already has a tag |
| `X` | None of these, or you do not want to say |

The reason teaches the model, so it is worth the same single key as `X`.

**Do not rely on suggestions to find every strike.** Today's model misses many and flags
many that are not strikes. After reviewing, watch the round once more and tag what is
missing. To tag by hand, click **Stop reviewing** first.

## 5. Check the stats

The stats sit below the tagging panel and update after every tag: attempts, landed,
accuracy, strikes per minute, strikes per round, weapon mix, and targets.

- A dash means there is nothing to calculate yet, such as accuracy with no attempts.
- A warning appears if some tags are not counted because they are outside their round or
  inside a replay.
- **Provisional** means the counting rule is not final. The rules in use are listed there
  and explained in [stat-definitions.md](stat-definitions.md).

## 6. Export

![The export buttons and card previews](img/export.png)

| Button | You get |
|---|---|
| **Preview cards** | A look at the four cards before saving them |
| **Download cards (PNG)** | Four 1080 x 1350 images, ready for an Instagram carousel |
| **Tags (CSV)** | Every confirmed tag, for a spreadsheet |
| **Stats (CSV)** | The numbers behind the cards |

Change **Credit line on each card** first if you want other wording. The browser may ask
once whether the page can download several files: allow it to get all four cards.

The cards contain no fight footage.

## Hotkey cheat sheet

Print this section.

| Fighter | | Weapon | | Result | | Target | |
|---|---|---|---|---|---|---|---|
| Red | `Q` | Jab | `J` | Landed | `L` | Head | `1` |
| Blue | `W` | Cross | `C` | Missed | `M` | Body | `2` |
| | | Hook | `H` | Blocked | `B` | Legs | `3` |
| | | Uppercut | `U` | | | None: save now | `Enter` |
| | | Kick | `K` | | | | |
| | | Teep | `T` | | | | |
| | | Knee | `N` | | | | |
| | | Elbow | `E` | | | | |

| Video | | Review | | Fix | |
|---|---|---|---|---|---|
| Play, pause | `Space` | Next | `Tab` | Undo | `Ctrl+Z` / `Cmd+Z` |
| One frame | `←` `→` | Previous | `Shift+Tab` | Clear the tag | `Esc` |
| 5 seconds | `Shift` + `←` `→` | Confirm | `Enter` | | |
| 30 seconds | `Alt` + `←` `→` (`Option` on a Mac) | Reject | `X` | | |
| | | Feint | `F` | | |
| | | No strike | `S` | | |
| | | Other fighter | `O` | | |
| | | Duplicate | `D` | | |

## When something goes wrong

| What you see | What to do |
|---|---|
| "Cannot reach the API" | The StrikeLens server is not running. Start it, then reload the page |
| "outside every marked round" | Mark the round first, or fix its start and end |
| Keys do nothing | Open both a fight and its video. Then click an empty part of the page: keys are ignored while you type in a box |
| "This fight was set up with …" | You opened a different video file. The times will not match unless it is the same video |
| "Set the weapon and outcome first" | A suggestion needs both before `Enter` confirms it |
| A tag is missing from the stats | It may be outside its round or inside a replay. The stats panel says how many |
