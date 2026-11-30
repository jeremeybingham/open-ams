# Load test results (#31, #136)

The load test (`tools/load-test.sh`, method in D-0149 and D-0195) measures the load target (D-0104) and the footprint
of one install (D-0110). The latest results, with the public website on (#136, v0.3, run on 2026-11-30), come first;
the results on the v0.1 skeleton (#31, 2026-11-27) follow.

## With the website (#136)

### Setup

The same box and data as in v0.1 (below): the Compose install limited to **2 CPUs and 4 GB, no swap**, on the
i9-9900K under WSL2, `demo_data` with 10,000 members and its demo site. The website is on (`OPEN_AMS_WEBSITE`) with
the page cache's defaults (600 s). Load, 10 minutes:

- **Members:** 67 users, 4,000 portal visits an hour as in v0.1, now drawn from members with a current membership
  of this association. Besides the v0.1 visit, one visit in three opens the members-only page and searches the
  portal's member directory.
- **Website visitors:** 67 users, 4,000 visits an hour, signed out. A visit is the home page and three random
  public pages with their images (about 16,000 pages an hour). One page view in four carries a campaign query
  string (`?utm_source=...`), which the page cache never answers, so the page is built each time; the rest come from
  the cache. One visit in five searches the site, one in five searches the website directory page (never cached)
  and one in twenty sends the contact form.
- **Staff:** 10 users as in v0.1.

### Results

Response times in milliseconds. No request failed.

| Page | Requests | Median | 95% | 99% |
|---|---|---|---|---|
| Website page (from the page cache) | 1,953 | 39 | 150 | 300 |
| Website page (built: query string) | 621 | 47 | 160 | 240 |
| Website image (Caddy, from the volume) | 3,954 | 1 | 3 | 6 |
| Website search | 124 | 39 | 82 | 150 |
| Website directory search | 117 | 130 | 320 | 410 |
| Contact form / sending it | 39 / 39 | 46 / 52 | 150 / 120 | 170 / 180 |
| Log in (member) | 653 | 140 | 340 | 440 |
| Members-only page | 236 | 52 | 150 | 220 |
| Portal directory search | 229 | 230 | **440** | 610 |
| Portal home / profile | 653 / 648 | 25 / 45 | 110 / 110 | 190 / 170 |
| Portal edit / save details | 143 / 142 | 33 / 57 | 150 / 180 | 340 / 240 |
| Staff member page / list / search | 236 / 166 / 178 | 100 / 75 / 32 | 220 / 170 / 120 | 350 / 280 / 270 |
| **All requests** | 11,451 | 26 | **200** | 330 |

- **The target holds with the website on:** every page is under 500 ms for 95% of its requests, and all requests
  together under 200 ms. That is nearly three times the requests of the v0.1 run.
- **The slowest page is the directory search** (portal 440 ms, website 320 ms at 95%): a search over 10,000 people
  through the directory's scopes. It is the page to watch as members grow.
- **The page cache helps less than expected here:** a built page (47 ms median) is close to a cached one (39 ms). The
  demo pages are small; a page with a published report or a long people list costs more to build.

### Footprint

| | At rest | Highest under load | After the run |
|---|---|---|---|
| web (3 gunicorn processes) | 290 MB | 572 MB | 459 MB |
| worker | 136 MB | 136 MB | 136 MB |
| Caddy | 12 MB | 62 MB | 52 MB |
| PostgreSQL | 205 MB | 230 MB | 228 MB |
| **The whole server** | 929 MB | 1.14 GB of 4 GB | 1.13 GB |

- **Database:** 121 MB with 10,000 members (56 MB in v0.1: the v0.2 and v0.3 demo data).
- **CPU:** 0.85 of the 2 CPUs on average, both at the highest sample (logins, with Argon2, take both for a moment).

### The minimum server

**2 CPUs, 4 GB of memory and 40 GB of disk stays the minimum with the website on (D-0151, D-0195).** Memory under
load grew from 884 MB to 1.14 GB, still under a third of the box; CPU averages under half.

### Changes to the test (D-0195)

Three fixes; the v0.1 figures below were taken without them:

- **Steady visits.** Locust's `constant_pacing` counts each user's pace from when the user was made, so users
  spawned within the same half minute kept visiting in step: a burst every minute, then a lull (the v0.1 run went
  from 1 to 10 requests a second each minute). The Locust file now paces each user from its own random start, and
  the requests arrive at a steady 15 to 23 a second. The v0.1 run was harder on the server than its average rate.
- **Background jobs first.** `demo_data` leaves jobs (requirement statuses, report runs) that kept the worker busy
  for the first minutes of a run; the test now waits until no job is due before it measures.
- **The demo association named.** As the install guide says, the test adds the `OPEN_AMS_ASSOCIATION` line
  `demo_data` prints to `.env`. In v0.1 no membership counted as this association's, so the portal showed less than
  on a real install.

## The v0.1 skeleton (#31)

### Setup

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

### Results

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

### Footprint (D-0110)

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

### Minimum server

**2 CPUs, 4 GB of memory, 40 GB of disk stays the minimum (D-0151).**

- At the peak hour the install uses about a fifth of the memory and about a third of the CPU, so 4 GB leaves room
  for PostgreSQL's cache, backups, upgrades (two images during a pull) and the bill run that v0.4 adds.
- 2 CPUs are needed: Argon2 hashing takes both during a login.
- The test runs again in v0.4 with payments and the bill run, and before each release that touches money (D-0104).

## Running it

`tools/load-test.sh open-ams:dev` takes about 25 minutes. It needs about 2 GB of disk for the box's Docker volume,
which is deleted afterwards. The results go to `/tmp/open-ams-load/<time>/`: `summary.txt`, Locust's CSV and HTML
report, and the samples taken every 15 seconds. `LOAD_SITE_VISITS_PER_HOUR` sets the website visits (0 leaves the
website off, as in v0.1); the other settings are in the script's header.
