# Tributary

Tributary is the plumbing between the apps that hold your personal data and
your own Grafana. It reads each source, from its API on a schedule or from the
export file you upload, normalises what it finds to
[one shared schema](docs/schema.md), and writes it into **InfluxDB 1.x**,
where writing a point again replaces it instead of duplicating it. **The
graphs live in Grafana:** Tributary draws none of its own, and its web UI is
for runs, imports, schedules and settings. Think
[garmin-grafana](https://github.com/arpanghosh8453/garmin-grafana), for many
sources.

```mermaid
flowchart LR
    api["APIs<br>Renpho, Audiobookshelf, Todoist, GitHub, Whoop"] -- on a schedule --> T
    files["Export files<br>MyTherapy, Medisafe, MyFitnessPal, Stryd, Whoop, Sleep as Android"] -- uploaded in the UI --> T
    T["<b>Tributary</b><br>fetch or import, normalise,<br>write: same key, same point"] --> DB[("InfluxDB 1.x<br>a database per domain")]
    tools["Compatible tools<br>garmin-grafana, Takeback..."] -.-> DB
    DB --> G["<b>Grafana</b><br>the dashboards"]
```

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/overview-dark.png">
  <img alt="The Tributary overview with demo data: sources by category, each with its schedule, last and next run" src="docs/screenshots/overview-light.png">
</picture>

<sub>The overview, with demo data: one row per source, in its category's colour.
Light or dark follows your system; the other pages are in [docs/ui.md](docs/ui.md).</sub>

- **Check before writing.** *Dry run* shows the exact line protocol and writes
  nothing; an export is checked first, then imported. A check says how many of
  the points are new, changed or unchanged, so a reimported backup shows what
  it actually adds or corrects.
- **A monthly import checklist.** *Imports* shows which selected exports still
  need importing this month and completes them from successful uploads or an
  explicit per-item no-data acknowledgment, never an API sync. Choose the sources
  independently in Settings.
- **Safe to repeat.** A point is keyed by measurement, tags and time, so a
  rerun rewrites the same points. An API source only adds; an export replaces
  that source's own series (or only the days it covers), never another tool's.
- **One schema, many writers.** A database per domain (`MediaStats`,
  `BodyStats`...), a `source` tag per tracker, fixed field types: other tools
  write into the same databases, so one Grafana relates them all.
- **Private by default.** Numbers and a few tags; free text only where it is
  the point (a book's title) or when you ask (task names, dose notes); secrets
  stay in the environment, and the tokens of a source you connect in the
  browser (Whoop) are stored encrypted, never in plain text.

## Supported sources

| Source | Category | Gets its data | Writes: measurements → database | Default schedule |
|---|---|---|---|---|
| [**Renpho**](docs/connectors/renpho.md) | Body & health | API (one account per person) | `body_composition`, `body_levels`, `body_thresholds` → `BodyStats` | Daily at 02:52 |
| [**MyTherapy**](docs/connectors/mytherapy.md) | Medication | Export, uploaded in the UI | `medication` → `BodyStats` | none: you import a file |
| [**Medisafe**](docs/connectors/medisafe.md) | Medication | Export, uploaded in the UI | `medication` → `BodyStats` | none: you import a file |
| [**MyFitnessPal**](docs/connectors/myfitnesspal.md) | Nutrition & fitness | Export, uploaded in the UI | `body_composition`, `nutrition`, `exercise` → `BodyStats` | none: you import a file |
| [**Stryd**](docs/connectors/stryd.md) | Nutrition & fitness | Export, uploaded in the UI | `footpath_step`, `footpath_loop`, `footpath_segment` → `BodyStats` | none: you import a file |
| [**Whoop**](docs/connectors/whoop.md), built on kryoseu's [Whoops](https://github.com/kryoseu/whoops) | Sleep | API (OAuth: connect on its page), and its exports (the app's, the privacy one) uploaded in the UI | `sleep_session`, `journal`, `sleep_stage` → `SleepStats`; `daily_activity`, `exercise`, `heart_rate`, `stress`, `vo2_max`, `healthspan`, `body_composition`, `strength_set`, `strength_estimate` → `BodyStats` | Daily at 10:35 |
| [**Sleep as Android**](docs/connectors/sleep_as_android.md) | Sleep | Export, uploaded in the UI | `sleep_session`, `sleep_stage`, `sleep_vitals` → `SleepStats` | none: you import a file |
| [**WHOOP models**](docs/connectors/whoop_model.md) | Sleep | API: none; it reads what the Whoop connector, fitbit-grafana and garmin-grafana wrote in InfluxDB (off until you enable it) | `whoop_model`, `whoop_model_tonight` → `SleepStats` | At 07:50, 11:50, 15:50, and 19:50 every day |
| [**Audiobookshelf**](docs/connectors/audiobookshelf.md) | Reading & media | API | `reading_session`, `book_finished` → `MediaStats` | Daily at 03:10 |
| [**Todoist**](docs/connectors/todoist.md) | Productivity | API | `todoist_task_completed`, `todoist_completion`, `todoist_karma`, `todoist_stats` → `TodoistStats` | Daily at 00:30 |
| [**GitHub**](docs/connectors/github.md) | Productivity | API (a token per organisation or user) | `github_commit`, `github_workflow_run`, `github_actions_usage`, `github_actions_month` → `DevStats` | Daily at 04:15 |
| [**App Usage**](docs/connectors/app_usage.md) | Productivity | Export (the app's backup), uploaded in the UI | `screen_time`, `app_usage`, `app_session`, `unlock` → `DigitalStats` | none: you import a file |

Schedules are in `TRIBUTARY_TZ` and staggered so two runs never overlap;
change one on the source's page ([scheduling](docs/scheduling.md)). Each
source's page in [docs/connectors/](docs/connectors/README.md) says which
variables it reads and what it deliberately leaves out.

The **compatible tools** are maintained projects that write into the same
databases. Tributary does not run them: a connector is written only for a
source no maintained tool covers ([compatible tools](docs/compatible-tools.md)).
It only shows, read-only, when garmin-grafana's and fitbit-grafana's data last arrived.

| Compatible tool | Category | Writes |
|---|---|---|
| [**garmin-grafana**](https://github.com/arpanghosh8453/garmin-grafana) | Body & health, Sleep | InfluxDB `GarminStats` (activity, sleep, heart rate, body battery...), with its own dashboards |
| [**fitbit-grafana**](https://github.com/arpanghosh8453/fitbit-grafana) | Body & health, Sleep | InfluxDB `FitbitHealthStats` (heart rate, steps, sleep...), with its own dashboards |
| [**Takeback**](https://github.com/vchatela-org/takeback) | Reading & media, Productivity | InfluxDB `MediaStats`, `ShoppingStats`, `DigitalStats`, from GDPR archives (Kindle sessions, Audible, purchases...) |

## Graphs: in Grafana

Tributary only writes; dashboards read InfluxDB. [grafana/](grafana/) ships:

| Dashboard | Reads | Panels |
|---|---|---|
| [Healthspan](grafana/dashboards/healthspan.json) | `GarminStats` (garmin-grafana), `SleepStats`: `sleep_session`, `BodyStats`: `body_composition`, `exercise`, `daily_activity`, `medication`, `FitbitHealthStats` (fitbit-fetch): `Sleep Summary`, `Total Steps`, `RestingHR`, `HRV` | WHOOP's nine healthspan indicators on its scales and colours, their age impacts and an estimated WHOOP Age, from the source you pick; HRV, weight, body fat, doses taken and every source's trends below |
| [Sleep](grafana/dashboards/sleep.json) | `GarminStats`: `SleepSummary`, `SleepStats`: `sleep_session`, `FitbitHealthStats`: `Sleep Summary`, `Sleep Levels`, `RestingHR`, `HRV`, `SPO2`, `BreathingRate` | time asleep, stages, score, resting heart rate, HRV, SpO₂, breathing, recovery, skin temperature, bedtime regularity, one colour per device |
| [Activity & fitness](grafana/dashboards/activity.json) | `GarminStats`: `DailyStats`, `ActivitySummary`, `VO2_Max`, `BodyStats`: `daily_activity`, `exercise`, `FitbitHealthStats`: `Total Steps`, `calories`, `Activity Records` | steps, strain and calories burned per day, intensity minutes, VO₂ max, workouts per week by source, heart-rate zones |
| [Correlations](grafana/dashboards/correlations.json) | `SleepStats`, `GarminStats`, `BodyStats`, `TodoistStats`, `MediaStats` | a night (time asleep, HRV, sleep score) against the next day's tasks, evening reading against the night, training against HRV, per day and per week |
| [Reading & listening](grafana/dashboards/reading-listening.json) | `MediaStats`: `reading_session`, `book_finished` | time per day and per week by kind and source, sessions, active days, time by device, evening reading (by local hour), books finished |
| [Body composition](grafana/dashboards/body-composition.json) | `BodyStats`: `body_composition`, `body_levels`, `body_thresholds` | every metric's latest reading coloured by its level, a detail row per metric, the history by source |
| [Medication](grafana/dashboards/medication.json) | `BodyStats`: `medication` | doses taken, missed or skipped, the share taken per medication over time, a table per medication and per dose |
| [Nutrition & exercise](grafana/dashboards/nutrition-exercise.json) | `BodyStats`: `nutrition`, `exercise`, `body_composition` | calories per meal and macro split per logged day, workouts per day and week by activity, weight next to them |
| [Todoist](grafana/dashboards/todoist.json) | `TodoistStats`: `todoist_completion`, `todoist_task_completed`, `todoist_stats` | completions per day and project, due dates kept or missed, priority, streak and karma, the tasks above the night's sleep score and HRV |
| [GitHub](grafana/dashboards/github.json) | `DevStats`: `github_commit`, `github_workflow_run`, `github_actions_month`, `github_actions_usage` | commits by author (you, you with an agent, a bot, someone else), per week and per repository; the latest and longest workflow runs; hosted runner minutes against the included ones |
| [Habits & recovery](grafana/dashboards/habits-recovery.json) | `SleepStats`: `journal`, `sleep_session`, `GarminStats`: `SleepSummary` | a daily journal's answers from any source, and the night after a yes against the night after a no: recovery, HRV, time asleep, each from its picker |
| [Sleep planner & WHOOP models](grafana/dashboards/sleep-planner.json) | `SleepStats`: `whoop_model`, `whoop_model_tonight`, `sleep_session`, `BodyStats`: `daily_activity` | when to go to bed for the goal and wake-up you pick, how much of the need a bedtime gives, how fresh the night under it is, per device, and WHOOP's recovery, strain, sleep need and debt, sleep performance and consistency rebuilt from a WHOOP strap, a Fitbit or a Garmin, next to the app's own values |
| [Strength training](grafana/dashboards/strength-training.json) | `GarminStats`: `StrengthExerciseSet`, `StrengthHRZones` | volume, sets and reps, estimated one-rep max and records per exercise, time under tension, heart-rate zones |
| [Running](grafana/dashboards/running.json) | `GarminStats`: `ActivitySummary`, `ActivityLap`, `ActivityGPS`, `VO2_Max`, `SleepSummary`, `SleepStats`: `sleep_session`, `FitbitHealthStats`: `RestingHR`, `HRV` | distance and regularity, easy against hard running, every 10 km compared on its best 10 km with the running dynamics, pace, heart rate and heartbeats per km run by run, VO₂ max, running form, the resting heart rate and HRV of the same weeks |
| [Running footpath](grafana/dashboards/running-footpath.json) | `BodyStats`: `footpath_loop`, `footpath_segment`, `footpath_step` | a Stryd Duo's Footpath: a run's typical stride seen from the side, from behind and from above against another run; any stretch of the run (km 5 to 8...) in 2D and in 3D (Business Charts plugin), and each figure km by km; and foot lift, back swing, forward reach, touchdown and sideways travel over time, at the paces you pick |
| [Phone](grafana/dashboards/phone.json) | `DigitalStats`: `screen_time`, `app_usage`, `app_session` | screen time per day, hands-on against watching, music, maps and the home screen, unlocks, when in the day and at night, time per category and per app |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/grafana-reading-dark.png">
  <img alt="The Reading and listening dashboard in Grafana, with demo data: time per day by kind, per week by source, and by device" src="docs/screenshots/grafana-reading-light.png">
</picture>

<sub>The Reading & listening dashboard in Grafana, with demo data (Audiobookshelf
plus Kindle sessions from Takeback). The others are in
[docs/dashboards.md](docs/dashboards.md).</sub>

- The quick start below provisions them: [grafana/provisioning/](grafana/provisioning/)
  declares an `InfluxDB <database>` datasource for `MediaStats`, `BodyStats`,
  `TodoistStats`, `SleepStats`, `DevStats`, `DigitalStats` and garmin-grafana's `GarminStats`, and loads
  `grafana/dashboards/` into a *Tributary* folder.
- In a Grafana you already run, import the JSON: each dashboard uses any
  InfluxDB datasource whose name contains its database ([deployment](docs/deployment.md#docker-compose)).
- They read the schema, not a connector: points another tool writes the same
  way (Kindle sessions from Takeback, another scale) show up in the same
  panels.
- A value several devices measure (weight, heart rate, sleep, steps) is one
  series per source, each source in the same colour on every dashboard; a tile
  or a correlation reads the one source you pick, with one picker per value
  (*Sleep from*, *Sleep score from*, *HRV from*...): never two devices
  stitched into one series ([design](docs/dashboards-design.md)).
- They ship with nothing saved in them: no user, source or medication is
  selected until your data fills the lists. To open the pickers on your own
  sources, save them as defaults in your copy: a provisioned dashboard is
  overwritten by its file at the next provisioning.

## Quick start

With Docker and Docker Compose:

```sh
git clone https://github.com/vchatela-org/tributary.git
cd tributary
cp .env.example .env    # then set the sources you use, e.g. TRIBUTARY_ABS_URL and TRIBUTARY_ABS_TOKEN
docker compose up -d
```

This builds Tributary and starts it with InfluxDB 1.x and Grafana:

- Tributary: <http://127.0.0.1:8000>. Each configured source runs on its
  schedule; *Run now* and *Dry run* show what it does before that. An export
  source is imported from its page or the monthly *Imports* checklist: the file
  is checked first, then imported. Choose which sources that checklist tracks in
  Settings. Its sidebar's *Dashboards* opens Grafana's, filtered to the ones below
  (`TRIBUTARY_GRAFANA_URL`; the compose file sets it).
- Grafana: <http://127.0.0.1:3000> (first login `admin` / `admin`), with the
  datasource and the dashboards of [grafana/](grafana/) in a *Tributary*
  folder.

Every setting is an environment variable: [.env.example](.env.example), and
the full list in [docs/deployment.md](docs/deployment.md#configuration), which
also covers an existing InfluxDB or Grafana, and Kubernetes.

**No login.** Tributary has no accounts: anyone who reaches its port can start
runs. Keep it local (the compose file binds `127.0.0.1`) or put an
authenticating reverse proxy in front (Authentik, Authelia, oauth2-proxy...):
[docs/deployment.md](docs/deployment.md#no-login-keep-it-private).

## Documentation

- [The web UI](docs/ui.md): the overview, monthly imports, a source's page,
  importing an export, the run history, settings, and the HTTP API.
- [Scheduling](docs/scheduling.md): cron per source, where a value comes from,
  what a missed run does.
- [Deployment](docs/deployment.md): every setting, Docker Compose, Kubernetes,
  upgrades.
- [Connectors](docs/connectors/README.md): one page per source, and how to
  write one.
- [The shared schema](docs/schema.md): every measurement, tag and field type,
  for Tributary and the tools writing next to it.
- [Compatible tools](docs/compatible-tools.md) and
  [porting a job that already feeds InfluxDB](docs/porting.md).

## Contributing

A new source is welcome when no maintained tool covers it yet
([before writing one](docs/connectors/README.md#before-writing-one)). Run the
tests and the privacy scan before pushing, and title the PR as a conventional
commit, since it decides the release: [development and releases](docs/development.md).

## Acknowledgements

The Whoop connector is built on [Whoops](https://github.com/kryoseu/whoops), by
**kryoseu**: its WHOOP client, its field mapping and `score_state` handling,
and its export import were adapted rather than rewritten. Thank you, kryoseu:
Whoops showed how to get one's own WHOOP data out, and made this connector
mostly a port.

## License

[MIT](LICENSE). The files adapted from Whoops keep its licence, the
[Apache License 2.0](LICENSES/Apache-2.0.txt): see [NOTICE](NOTICE).
