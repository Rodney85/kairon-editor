# Kairon-Editor

**You record. Claude edits.** A video editor that runs on your own PC. You talk to Claude Code in plain words; it chooses the moments, cuts, writes the captions, adds scenes, sound and music, and checks its own work before exporting.

It makes long videos (16:9) and shorts for TikTok, Reels and YouTube Shorts (9:16).

## What you need
- Windows, with [Git for Windows](https://git-scm.com/download/win) (it includes Git Bash)
- [Python 3.12](https://www.python.org/downloads/), [Node.js 22](https://nodejs.org) and [FFmpeg](https://www.gyan.dev/ffmpeg/builds/) (the full build, added to your PATH)
- [Claude Code](https://claude.com/claude-code)
- 16 GB of memory and at least 10 GB of free disk. No graphics card needed

## Install (once)
In Git Bash:

```bash
git clone https://github.com/Rodney85/kairon-editor.git
cd kairon-editor
./setup.sh
```

Every line at the end should say `OK`. If one says `FIX`, it tells you what to do. The speech model downloads by itself the first time you edit.

## Make your first video
1. **Start a project**, one for each person, brand or client:
   ```bash
   ./kairon.sh new myname
   ```
2. **Add your recording** to `projects/myname/inbox/`.
3. **Open Claude Code in this folder and ask:**
   > Read SKILL.md. Edit my myname inbox into a 40 second reel.
4. **Watch the preview** and say what to change, for example "the ending is too sudden" or "fewer sounds". It remembers your taste for next time.
5. **Say "export it".** Your video is here:
   - Shorts: `projects/myname/jobs/<video>/shorts/<name>/final.mp4`
   - Long videos: `projects/myname/jobs/<video>/long/final.mp4`

### Things you can ask
- "Edit my inbox into a long video, then make 3 reels from it"
- "Clip 2 reels from this link"
- "Study this short, then edit mine in that style" (paste a link)
- "Use the clips in my broll folder where they fit"
- "Show me the storyboard before you render"

### Where things go
| Folder in your project | What to put there |
|---|---|
| `inbox/` | recordings to edit |
| `broll/` | extra clips and photos |
| `references/links.txt` | videos whose style you like, one link per line |
| `assets/music/` | your own music |
| `project.yaml` | who it is for, the feeling, your colours and fonts |
| `taste.md` | what you liked and rejected (Claude keeps this) |

## Use it from any folder (optional)
Create `~/.claude/skills/kairon-editor/SKILL.md`, with your own path:

```markdown
---
name: kairon-editor
description: Edit raw footage or a long video into finished long videos, reels, TikToks or Shorts.
---
Read C:\path\to\kairon-editor\SKILL.md and follow it. Run its commands from that folder.
```

## Commands
Claude runs these for you. To run one yourself: `./kairon.sh <command>` in Git Bash, or `kairon <command>` in the Windows command prompt. A video is written `project/video`.

| Command | What it does |
|---|---|
| `doctor` | checks that this PC is ready |
| `status` | lists projects, styles, waiting recordings and videos |
| `new <project>` | starts a project |
| `ingest <project>/<video>` | listens to and looks at the recordings |
| `draft <project>/<video> --name <short> --range c01:12.5-40` | makes a first cut |
| `storyboard <project>/<video> --name <short>` | one page to approve |
| `preview <project>/<video> --name <short>` | quick, small version with a scorecard |
| `render <project>/<video> --name <short>` | the final video |
| `learn <project>/<style> <link>` | studies the style of a video |
| `broll <project>` | indexes your extra clips |
| `sounds`, `kit` | lists the sounds and music, and the animated scenes |

## Change the look
`house.yaml` holds the shared look: fonts, text sizes, colours, how words move and how long captions stay. Put the same settings in a project's `project.yaml` to give that project its own branding.

## It will not export a bad video
The final export is refused until a preview of that exact version passes. Among other things it checks that captions can be read and stay long enough, that no words cover a face, that every sound has a reason, that every figure has a source, and that loudness suits social apps.

## Good to know
- Everything in `projects/` stays on your PC and is never uploaded to git. Back it up yourself.
- Videos are edited locally. Transcripts and still frames go to Claude, because that is how it edits.
- Original recordings are never changed.
- Time: a 40 second reel with animated scenes took about 9 minutes to preview on an 8-core PC with 16 GB of memory and no graphics card. Repeat previews reuse what has not changed.
- Low on space? Delete any `jobs/<video>/work/` folder.
- Only post other people's footage with their permission.

## Not there yet
Making a faceless video from just a topic, natural voiceover, locked reusable styles, beat-matched montages, podcasts filmed as separate camera files, and posting for you. Long videos have been tested less than shorts. Setup is for Windows only.

## Tests
```bash
PYTHONPATH="$(cygpath -w "$PWD")" .runtime/venv/Scripts/python.exe -m unittest discover -s tests -t .
```

## Licences
Sounds are CC0 and fonts use the SIL Open Font Licence; every file and its source is listed in `library/LICENSES.csv`. Music is downloaded from [Mixkit](https://mixkit.co/license/) under its own free licence. Animated scenes use [Remotion](https://www.remotion.dev/docs/license), which is free for individuals and small companies; larger companies need a licence.
