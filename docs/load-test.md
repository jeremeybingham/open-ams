# Load test results (#31)

The load test (`tools/load-test.sh`, method in D-0149) measures the load target (D-0104) and the footprint of one
install (D-0110). These are the results on the v0.1 skeleton, run on 2026-11-27.

## Setup

- **Server:** the Compose install (web with 3 gunicorn processes, worker, PostgreSQL 18, Caddy) in a box limited to
  **2 CPUs and 4 GB of memory, no swap**. The host was an Intel i9-9900K under WSL2. A real 2-vCPU cloud server may
  be slower per core.
- **Data:** `demo_data` with 10,000 members; 2,000 member logins and 20 staff logins (TOTP).
- **Load, 10 minutes after the ramp:**
  - 67 member users, each starting one portal visit a minute: 4,000 visits an hour, the D-0104 peak hour (a fifth of
    20,000 logins a day). A visit is the login page, logging in, the portal home, the profile, then logging out;
    one visit in five edits the details.
  - 10 staff users, each opening a people list page, a search or a member page every 5 to 15 seconds.
- **Not covered yet:** payments and the bill run do not exist in v0.1. They join the test in v0.4, money (D-0104, D-0178).

## Results

Response times in milliseconds. Two runs with the same load: the first with Django's PBKDF2 password hasher
(1.5 million rounds), the second with Argon2id (D-0150). No request failed and no server errors were logged in
either run.

| Page | Requests | PBKDF2 median | PBKDF2 95% | Argon2 median | Argon2 95% |
|---|---|---|---|---|---|
| Log in (member) | 670 | 630 | **790** | 270 | 400 |
| Log in (staff, password step) | 10 | 680 | **910** | 290 | **540** |
| Authenticator code | 10 | 82 | 130 | 100 | 150 |
| Login page | 680 | 11 | 21 | 11 | 19 |
| Portal home | 670 | 9 | 14 | 11 | 49 |
| Portal profile | 670 | 22 | 62 | 34 | 120 |
| Portal edit details | 138 / 158 | 16 | 51 | 18 | 53 |
| Portal save details | 138 / 158 | 42 | 95 | 40 | 200 |
| Log out | 670 | 23 | 62 | 30 | 180 |
| Staff member page | 214 / 235 | 53 | 110 | 59 | 210 |
| Staff people list | 167 / 179 | 68 | 110 | 72 | 200 |
| Staff people search | 195 / 164 | 29 | 68 | 35 | 120 |
| **All requests** | 4,232 / 4,274 | 23 | **650** | 33 | **300** |

- **PBKDF2 misses the target.** A login took 630 ms at the median, and it was the only slow page. With logins
  being a quarter of the requests, 95% of all requests took up to 650 ms.
- **Argon2 meets it.** 95% of all requests take under 300 ms and member logins under 400 ms. The staff password step
  was 540 ms at 95%, but that is one of only 10 requests. Argon2's settings (two passes, 100 MB, 8 lanes) make it
  use both CPUs during a hash, so other pages slow a little while a login runs. They stay well under the target.

## Footprint (D-0110)

Memory as Docker reports it (without the file cache), for the Argon2 run:

| | At rest | After the run |
|---|---|---|
| web (3 gunicorn processes) | 241 MB | 325 MB |
| worker | 96 MB | 96 MB |
| Caddy | 14 MB | 44 MB |
| PostgreSQL | 118 MB | 134 MB |
| **The whole server** | 735 MB | 882 MB (highest sample under load: 884 MB of 4 GB) |

- The PBKDF2 run gave the same figures within 30 MB.
- **Per install before PostgreSQL:** about 350 MB at rest and 470 MB after the run, below the 0.5 to 1 GB estimate
  in `plan/04-architecture.md`.
- **Database:** 56 MB with 10,000 members and their demo data.
- **CPU:** the box used 1.1 of its 2 CPUs at most with Argon2, about 0.6 on average; with PBKDF2, 1.8 at most.

## Minimum server

**2 CPUs, 4 GB of memory, 40 GB of disk stays the minimum (D-0151).**

- At the peak hour the install uses about a fifth of the memory and about a third of the CPU, so 4 GB leaves room
  for PostgreSQL's cache, backups, upgrades (two images during a pull) and the bill run that v0.4 adds.
- 2 CPUs are needed: Argon2 hashing takes both during a login.
- The test runs again in v0.4 with payments and the bill run, and before each release that touches money (D-0104).

## Running it

`tools/load-test.sh open-ams:dev` takes about 20 minutes. It needs about 2 GB of disk for the box's Docker volume,
which is deleted afterwards. The results go to `/tmp/open-ams-load/<time>/`: `summary.txt`, Locust's CSV and HTML
report, and the samples taken every 15 seconds.
