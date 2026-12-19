# Sound: how to make it feel recorded, not generated

Rules gathered from open skills (barty-bart `sound-effects`, leonxlnx `real-sound` and `earshot`, iamaanahmad `audio-mixing`, calesthio `audio-mixing-mastering`), in our own words, adjusted for voice-led video. The engine does the arithmetic (`kairon/sound.py`); you make the choices.

## Choose
- **A sound needs a visible movement or a real turn in the story.** Ordinary cuts are silent. Most professional cuts are.
- About 4-6 effects in 40 seconds. `check` fails above 8 a minute, when two sit within 0.6 s, or when one has no `reason`.
- Give each effect a job:

| On screen | Kind | Lands |
|---|---|---|
| Something travels, shrinks or the camera pulls back | `whoosh`, as long as the move | its peak on the fastest moment |
| Something small arrives | `pop`, `tick` | on the frame |
| A switch, a button, a typed word | `click`, `typing` | on the frame |
| The number or line everything led to | `hit`, rarely | on the word |
| Something is coming | `riser` | peak on the arrival, then silence |

- One family of materials per video. Never the same take twice running: writing only the kind (`"whoosh"`) rotates takes; a full name (`"whoosh-main"`) picks one.

## Mix (automatic)
- Voice first: levelled, de-essed. Everything else is set against its loud syllables, not by fixed volume. `level` nudges one effect in dB.
- Whooshes and risers dip around 2.6 kHz so they never cover a word. Hits keep only their body.
- Quiet real room tone runs under everything, so no cut lands in digital silence. `room: false` turns it off.
- Music: `under` is how many dB below the voice (15-25). It ducks while someone speaks.

## Silence
Stop the music 0.15-0.5 s before the line that matters, and leave the line alone. A joke needs the same: silence under the look, nothing after the punchline.

## What sounds cheap
Synthesised beeps, sine pings and noise sweeps. A whoosh on every cut. A boom on every title. Shimmer for "magic". One sample machine-gunned. Music that ends mid-note. Any effect louder than the word beside it.

## Honest limit
You cannot hear. Report levels and timing, say the mix was not listened to, and ask the user to judge by ear.
