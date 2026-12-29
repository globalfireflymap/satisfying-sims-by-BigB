# Satisfying Sims - automated 2D physics-simulation channel

Renders a **12-15 minute** satisfying physics video (1920x1080, many rounds back to back,
with YouTube chapters per round) every day on GitHub Actions, gives it a
real generated soundtrack, uploads it to YouTube as **private with a scheduled
publish time in US prime time**, and lets you manage everything from a web
dashboard.

```
queue/queue.json  --(daily.yml, cron)-->  sims/ renders MP4  --> YouTube (private + publishAt)
      ^                                                              |
      |                                                              v
 docs/index.html  <--- state/history.json  <---- commit back <-------+
 (dashboard)
```

## What is in the box

| Path | What it does |
|---|---|
| `sims/scenes.py` | 15 of the 30 scene types: `grow_ball`, `ring_escape`, `battle_royale`, `ball_multiply`, `brick_break`, `pendulum_wave`, `plinko`, `string_art`, `polyrhythm`, `polygon_countdown`, `dot_eater`, `laser_star`, `lissajous`, `paint_fill`, `escape_split`. Pure-Python physics (deterministic, seeded). 24 palettes in `sims/theory.py`. |
| `sims/scenes_balls.py` | 9 more, built on ball collisions: `flytrap`, `magnets`, `merge_rainbow`, `glass_core`, `giant_vs_tiny`, `vortex_lights`, `three_gates`, `river_pebbles`, `shrinking_hoop`. The dense ones use `pymunk`. |
| `sims/scenes_matter.py` | 6 more, about cutting, breaking and filling: `saw_obsidian`, `unbreakable_metal`, `pearl_peel`, `squared_square`, `lava_ice`, `water_maze`. |
| `sims/nature.py` | Every collision becomes a soft wood, water, stone, glass or kalimba note in the key/scale of that video, over a quiet nature background (forest, brook, rain, ocean or fire). No samples, no licensed music. |
| `sims/audio.py` | Shared sound helpers (reverb, WAV writing) and the older bell sound. |
| `sims/render.py` | Simulates rounds of the scene (new seed each, 20-60 s per round) until the video is 12-15 min (`target_minutes`), then draws with cairo and pipes to ffmpeg (1920x1080, 30 fps, levelled to -16 LUFS). Remove `target_minutes` and set `"format": "short"` to go back to single-round Shorts. |
| `sims/schedule.py` | DST-safe slots in `America/New_York` (default 17:00). |
| `sims/planner.py` | Fills the queue with *varied* videos (no 3 same scenes in a row, rotating palettes / keys / hooks). |
| `sims/youtube.py` | Resumable upload with `status.publishAt`. |
| `.github/workflows/daily.yml` | Cron + manual run. Keeps `buffer_days` videos scheduled ahead. |
| `.github/workflows/preview.yml` | Draft render of any idea + unit tests. |
| `.github/workflows/short.yml` | One vertical Short of any animation with 1-10 reps, attached to the run (no upload). |
| `docs/index.html` | Management dashboard (queue, schedule, settings, run history, run-now). |
| `docs/lull_2d_sims.html` | Picture page for the 15 newer scenes plus `grow_ball`: make a video from only these (pick which, random or one by one), switch each on or off for automatic videos, or keep the older scenes out of them. |

## Setup (about 30 minutes, once)

1. **Create a GitHub repo** and push this folder. Public repo = free unlimited Actions minutes and 4 vCPU runners.
   Private repo = 2,000 free minutes/month on 2 vCPU runners - **not enough** for daily 12-15 min videos
   (one takes roughly 30-60 runner minutes to render), so keep the repo public or expect to pay.
2. **Google Cloud**: create a project -> enable *YouTube Data API v3* -> OAuth consent screen (External) ->
   **Publish app -> "In production"** (testing-mode refresh tokens die after 7 days) -> Credentials ->
   OAuth client ID -> *Desktop app* -> download `client_secret.json`.
3. On your own computer: `pip install google-auth-oauthlib` then
   `python tools/get_refresh_token.py client_secret.json`. Sign in with the account that owns the channel.
4. In the GitHub repo: *Settings -> Secrets and variables -> Actions* -> add `YT_CLIENT_ID`,
   `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`.
   **Or skip steps 3 and 4:** in step 2 choose *Web application* instead of *Desktop app*, add the redirect URI shown
   under *YouTube connection* on the hosted `docs/flowers.html` page, enter the client ID and secret there and press
   **Connect YouTube**. It signs you in and saves all three secrets (the GitHub token needs *Secrets: read & write*).
5. Edit `config.json` (timezone, slot time, `made_for_kids`, `channel_name`).
6. *Actions -> Preview render -> Run workflow*: download the artifact and check it looks good
   (one round by default; tick *full_length* for the whole 12-15 min video at low resolution).
7. *Actions -> Daily video -> Run workflow* with **dry run** ticked, then once without. Check YouTube Studio:
   the video should be **Private, scheduled** for the slot.
8. Done: the cron runs daily at 11:17 UTC (06:17/07:17 US Eastern) and tops up the schedule.

## The dashboard

Open `docs/index.html`:
* **Public repo:** Settings -> Pages -> Deploy from branch `main` / `/docs`, then open the Pages URL.
* **Private repo:** just open the file from your disk (double-click) or drag it to any static host.

Create a **fine-grained personal access token** limited to *this one repo* with *Contents: read & write*
and *Actions: read & write*. It is stored only in your browser. Queue edits are committed to
`queue/queue.json`, so your history is versioned in git.

## Daily routine (2 minutes)

* Look at the **Queue** tab: write a fresh *hook* line for the next 2-3 videos (this is your creative input).
* Each queued video has a **Scenes in this video** choice: *Only this scene* (default), *Random scenes*
  (a different scene every round, never the same twice in a row) or *All scenes one by one* (cycles through
  every enabled scene, starting with the one picked in *First scene*).
* **Publish time** on each queued video: leave it empty for the next automatic slot, or pick a date and time
  (in the audience timezone from Settings) to schedule that video for exactly then. The yellow line updates as you
  pick. Press **Save queue to GitHub**: that commit is all it takes, the next daily run uses the new time by itself
  (no extra button). Videos already uploaded (status *scheduled*) must be re-timed in YouTube Studio instead.
* Open YouTube Studio -> Content -> Scheduled: scan the next video, delete it if you dislike it.
* Look at **Analytics -> Audience** once a week and adjust `slots` in Settings.

## Gotchas (read these)

* **Policy:** YouTube demonetises *templated, mass-produced* channels. Variety + your own creative direction is
  not optional. See the guide for the checklist.
* **Quota:** default is 100 uploads/day per Google project - plenty for 1/day.
* **Locked uploads:** current YouTube docs say unverified API projects can upload normally. Older docs and some
  community reports describe uploads from *unaudited* projects being locked private. Test with your first upload;
  if Studio says the video is locked, submit the *YouTube API Services - Audit and Quota Extension* form
  (state honestly: "uploads my own channel's videos from my own automation").
* **Cron delay:** GitHub may start scheduled runs 5-30 min late and disables schedules after 60 days without
  repository activity in public repos. The daily job commits state each day, which counts as activity.
* **No YouTube API access?** Set `"upload_mode": "artifact"`. The workflow renders the MP4 + a JSON with
  title/description/time and attaches them to the run; you upload and schedule in YouTube Studio (7 days of
  uploads take ~5 minutes).
* **Made for kids:** satisfying sims attract children. Whether a video is "made for kids" is your legal
  declaration (COPPA); read YouTube's guidance before leaving the default `false`.

## Add a new scene (the best way to stay "original")

1. Subclass `BaseScene` in `sims/scenes.py`: implement `simulate()` (fill `self.frames`, `self.events`,
   `self.bursts`, `self.stats`; return `False` if the run is unusable), `draw_scene()`, `hud_text()`.
2. Register it in `SCENES`, add titles in `sims/metadata.py` and hooks in `sims/planner.py`.
3. `python -m sims render --scene your_scene --preview --out out/t.mp4` and iterate.

## Flower videos

`python -m flowers` makes a second kind of video: a glowing ball opens every bud, as a Short or a 12-15 minute
video. Ten flowers live in `flowers/` (one module each). `docs/flowers.html` edits `flowers/settings.json` and starts
`.github/workflows/flowers.yml`. To add a flower, copy a module, then list it in `flowers/jobs.py`, the page and the workflow.

## Eiffel Tower film

`python -m eiffel --out out/eiffel-tower.mp4` makes one 2:45 film: a saw cuts a stylised tower, a crane pulls it down in
eight pulls. `eiffel/story.py` holds the timing. `.github/workflows/eiffel.yml` renders it and attaches the MP4 to the run
(no YouTube upload).

## Commands

```bash
pip install -r requirements.txt       # also needs ffmpeg + libcairo2 + fonts-dejavu-core
python -m sims render --scene ring_escape --seed 5 --preview --out out/t.mp4
python -m sims render --scene plinko --reps 3 --out out/short.mp4   # vertical Short, 3 rounds, under 3 minutes
python -m sims plan --days 14
python -m sims schedule --n 10
python -m sims run-next --dry-run --count 1
python -m unittest discover -s tests -v
```
