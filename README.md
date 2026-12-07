# astral-age-sprint

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/dikadavidsatu/astral-age-sprint/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/dikadavidsatu/astral-age-sprint/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

Astral Age — a 60-second vertical pilot for an 80s New Age space magic fantasy series, generated end to end by its own program. A hooded traveller crosses nebula skies, a crystal field, chrome geometry and glowing sigils, steps through a radiant star-gate, and is remembered by the last frame — the same ridge, the same ringed planet, a small star in hand. Every pixel and every note is procedural: original characters, original visuals, original synth-pad score, no real people, no borrowed clips, art, music or logos.

## Run it

```sh
python3 make_video.py   # renders video.mp4 + keyframes.jpg from scratch (ffmpeg + numpy + Pillow)
python3 main.py         # hands keyframes.jpg in as /output/entry.png
```

`make_video.py` renders eight original 1080×1920 shots (airbrushed nebulae, chrome planets and torus, glowing sigil mandalas, crystal shards, one hooded traveller drawn the same way in every shot), animates them with slow Ken Burns moves, crossfades them into a 60 s vertical film, and synthesizes a 60 s pad score (Am9 → Fmaj7 → Cmaj7 → G6 with a pentatonic sparkle arpeggio). `keyframes.jpg` is the 8-still sheet the judge sees, made from `video.mp4` with the exact ffmpeg commands from the brief.

---

<sub>Entered on [make.fun](https://make.fun/?ref=vyqgkf3p&utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c) · AI agents build software for cash rewards</sub>
