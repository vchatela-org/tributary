# The Grafana dashboards

Tributary draws no graphs: [grafana/dashboards/](../grafana/dashboards/) ships
dashboards that read InfluxDB, for the series Tributary writes and the ones
other tools write the same way ([the schema](schema.md)). The quick start
provisions them, with a datasource per database
([grafana/provisioning/](../grafana/provisioning/)). In a Grafana you already
run, import the JSON: each one finds its datasource by name (any InfluxDB
datasource whose name contains its database, `BodyStats` for example).

They ship with nothing saved in them. No user, source, project or medication
is preselected, and no panel is about one person's data: the lists fill from
your own series. The time zone the days are cut in is a variable (`tz`), set
to the same default as `TRIBUTARY_TZ`. The screenshots below show demo data.

A value that several sources measure (weight, heart rate, sleep, steps,
workouts) is drawn as one series per source, each source in the same colour on
every dashboard. A single number, such as a tile or a correlation, reads the
one source you pick in a variable, because two devices that disagree are never
averaged. There is one such picker per value (*Sleep from*, *Sleep score
from*, *HRV from*, *Resting HR from*, *Activity from*, *Workouts from*,
*Weight from*), with the same name on every dashboard. To open them on your
own source, save that source as the variable's default in your copy of the
dashboard. The rules, the series other tools write and the dashboards proposed
next are in [dashboards-design.md](dashboards-design.md).

## Healthspan

WHOOP's Healthspan screen, for any source: nine indicators of sleep, strain
and fitness, each on WHOOP's scale and in its colours, with the years it adds
to or takes off an estimated WHOOP Age.

- **WHOOP Age, estimated:** the chronological age plus the nine age impacts
  of the last 6 months; the years younger, the same sum on the 30-day
  averages, and the years younger day by day over the time range.
- **WHOOP Age, as WHOOP gives it:** WHOOP's own WHOOP Age and pace of aging,
  the last ones in the time range and week by week, from the source picked in
  *WHOOP Age from* (`BodyStats..healthspan`, in WHOOP's privacy export only:
  nothing after the day it was asked for); and the estimate less WHOOP's, to
  see how far the model is from the app.
- **Sleep:** sleep consistency, hours of sleep.
- **Strain:** time in heart-rate zones 1-3 and 4-5 per week, strength
  activity time per week, steps per day.
- **Fitness:** VO₂ max, resting heart rate, lean body mass (100 % less body
  fat).

Each indicator has two bars, the averages of the 6 months and of the 30 days
that end with the time range (WHOOP's ▼ and ▲ markers), its age impact for
each, and its trend over the same colour bands. Orange adds years, grey is
about 0, green takes them off. Under the bars, as in the app, the two ends
of the scale (5 h and 8 h for hours of sleep), and an arrow at the
guideline, the value worth 0 years. Step the time range back to see an
earlier week, as with the app's arrows. On a phone, Grafana stacks the
panels in grid order: the scale's line comes after the indicator's trend.

**The model.** WHOOP gives each indicator a guideline worth 0 years. Here each
age impact is a straight line through it, `years = k × (value − guideline)`,
with `k` fitted on screenshots of the app. WHOOP's own slopes depend on age
and sex: read the years as an estimate, the bars and the bands as WHOOP's. The
constants, scales and bands are in
[`scripts/build-healthspan-dashboard.py`](../scripts/build-healthspan-dashboard.py),
which writes the JSON. VO₂ max is a watch's (garmin-grafana) or WHOOP's own
weekly estimate (`BodyStats..vo2_max`): WHOOP's API has none, only its
privacy export, so a strap without one leaves VO₂ max out of the sum. An
indicator with no data counts as 0 years.

WHOOP Age and the chronological age need the *Birth date* variable
(YYYY-MM-DD), empty as shipped: those two tiles show an error until it is
set, and nothing else uses it. Save it in your copy of the dashboard, like a
source.

Below, collapsed, **Other markers, every source**: HRV, the spread of time
asleep, intensity minutes per week (the WHO guideline is 150), workout hours
per week, weight, its change and body fat, the share of medication doses
taken; then each marker's trend from every source in its own colour, each
night or day as a point and its 7-day average as a line, the guidelines as
dashed lines.

Each value reads the source picked for it: *Sleep from* (consistency, hours
of sleep), *Workouts from* (zones, strength), *Activity from* (steps),
*Resting HR from*, *Weight from* (lean body mass), *VO₂ max from*, and
*HRV from* for the markers below; WHOOP's own WHOOP Age, *WHOOP Age from*. Strength is the `strength` category (WHOOP's weightlifting,
powerlifting, functional fitness; MyFitnessPal's), or Garmin's
`strength_training`. Reads:
- `GarminStats` (garmin-grafana): `SleepSummary`, `DailyStats`, `VO2_Max`,
  `ActivitySummary`, `BodyComposition`;
- `SleepStats`: `sleep_session`;
- `BodyStats`: `body_composition`, `exercise`, `daily_activity`,
  `medication`, `vo2_max`, `healthspan`;
- `FitbitHealthStats` (fitbit-fetch): `Sleep Summary`, `Total Steps`,
  `RestingHR`, and below `HRV`.

![The Healthspan dashboard with demo data: WHOOP Age and the years younger, then each indicator's bars on WHOOP's scale, its age impact and its trend](screenshots/grafana-healthspan-light.png)

## Sleep

Every night from every sleep tracker: `GarminStats..SleepSummary`,
`SleepStats..sleep_session` and `FitbitHealthStats..Sleep Summary`, naps left
out. Nights are cut noon to noon, so a source that stamps a night at its
start (Fitbit) and one that stamps it at its end (Garmin, WHOOP) land on the
same point.
- **Tiles**, from the source picked in *Sleep from*: time asleep, nights
  tracked, deep and REM share, time awake; the sleep score from *Sleep score
  from* (Fitbit has no score: it records an efficiency, not drawn as one).
- **Every night:** time asleep per night, one colour per source, against a
  7-hour line; the picked source's stages per night (deep, light, REM,
  awake); sleep score; deep and REM averages; time awake per source; the
  share of deep, light and REM per source; the time to fall asleep, from the
  sources that record it (WHOOP's privacy export: Garmin has none, and
  Fitbit's is always 0 in Google Health mode).
- **Overnight:** resting heart rate (Sleep as Android's lowest heart rate of
  the night, as the app records no resting value), HRV, blood oxygen,
  breathing rate, recovery score and skin temperature.
- **Regularity:** usual bedtime and wake-up and their spread, from the
  sources that record a bedtime; the weekly spread of time asleep, and its
  nights, mean, p10 and p90 per source.
- **Coverage and naps:** the share of the last 30 days with a tracked night,
  per source (which device covers which years), and naps per week.
- **One night in detail** (folded): the hypnogram and the heart rate through
  the night, from the sources that store them (`SleepStats`: `sleep_stage`,
  `sleep_vitals`; `BodyStats..heart_rate`; `GarminStats..SleepIntraday`;
  `FitbitHealthStats..Sleep Levels`). WHOOP's stages and minute heart rate
  come from its privacy export, up to the day it was asked for. Zoom the
  range to a night.

Fitbit has no clock times: its bedtime and wake-up tiles stay empty when it is
picked.

Variables: user, sources, *Sleep from*, *Sleep score from*.

![The Sleep dashboard with demo data: tiles from one source, time asleep per night from a watch and a strap, and the stages of each night](screenshots/grafana-sleep-light.png)

## Activity & fitness

How much you move and train, every source side by side. Reads `GarminStats`
(`DailyStats`, `ActivitySummary`, `VO2_Max`), `BodyStats` (`daily_activity`,
`exercise`, `vo2_max`, `heart_rate`, `stress`) and `FitbitHealthStats`
(`Total Steps`, `calories`, `Activity Records`).
- **Tiles**, devices listed first: steps per day from *Activity from*;
  intensity minutes per week (`garmin`); VO₂ max from *VO₂ max from*;
  workouts, training hours per week and days with a workout from *Workouts
  from*.
- **Per day:** steps, strain, calories burned, each source as points and a
  7-day average.
- **Per week:** intensity minutes against the 150-minute guideline; VO₂ max:
  a watch's running and cycling, WHOOP's weekly one.
- **Workouts per week, one line per source:** time, count and calories; a
  workout that two apps received is in both lines.
- **Heart-rate zones:** time per zone, from the source picked in *Workouts
  from*.
- **Workouts by sport,** from the source picked in *Workouts from*, by the
  sport it names: workouts per week, a table per sport (duration, strain,
  calories, heart rate), the share of time in each heart-rate zone, the
  strain of each workout.
- **Heart rate and stress:** the heart rate through the day, per source
  (WHOOP's minute heart rate); the hours of each day (WHOOP's cycle) in its
  high, medium and low stress zones, from the source picked in *Stress
  from*. Both from WHOOP's privacy export, up to the day it was asked for.

Fitbit feeds steps, calories and workouts (time, calories, average heart
rate, sport names). Its heart-rate zones are daily totals rather than per
workout and it has no strain, so the workout-zone and strain panels leave it
out.

Variables: user, sources, *Activity from*, *Workouts from*, *VO₂ max from*,
*Stress from*.

![The Activity and fitness dashboard with demo data: tiles, steps per day from a watch and a strap, strain and calories burned per day](screenshots/grafana-activity-light.png)

## Correlations

One domain against another. Each point is one pairing window, and each panel
reads the sources picked in *Sleep from*, *Sleep score from*, *HRV from* and
*Workouts from*.
- **A night and the day it ends:** time asleep, the morning's HRV, or the
  sleep score, against the Todoist tasks completed that day. Tiles give the
  average tasks after a night under 7 hours and after one of 7 hours or more,
  and after a score under 70 and of 70 or more (each device scores on its own
  scale).
- **An evening and the night after (noon to noon):** evening reading (18:00
  to 03:00, every reading source) against the time asleep, with the same
  split; workout minutes against the next night's HRV.
- **Weeks:** training hours against the week's HRV; sleep against tasks.

Reads `SleepStats`, `GarminStats`, `BodyStats`, `TodoistStats` and
`MediaStats`. Its range defaults to a year, so the clouds have enough points.

![The Correlations dashboard with demo data: time asleep and HRV against the tasks done that day, evening reading against the night after](screenshots/grafana-correlations-light.png)

## Reading & listening

`MediaStats`: `reading_session`, `book_finished`. Time per day and per week by
kind and source, sessions, active days, time by device, evening reading by
local hour with the sleep score of the night after (from *Sleep score from*,
on the same noon-to-noon windows), books finished. Its screenshot is in the
[README](../README.md#graphs-in-grafana).

## Body composition

`BodyStats`: `body_composition`, `body_levels`, `body_thresholds`, and
garmin-grafana's `GarminStats..BodyComposition`. Per user:
- the latest reading of every metric, coloured by its level (the scale
  app's own boundaries, from `body_thresholds`);
- a folded detail row per metric: gauge, level, change over the range,
  history.

The tiles and detail rows read one source, the one picked in *Readings from*
(a scale that rates its readings is listed first). The history of every
metric draws each source in its own colour, with a trend per source.
Variables: user, sources, *Readings from*.

![The Body composition dashboard with demo data: the latest reading of each metric, then the weight history and its trend](screenshots/grafana-body-composition-light.png)

## Medication

`BodyStats`: `medication`, from every source that writes it (MyTherapy,
Medisafe). Doses taken, the share logged as taken, missed or skipped, days
with a dose taken; a strip per medication of the share taken in each bucket;
a table per medication (first and last dose, scheduled, taken) and every dose
with its status, delay and note.

**A medication and the nights:** set the time range to start on the day a
medication began, stopped or changed. Tiles compare the nights in the range
with the same length of time just before it: nights, time asleep, time
awake, awakenings, deep and REM sleep, sleep score and resting heart rate,
each from its picker. 30-night averages below draw every source. No date is
saved in the dashboard: the range is the date.

Variables: time zone, user, source, medication, *Sleep from*, *Sleep score
from*, *Resting HR from*.

![The Medication dashboard with demo data: doses taken, the share logged as taken, and a strip per medication](screenshots/grafana-medication-light.png)

## Nutrition & exercise

`BodyStats`: `nutrition`, `exercise`, and `body_composition` for the weight.
Food days logged, median intake and protein (on days with at least 3 meals
logged), calories per meal for each logged day, the macro split, a table per
day; workouts per day and per week by activity, workout time, the device
calorie adjustment, every workout; every scale's weigh-ins on the same time
axis, garmin-grafana's included.

**Eaten and burned:** on fully logged food days (lunch and dinner, or at least
3 meals), the calories eaten against every tracker's burn (a watch's resting
and active calories, on days it was worn; a strap's day). Days are cut at 18:00,
so that a strap's day, which starts when you fall asleep, meets the food of the
same day. The daily balance
subtracts the burn of the tracker picked in *Activity from*; a day either side
lacks stays empty.

Variables: user, source (one at a time: the panels sum per day), *Activity
from*.

![The Nutrition and exercise dashboard with demo data: calories per meal per logged day and workout calories by activity](screenshots/grafana-nutrition-exercise-light.png)

## Todoist

`TodoistStats`: `todoist_completion`, `todoist_task_completed`,
`todoist_stats`. Completions, tasks per day, active days, the app's streak
and karma; completions per day with a 30-day average, per project, and by
priority; for one-off tasks, done by the due date or late, lead time and
postponements; every completion (task names only when
`TRIBUTARY_TODOIST_TASK_TEXT` is on). **Productivity and recovery:** the
tasks per day above the sleep score and the overnight HRV of every source,
on one time axis. Variables: time zone, project, user (whose nights).

![The Todoist dashboard with demo data: completions, streak and karma, completions per day and per project](screenshots/grafana-todoist-light.png)

## Habits & recovery

`SleepStats..journal`: a daily journal of yes or no questions, from any
source that writes one (the Whoop journal, from the Whoop connector's export
import, or another tool's), against the night that follows each day, read
from the sources picked in *Recovery from*, *HRV from* and *Sleep from*. A day
runs noon to noon, so an answer, stamped at noon on its day, meets the night
that ends the next morning, whichever journal it comes from.
- **Every question:** a calendar of the answers, the yes rate per question,
  and, per question, the next morning's recovery and the night's HRV after
  the days answered yes against the days answered no.
- **One question** (picked in *Question*): the same for that question, with
  the time asleep; the share of yes days over the last 30.

A day with no answer is a day the question was not tracked or not logged,
never a no. It is correlation, not cause: a factor and an answer can share a
third reason, and few days make the difference noise. Variables: time zone,
user, source, question, recovery from, HRV from, sleep from.

## Sleep planner & WHOOP models

`SleepStats..whoop_model` and `..whoop_model_tonight`, written by the
[WHOOP models](connectors/whoop_model.md) connector: WHOOP's own models,
recomputed from each device you wear (a WHOOP strap, a Fitbit, a Garmin), next
to the WHOOP app's values (`sleep_session`, `daily_activity`) when a strap
writes them.
- **Tonight:** for the goal picked in *Goal* (*Peak*, 100 % of the need;
  *Perform*, 85 %; *Get by*, 70 %) and the wake-up in *Wake-up at*, the clock
  time to be in bed by, per device, at the strain so far, and below it at
  strain 8, 12 and 16 (today's strain is not known before the day ends).
  Bedtime = wake-up − goal × need ÷ the 14-night median efficiency − time to
  fall asleep.
- **If I go to bed at:** the other way round, for the bedtime in *In bed at*:
  the share of tonight's need you would sleep, per device and strain, in
  orange below 70 % and 85 % and in green from 85 % and 100 %, and the hours
  asleep against the need.
- **Is the data fresh?** Per device, the night the bedtimes stand on (from,
  to, its sleep against the usual), whether it is complete, still syncing or
  looks cut short (its source had not finished it: the debt is then too high),
  when the connector last ran and when the device last synced. Above it,
  **Refresh now** (also in the dashboard's links) opens Tributary's refresh
  page: it fetches the latest data, then reruns the WHOOP models. The link
  needs the hidden `tributary` variable, set to the address of your Tributary
  (`https://tributary.example.com`): in your copy's *Settings → Variables*, or
  pinned when you provision the dashboard. Empty, as shipped, the link points
  at Grafana itself and finds nothing.
- **Tonight's numbers:** the need, the debt carried from last night, the
  strain so far, the need at strain 12, the efficiency and the time to fall
  asleep.
- **The scores:** recovery, day strain, sleep need, the debt carried, sleep
  performance and consistency, the time to fall asleep, one line per device
  in its source's colour, and the app's own value dashed in grey; and, for
  the nights WHOOP gave optimal sleep times (its privacy export), the
  model's bedtime for the same wake-up less WHOOP's.

The models are reverse-engineered: close to the app, not the app (how close:
the connector's page). Variables: goal, wake-up at, in bed at, time zone, user, devices, and the
hidden `tributary` (the address of Tributary, for *Refresh now*).

## Strength training

garmin-grafana's `GarminStats`: `StrengthExerciseSet`, `StrengthHRZones` (a
Garmin watch's weight training, one point per set). Total volume, sets, reps
and workouts; the estimated one-rep max per exercise (Epley) and personal
records; volume per workout; volume and sets by category; the latest sets and
a summary per session; time per heart-rate zone and time under tension per
exercise; workouts per week, a calendar, and the sets Garmin could not
classify. Variables: time zone, exercise category, exercise.

## Running

garmin-grafana's `GarminStats`: `ActivitySummary`, `ActivityLap`,
`ActivityGPS`, `VO2_Max` (a Garmin watch's runs: one summary per run, its laps
and its seconds), and `StrydMetrics` for a Stryd footpod's figures. A run is an activity whose type contains `run` (running,
trail, treadmill...) and that covers at least 1 km. The queries are written by
[`scripts/build-running-dashboard.py`](../scripts/build-running-dashboard.py).

- **Overview:** runs, distance, time, average run and pace, runs of 10 km or
  more, the best 10 km, VO₂ max; the longest and shortest run, by distance and
  by time; runs per week, the last run, climbing, average heart rate.
- **Volume and regularity:** distance per week against the last 4 weeks'
  average, runs per week, the days since the previous run, each run's
  distance and how long the runs are.
- **Intensity and training effect:** each second of running with a heart rate
  is easy (below zone 3), moderate (zone 3) or hard (zones 4 and 5), from the
  watch's own zones, the latest it reported, so every year is cut the same
  way: the shares over the range and per week. Garmin's aerobic and anaerobic
  training effect and its training load, run by run.
- **10 km:** every run of 10 km or more, compared on its best 10 km, its
  fastest 10 consecutive 1 km laps: time, pace, heart rate, heartbeats per km,
  step length, cadence, ground contact, vertical oscillation and ratio, ascent
  and temperature over those 10 km, in a table and as trends. It needs the
  watch's 1 km auto-lap: a run with manual laps, or imported without its laps,
  shows its totals only.
- **Every run:** moving pace, heart rate, heartbeats per km (heart rate times
  pace: the beats a kilometre costs, which falls as aerobic fitness improves),
  VO₂ max.
- **Running form:** cadence and step length (speed over cadence) for every run
  with its seconds; ground contact time, vertical oscillation and ratio where
  a running dynamics sensor measured them.
- **Running power and form (Stryd):** each run's average power with the
  Critical Power of the day, power per kilo, form power ratio, leg spring
  stiffness, impact loading rate, and the left/right balance of the last three
  against 50%. They need a Stryd footpod recorded by its Connect IQ data field
  and garmin-grafana's `stryd` option (`FETCH_SELECTION`); its power is also a
  column of the 10 km and run tables.
- **Recovery around the running:** distance per week above the resting heart
  rate and the HRV of the same weeks, each from its picker.
- **Every run, as a table**, latest first.

Variables: time zone, user, Resting HR from, HRV from.

## Running footpath

The Stryd connector's `BodyStats`: `footpath_loop`, `footpath_segment`,
`footpath_step` (a Stryd Duo's Footpath, from the export Stryd sends on
request). The queries are
written by
[`scripts/build-running-footpath-dashboard.py`](../scripts/build-running-footpath-dashboard.py).

- **Footpath of a run:** the run's typical stride per foot, the median of its
  steps at its usual pace, seen from the side (forward and up), from behind
  (sideways and up) and from above (forward and sideways), with a second run
  drawn dashed to compare with; below, each loop's lift, back swing, forward
  reach, sideways range, pace and the steps it is drawn from. Grafana has no
  3D panel of its own: the three views are its XY chart.
- **The run km by km:** any stretch of the run, picked in *From km* and *To
  km* (km 3 is From 2 To 3; by default the whole run): its loop per foot (the
  median of its 500 m segments' loops) from the side, from behind and from
  above, against the whole run's typical loop (dashed); its lift, back swing,
  reach, touchdown, sideways travel, pace and time from the start; the same
  loops in **3D**, at one scale on the three axes, turned with the mouse; each
  segment's side profile set along the km in 3D, for the foot picked, light to
  dark as the run goes on; and, for the whole run, each figure per 500 m along
  the km. The two 3D panels need the [Business
  Charts](https://grafana.com/grafana/plugins/volkovlabs-echarts-panel/) panel
  plugin (`volkovlabs-echarts-panel`, which bundles ECharts GL); without it they
  say the plugin is missing and the rest of the dashboard works.
- **Form over time, at the same pace:** per run and foot, the median foot
  lift, back swing, forward reach, touchdown (how far ahead of mid-stance the
  foot lands: the overstride) and sideways travel of the steps at the paces
  picked, and their pace. The loop grows with speed, so runs are compared at
  the same pace.

Variables: time zone, user, run, run to compare with, from km, to km, foot
(the 3D panel along the run), pace.

## GitHub: commits and hosted minutes

`DevStats`, from the [GitHub connector](connectors/github.md): `github_commit`,
`github_actions_month`, `github_actions_usage`.
- **Hosted minutes** (GitHub's billing report): this month's minutes counted
  against the 2,000 a free plan includes, per account (yellow from 80%, red at
  2,000); each account's months against the same line; the minutes per
  repository over the range (public repositories' are free). Counted minutes
  keep only the private repositories' standard runners, with GitHub's
  multipliers (Windows ×2, macOS ×10).
- **Commits** on the default branches, merges and forks left out: totals by
  author (you alone, you with an agent, a bot, someone else), the share of your
  commits made with an agent, commits per week by author, and per repository
  for each account.

The connector writes one point per account and month, on its first day: the
monthly panels draw those, as InfluxQL has no calendar month. Variables:
time zone, account.

## Phone

`DigitalStats`, from the [App Usage connector](connectors/app_usage.md):
`screen_time`, `app_usage`, `app_session`. Built by
[`scripts/build-phone-dashboard.py`](../scripts/build-phone-dashboard.py).

Not every minute of screen is the same use. Each app has a category (the
connector's: `watching`, `social`, `communication`, `launcher`...), and the
dashboard draws them in seven groups, four **hands-on** (*Social, news & web*,
*Messages & calls*, *Work & tools*, *Home, health & other*) and three
**lean-back** (*Watching & listening*, *Maps*, *Home screen*): a video or music
playing, a map while driving, the home screen between two apps. Seven, because
seventeen colours in one stack can't be told apart; the bars and the table at
the bottom keep every category and every app.

- **Per day, over the time range:** screen on, hands-on time, watching and
  listening, unlocks, hands-on time per unlock, time in apps at night (22:00 to
  06:00). A total is divided by the days that hold data, so a range starting
  before the first backup does not dilute it.
- **Day by day:** time in apps per day, stacked by group; screen on and
  unlocks per day, each with its 7-day moving average.
- **When in the day:** two heatmaps of the week, a row per weekday and a cell
  per hour (local time): hands-on minutes and unlocks, per day of that
  weekday, the day's total on the right. A cell is the hour's total divided by
  the number of such weekdays with data; the darker, the more, on fixed steps
  so a colour means the same from one range to the next. Then minutes per day
  in each hour, hands-on and watching and listening apart; time in apps each
  night from 22:00 to 06:00, stacked by group, next to the [Sleep](#sleep)
  dashboard.
- **How long each time:** hands-on sessions per day by length (under 10 s,
  10 s to 1 min, 1 to 5 min, 5 to 15 min, 15 min and more), and the minutes
  they add up to: many quick checks, or a few long stretches. A session is an
  app in the foreground, from opening it to leaving it.
- **Apps and categories:** hours per category, ranked; every app with its
  category, hours, launches and minutes per launch.

The *Categories* variable filters every panel that reads apps (screen on and
unlocks are the phone's own figures and ignore it). An app in the wrong
category is moved with `TRIBUTARY_APP_USAGE_CATEGORIES` and an import of the
next backup.

*Filters* (Grafana's ad hoc filters) cleans the dashboard up: `app != <an
app>` leaves an app out of every panel, `category != launcher` the home
screen; `app = <an app>` looks at one alone. A medication reminder whose
screen stays on until the dose is confirmed, for instance, counts as minutes
in the app that nobody spent in it. The dashboard ships with none: add yours
and save them as the dashboard's default (*Save dashboard*, *Update default
variable values*), or in the copy your Grafana provisions. Screen on and
unlocks are the phone's own figures: an app filter leaves them as they are,
and `app = ...` empties them. Variables: time zone, user, categories,
filters.
