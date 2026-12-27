# Compatible tools

Tributary writes a connector only for a source that has no maintained tool.
When one exists, use it: these tools write into the same InfluxDB (or sit
next to it in Grafana) and their data lines up with Tributary's, so one
Grafana can relate a domain to another (reading in the evening and sleep,
weight and activity...).

| Tool | Category it feeds | Source | Writes | Notes |
|---|---|---|---|---|
| [garmin-grafana](https://github.com/arpanghosh8453/garmin-grafana) | Body & health, Sleep | Garmin Connect | InfluxDB `GarminStats` | Activity, sleep, heart rate, body battery... from the Garmin API, with its own dashboards. Point it at the same InfluxDB: Tributary's Healthspan, Sleep, Activity & fitness and Correlations dashboards draw it next to the other sources ([what they read](dashboards-design.md#series-written-by-other-tools)). |
| [fitbit-grafana](https://github.com/arpanghosh8453/fitbit-grafana) | Body & health, Sleep | Fitbit (Google Health) API | InfluxDB `FitbitHealthStats` | Heart rate, steps, sleep, SpO₂... from the Fitbit API, with its own dashboards. Its freshness line is read the same way as garmin-grafana's, below ("Fitbit data up to"). |
| [Takeback](https://github.com/vchatela-org/takeback) | Reading & media, Productivity | GDPR "download your data" archives (Amazon, Google, Meta...) | InfluxDB `MediaStats`, `ShoppingStats`, `DigitalStats` | Browses an archive, and pushes the numbers no dedicated tool provides: Kindle reading sessions (`source=kindle`), Audible, purchases, activity counts. Follows [the schema](schema.md). |

[Whoops](https://github.com/kryoseu/whoops), by kryoseu, used to be listed here
for Whoop (it writes PostgreSQL). Tributary's own [Whoop connector](connectors/whoop.md)
is built on it and writes the shared schema in InfluxDB, so a source keeps one
writer: thank you, kryoseu. Whoops still works on its own, for anyone who wants
its PostgreSQL tables.

The categories are the ones the UI and the README group every integration under
([`app/categories.py`](../app/categories.py)): a tool appears beneath each
category it feeds, and Tributary neither runs nor configures it. It is listed so
a domain is complete on the page, not to be set up there.

## When garmin-grafana's data last arrived

Tributary does not run garmin-grafana, but it shows how fresh its data is: one
read-only line on its card, on the overview (under each category it feeds) and
in Settings, under *Compatible tools*:

> Garmin data up to **2026-10-12 13:14** · last watch upload **2026-10-13 07:47**

- *Data up to* is the time of the newest `HeartRateIntraday` point
  (`SELECT last("HeartRate") FROM "HeartRateIntraday"`): garmin-grafana's own
  cursor, where its next fetch starts.
- *Last watch upload* is the time of the newest `DeviceSync` point
  (`SELECT * FROM "DeviceSync" ORDER BY time DESC LIMIT 1`), which
  garmin-grafana writes when it sees a new upload from the watch.
- **Only the times are read.** The values that come back with them (a heart
  rate, the device's name) are dropped unread: never kept, logged or shown.
  The one exception is a connector you switch on yourself:
  [WHOOP models](connectors/whoop_model.md) reads garmin-grafana's and
  fitbit-grafana's nights and heart rate to rebuild WHOOP's scores from them,
  and writes only its own `whoop_model` series.
- Times are in `TRIBUTARY_TZ`, like the rest of the UI. When the newest data is
  older than `TRIBUTARY_GARMIN_GRAFANA_STALE_HOURS`, the line is marked
  *Over 24 h old* with the warning sign: a warning, never an error, since
  Tributary does not run the tool.
- No InfluxDB, an unreachable or slow one, no `GarminStats` database or no point
  in it: the line reads *No Garmin data seen*, and its tooltip says which. It
  never fails a page.
- It is read when the overview or Settings is opened, at most once every 5
  minutes (garmin-grafana itself looks for an upload at that pace), and given up
  on after 2 seconds; the overview's own refresh never reads it.

**What it cannot tell is why.** garmin-grafana writes nothing when it polls and
finds no new upload, so a stopped fetcher and a watch that has not synced look
the same from InfluxDB: the line says *when* data last arrived, not *why*.
garmin-grafana's own logs say which. To be told rather than to look, a Grafana
alert on the same query ("no `HeartRateIntraday` point for 24 h") is the better
tool.

| Variable | Default | |
|---|---|---|
| `TRIBUTARY_GARMIN_GRAFANA_DATABASE` | `GarminStats` | The database garmin-grafana writes (its `INFLUXDB_DATABASE`). Empty: no line. |
| `TRIBUTARY_GARMIN_GRAFANA_STALE_HOURS` | `24` | Older than this, the line is marked stale. |
| `TRIBUTARY_FITBIT_GRAFANA_DATABASE` | `FitbitHealthStats` | The database fitbit-grafana writes (its `INFLUXDB_DATABASE`). Empty: no line. |
| `TRIBUTARY_FITBIT_GRAFANA_STALE_HOURS` | `24` | Older than this, fitbit-grafana's line is marked stale. |

It reads InfluxDB 1.x, as the rest of Tributary does: a garmin-grafana writing
to InfluxDB 3 is not seen. With several Garmin accounts in one database, the
line shows the newest of them all.

## Refresh hook: asking a tool to fetch now

A tool fetches on its own clock: fitbit-grafana reads today's heart rate every
few minutes but its workouts every hour and its sleep every four hours,
counted from its own start. A connector that reads its data, such as
[WHOOP models](connectors/whoop_model.md), then works on whatever was there at
that moment. A **refresh hook** lets Tributary ask the tool to fetch now:
*Refresh inputs and run* on such a connector's page (or its refresh page,
`/connectors/<key>/refresh`, which the Sleep planner dashboard links to) calls
the hooks of the tools it reads, runs the Tributary connectors it reads, then
runs the connector itself.

Tributary doesn't know how you run a tool (Docker Compose, Kubernetes, a
script), so the hook is just an address that you give it, and that the tool, or
anything in front of it, answers:

- **`POST <url>`**, with no body. With a token set, it carries
  `Authorization: Bearer <token>`.
- **A 2xx answer means the fetch is done and written.** The tool answers once
  its fetch has written to InfluxDB, so Tributary runs the next step on the new
  data. Anything else is a failed step: another status, a redirect (never
  followed, because it would carry the token elsewhere), or no answer within
  `TRIBUTARY_REFRESH_TIMEOUT_SECONDS`. The chain goes on either way, and the
  connector still runs on what is there.
- The answer's body is never read, and nothing of it is logged: not the
  address, the token or a byte of the answer. Each hook step shows only its
  outcome ("fetched in 12 s", "answered 503").
- The address comes from the environment only, never from a page or a request.
  Only `http://` and `https://` are called.

| Variable | Default | |
|---|---|---|
| `TRIBUTARY_FITBIT_GRAFANA_REFRESH_URL` | – | fitbit-grafana's refresh hook. Unset: its data is read as it is, and its freshness line says how old it is. |
| `TRIBUTARY_FITBIT_GRAFANA_REFRESH_TOKEN` | – | Sent as `Authorization: Bearer` to that hook. |
| `TRIBUTARY_GARMIN_GRAFANA_REFRESH_URL` | – | garmin-grafana's refresh hook. Unset: its data is read as it is, and its freshness line says how old it is. |
| `TRIBUTARY_GARMIN_GRAFANA_REFRESH_TOKEN` | – | Sent as `Authorization: Bearer` to that hook. |
| `TRIBUTARY_REFRESH_TIMEOUT_SECONDS` | `300` | How long a hook may take to answer, and how long a refresh waits for each of its runs. |

A tool with no hook of its own can still get one: a small service next to it
that restarts or triggers it and then answers. Keep the hook off the internet:
it starts calls to the tool's API.

**What a refresh cannot force:**

- **The device has to sync to its phone app.** A Fitbit or a Garmin sends its
  data only when its app syncs. Open the app first, then refresh.
- **A source may still be finishing what it holds.** Google Health has kept a
  Fitbit night ending at 01:42 until noon. A fetch then reads the short
  version, and the next refresh, once the source has finished, corrects it.

## The rules that keep them compatible

- One writer per source: never sync the same source with two tools into
  the same database. A tool that already covers a source wins.
- A tool writing into a shared database follows [the schema](schema.md):
  its own `source` value, the same field types for a shared measurement.
