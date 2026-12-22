# EMSO Status

Checks every dataset on the EMSO ERDDAP each night with the official
[metadata harmonizer](https://github.com/emso-eric/metadata-harmonizer), stores the results
in SQLite, and shows them on a small read-only website.

## Run it

```bash
uv venv -p 3.12 .venv
uv pip install -p .venv/bin/python ./metadata-harmonizer -e '.[dev]'
.venv/bin/emso-status-check                       # all datasets, results in data/status.db
.venv/bin/emso-status-check --only W1M3A_emso     # selected datasets
.venv/bin/emso-status-check --metadata-only       # skip the slower data test
.venv/bin/python -m pytest
```

Website, on http://127.0.0.1:8000 (set `EMSO_STATUS_DB` if the database is not `data/status.db`):

```bash
.venv/bin/uvicorn emso_status.web:app
```

`/api/status.json` and `/status.csv` export the latest results. `/health` answers 503 when no full check
has finished in the last 36 hours, so point monitoring at it.

## Put it on a server

On Ubuntu 24.04:

1. Install Docker, then log out and in again:

   ```bash
   sudo apt update && sudo apt upgrade -y
   sudo apt install -y git docker.io docker-compose-v2 docker-buildx
   sudo usermod -aG docker ubuntu
   ```

2. Get the project, start the website and run the first check:

   ```bash
   git clone https://github.com/TahaElGhadraoui/emso-harmonization-status.git
   cd emso-harmonization-status && mkdir -p data
   docker compose up -d --build web
   ./deploy/nightly.sh
   curl http://127.0.0.1:8000/health
   ```

   If the check stops with a connection timeout to `erddap.emso.eu`, the server cannot reach ERDDAP through its
   public address, which happens inside the same network. Create `compose.override.yaml` next to `compose.yaml`
   with the internal address of the reverse proxy, then run the check again:

   ```yaml
   services:
     check:
       extra_hosts:
         - "erddap.emso.eu:INTERNAL_PROXY_IP"
   ```

   Git ignores this file, so the internal address stays on the server. Keep a copy: a new server needs it too.

3. Run the check every night at 02:00 (server time) with `crontab -e`:

   ```
   0 2 * * * $HOME/emso-harmonization-status/deploy/nightly.sh > $HOME/emso-harmonization-status/data/nightly.log 2>&1
   ```

To update later: `git pull && docker compose up -d --build web`.

The site answers on port 8000. The reverse proxy adds the subdomain and HTTPS. `deploy/nightly.sh` keeps the 14
newest copies of the results in `data/backups`; copy them to another machine as well, since they are on the same disk.

## What the results mean

- **Required / optional metadata:** number of metadata tests passed, as counted by the harmonizer. The official
  report rounds to whole percents, so it can show 100% when a test still fails. We store exact counts.
- **Structure (`operational_status` in the exports):** the harmonizer's operational test on the last 7 days of data.
- **Harmonized:** every required metadata test passed and the operational test passed. It is left empty
  when the metadata is complete but the data could not be tested, or when the metadata could not be read.
- **Almost there / needs work:** at least 95% of the required metadata tests pass, or fewer.
- **Unreachable:** ERDDAP, or the partner server it redirects to, did not deliver. The reason is in `message`.

Runs made with `--only` or `--metadata-only` are stored with `full = 0`; anything that displays
status should use the latest run with `full = 1` and `status = 'finished'`.

## Facilities

Datasets are grouped by `emso_regional_facility_name`, then the older `emso_facility`, then the dataset
ID rules in `emso_status/facilities.yaml`. Grouping never changes a score.

## The harmonizer copy

`metadata-harmonizer/` holds the code of [release 1.1.2](https://github.com/emso-eric/metadata-harmonizer) (MIT license,
© EMSO ERIC) with one fix, versioned 1.1.2+emso.2. The specifications say that a comma
in an official SeaDataNet name is written as a semicolon ("Apogee Instruments; Inc."), but the public release only
accepts a dash. Our copy accepts both. A name written with a comma is rejected, as the specifications require.

Checks made with 1.1.2+emso.1 (22 December 2026) wrongly accepted commas, so 38 datasets scored slightly too high.
