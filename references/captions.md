# Captions: readable first, then beautiful

Sources: iart-ai `caption-animation`, HyperFrames caption notes, the user's reference short and their corrections, in our own words. The engine is `kairon/phrases.py`; the look is `house.yaml`.

## The house way (`captions.mode: "phrases"`)
- The line is split into **phrases by meaning**, 3-8 words, never across a sentence or a camera change of world.
- **One big word per phrase** in the accent face, the rest small and plain around it. Choose it by feeling (`hero`), not length. Numbers are always set in the strong face, never in the accent face.
- The whole phrase is on screen within about 0.4 s: small words rise in one after another, the big word is written on. It never waits for the voice, because the last word would then flash by. It lifts away together. One easing, no bounce.
- **Time to read comes first** (`house.yaml`, `reading`): at least 1.3 s each, about 16 letters a second, staying into pauses. Too short: the engine joins a phrase to its neighbour, never across a sentence or a scene.
- **Fast talkers need fewer words, not faster captions.** Above 21 letters a second the check fails: shorten with `trim`.
- The engine looks at the finished picture behind each phrase and then picks the calmest spot that is not on a face or under an app's buttons, and darkens the backing only as much as white words need (contrast 5:1). On a paper scene the words are printed in ink with no backing.

## What you decide in `edit.json`
- `breaks`: the time each phrase starts. Read the words aloud and break where you would breathe.
- `hero`: the words that carry the feeling. Not "the", not the longest word.
- `trim`: `[[from, to, "shorter words"]]`. Only words the speaker said there, in their order; anything else is refused. Never trim away a "not", an "if" or a number.
- `place`: `[[from, to, y]]` to fix a spot by hand, for example above a slider.
- `show`: only these parts are captioned (long form: key lines only).

## Rules from the user
- White words straight on the picture were rejected: "not readable". The dark backing fixed it. Keep it.
- Mixed fonts were rejected. Two families in a video, the same in captions, scenes and credits.
- Captions that leave too soon were rejected: "disappearing fast, you can't read".
- Words must move. Plain fades were rejected as "no text animation".

## Before you show anyone
Look at a full-size frame of every phrase at its last word, the brightest shots first. `report.json` lists each phrase with its place, contrast, backing and reading time.
