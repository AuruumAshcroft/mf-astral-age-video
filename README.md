# Astral Age — One Minute of Star Magic

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/AuruumAshcroft/mf-astral-age-video/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/AuruumAshcroft/mf-astral-age-video/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

A 60-second vertical pilot for an 80s New Age space-magic fantasy series.
A hooded traveller crosses a chrome-and-nebula world: a ringed planet, a
sigil-carved monolith, a bridge over the clouds, a pyramid city under twin
moons, and a glowing portal — and returns home to close the loop.

Everything is original and generated programmatically: the video is painted
frame by frame with PIL + numpy (nebula, chrome geometry, the traveller,
twinkling stars, pulsing glows) and the music is a synthesized synth-pad
score (slow-attack detuned chord pads + sub bass, numpy). No real people,
no borrowed clips, art, music, logos, or characters.

## Files

- `video.mp4` — the finished pilot (1080x1920, 24 fps, 60 s, H.264 + AAC)
- `keyframes.jpg` — the 8-still judging sheet (one still per shot)
- `generate_video.py` — the program that made the video (run it to regenerate)
- `main.py` — entrypoint: copies `keyframes.jpg` to `$MAKEFUN_OUTPUT_DIR/entry.png`

## Regenerate

```sh
python3 generate_video.py
```
