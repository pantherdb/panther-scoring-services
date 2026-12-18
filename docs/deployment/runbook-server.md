# Runbook: the Frontend on Our Server

How to build the site on the server with Docker, and serve it beside the API at one address, so its calls to `/api/v1` need no CORS. It's how the frontend is served; [GitHub Pages](runbook-pages.md), which takes the same build, isn't used. The image is `frontend/Dockerfile`; the change that added it is `add-frontend-image`.

The server needs Docker and a checkout of this repository, but no Node. HTTPS, the hostname and which ports are open are the server's front end, as [hosting.md](../design/hosting.md) says; this runbook covers what runs behind it, and what the front end must pass on.

## Two Ways, One Build

Both run `npm ci` and `npm run build` in a container. The build fails if it contains the API mocking library or the mock data banner (`npm run check:no-mocks`).

| | A: the `web` container | B: the built files |
| --- | --- | --- |
| What runs | nginx in a container, on port 8080, serving the site and forwarding `/api/` to the API | Nothing new: the server's web server serves a folder |
| The server's web server | Forwards the site's address to the container | Serves the folder, and forwards `/api/` to the API itself |
| Updating | Like the API: rebuild the image, restart the container | Build into a new folder, swap it in |
| A path such as `/scoring/` | Only if the front end strips it (below) | Yes |

Pick one. The server keeps working as it does today until someone switches.

## Building on the Server

### The server's CA certificate

The server re-signs TLS, so a download during the build fails unless it trusts the server's CA: `npm ci` stops with `SELF_SIGNED_CERT_IN_CHAIN` or "unable to get local issuer certificate". Node doesn't use the system's certificates, so pass the CA to the build as a secret, on every build command below:

```bash
docker build --secret id=ca,src=<the CA certificate, .pem> ...
```

The certificate is used only by `npm ci`, and isn't kept in the image or its layers. Without the secret, the build is the same as anywhere else.

The API image, from the root `Dockerfile`, doesn't take the CA yet: its downloads fail the same way. That's an open question in [hosting.md](../design/hosting.md#getting-the-image-to-the-server).

### Build settings

The defaults suit a site at the root of its address, with the API at `/api/` on the same address. Change them with `--build-arg` only if that isn't so.

| Build argument | Default | What it sets |
| -------------- | ------- | ------------ |
| `BASE_PATH` | `/` | The path the site is served under, such as `/scoring/` |
| `VITE_API_BASE_URL` | empty: the relative `/api/v1` | The API's URL, without `/api/v1`, if the API is at another address |

More on both in [frontend.md, Build Settings](../testing/frontend.md#build-settings).

## A: The `web` Container

### Put it on the API's network, once

The `web` container finds the API by its container name. Docker resolves names only on a network someone created, not on its default one. If the API container isn't on one yet:

```bash
docker network create panther
docker network connect panther <the API container's name>
```

`docker inspect -f '{{json .NetworkSettings.Networks}}' <the API container's name>` shows the networks it's on: `bridge` alone is the default one. Connecting doesn't restart the API, and its published ports keep working.

### Build and start it

From the repository's root, on the commit to deploy:

```bash
git pull
docker build --secret id=ca,src=<the CA certificate> -t panther-web frontend
docker run -d --name panther-web --restart unless-stopped \
  --network panther \
  -e API_UPSTREAM=http://<the API container's name>:8000 \
  -p 127.0.0.1:<host port>:8080 panther-web
```

- **`API_UPSTREAM`** is the API's address on the network, without a path: `http://api:8000` unless set, the API's service name in `compose.yaml`. The port is the API's inside its container, 8000, whatever port the API has on the server. A trailing slash is dropped.
- **nginx looks the API's name up again** every 10 seconds, so the site keeps working when the API's container is replaced. The API must be running when `panther-web` starts.
- **`<host port>`** is any free port on the server. The container always listens on 8080 inside; only the host side changes, with no rebuild. `127.0.0.1:` makes it reachable from the server alone, so the public reaches the site only through the server's front end.

### What the server's front end needs

- **Forward the site's address to `http://127.0.0.1:<host port>`,** `/api/` included: the container forwards that to the API.
- **A body limit of at least 17 MiB** for it, such as nginx's `client_max_body_size 17m;`. nginx's default is 1 MiB: a larger job, such as a long `refmap` list, would get the front end's own `413` page before it reaches the API's 16 MiB limit and its error message.
- **Its forwarded headers:** the container passes on the `Host` and `X-Forwarded-Proto` it receives, so the API sees the address and the `https` the user used. The front end should set `X-Forwarded-Proto` when it ends HTTPS, as nginx does with `proxy_set_header X-Forwarded-Proto $scheme;`.
- **A path such as `/scoring/`:** build with `--build-arg BASE_PATH=/scoring/`, and have the front end strip the path when it forwards, as nginx does with `location /scoring/ { proxy_pass http://127.0.0.1:<host port>/; }`, the trailing slash included. The container serves the site at its own `/`; forwarded with the path, its pages load blank. Or use B, which serves a path directly.

### Update it

```bash
git pull
docker tag panther-web panther-web:previous      # keep the running build, to roll back
docker build --secret id=ca,src=<the CA certificate> -t panther-web frontend
docker rm -f panther-web
docker run ...                                     # the same command as above
```

**To roll back,** remove the container and run the same command with `panther-web:previous`.

**When the API's container is replaced,** start the new one with `--network panther`, the same name and `--init` ([The API's Container](#the-apis-container)). `panther-web` finds it without a restart.

## B: The Built Files

### Build them

From the repository's root, write the files to a new folder next to the one the web server serves:

```bash
git pull
docker build --secret id=ca,src=<the CA certificate> \
  --target site --output type=local,dest=<web root>.new frontend
```

The folder holds `index.html`, `404.html` and `assets/`.

### Swap them in

```bash
mv <web root> <web root>.previous
mv <web root>.new <web root>
```

**To roll back,** swap the folders back. Remove `<web root>.previous` before the next update.

### What the web server needs

The same as the `web` image's nginx config, `frontend/nginx/default.conf.template`:

- **Deep links:** a path that isn't a file gets `index.html`, such as nginx's `try_files $uri $uri/ /index.html;`. Without it, reloading `/jobs/<id>` gives a 404.
- **`/api/` forwarded to the API,** with a body limit of at least 17 MiB, a little over the API's 16 MiB: nginx's default is 1 MiB.
- **Caching:** files under `/assets/` can be cached for a year; `index.html` should be revalidated (`Cache-Control: no-cache`), so a new build shows at once.

## The API's Data

The API reads each service's data from the folder `PANTHER_DATA_DIR` names, mounted read-only into its container, with a folder for each PANTHER release it serves: 19 and 20 for refmap, hmmscore and treegrafter. The cSNP data, frozen at PANTHER 9, is under `csnp/`. For ID mapping, each release's generic mapping data is under `refmap/<release>/`; for HMM scoring, its HMM library is under `hmmscore/<release>/` ([below](#the-hmm-library)); and for TreeGrafter, its TreeGrafter library and a PAINT annotation release are under `treegrafter/<release>/` ([below](#the-treegrafter-data)). Until a release's data is there, that service's jobs on that release fail with the generic error, and the API's log says at startup which files are missing, naming the service and the release (`refmap jobs for PANTHER 20 will fail until the refmap data is in place: …`); everything else works.

Each release needs this much room in the data folder, measured on our server where it says so ([2026-12-14-server.md](2026-12-14-server.md#disk)):

| Service | PANTHER 19 | PANTHER 20 |
| ------- | ---------- | ---------- |
| refmap | About 680 MB, 176 MB of it the classification JSON | 671 MB with the classification JSON, on the server |
| hmmscore | 67 GB | 61 GB, on the server |
| treegrafter | About 4.4 GB for the library, plus 320 MB per prepared annotation release | 4.4 GB with one prepared release, on the server |

The downloads need room of their own until they're deleted: 18.5 GB for 19's HMM library tarball and 18.1 GB for 20's, about 3 GB for each TreeGrafter library, and less than 200 MB for the rest. `hmmscore data fetch` also writes the library into a temporary folder in the data folder before moving it into place. Check `df -h <the data folder>` before fetching a release.

Fetch each release once, before or with the deploy that serves it. The server's outbound HTTPS goes through a TLS-inspecting proxy whose CA the container doesn't trust: the CA secret is used only while the image builds, and leaves nothing in it. So download each release on the host, which trusts the CA, then hand the local copies to the engine's CLI in the API image, as the user who owns the data folder. Both releases' refmap files have the same names, so use a new, empty folder for each. For PANTHER 19:

```bash
curl -fO https://data.pantherdb.org/ftp/generic_mapping/archive/2024-06-20/panther_classifications.tar.gz
curl -fO https://data.pantherdb.org/ftp/generic_mapping/archive/2024-06-20/stats
docker run --rm --user "$(id -u):$(id -g)" -v <the data folder>:/fetch -v "$PWD:/release:ro" <the API image> \
  panther-engine refmap data fetch --data-dir /fetch --panther 19 \
  --tarball /release/panther_classifications.tar.gz --stats /release/stats
```

For PANTHER 20:

```bash
curl -fO https://data.pantherdb.org/ftp/generic_mapping/archive/2026-12-15/panther_classifications.tar.gz
curl -fO https://data.pantherdb.org/ftp/generic_mapping/archive/2026-12-15/stats
docker run --rm --user "$(id -u):$(id -g)" -v <the data folder>:/fetch -v "$PWD:/release:ro" <the API image> \
  panther-engine refmap data fetch --data-dir /fetch --panther 20 \
  --tarball /release/panther_classifications.tar.gz --stats /release/stats
```

It checks each copy's size and sha256 against that release's pin in the engine (`refmap/pins/<release>.json`), then every file it writes, and writes nothing under `refmap/<release>/` unless every file matches. Run again, it writes nothing and only checks the files. The user it runs as must be able to write to `refmap/` itself: on our server, refmap's 19 data predated the engine's `fetch`, and fetching 20 stopped with `Permission denied` until `chown` gave that user `refmap/`'s top level ([2026-12-14-server.md](2026-12-14-server.md#manual-steps)). The downloaded copies can be deleted afterwards. On a host whose container can reach `data.pantherdb.org` directly, leave out the second `-v`, `--tarball` and `--stats`, and it downloads the release itself.

To check a release already in place, run `verify` in the same `docker run`, without the second `-v`:

```bash
docker run --rm --user "$(id -u):$(id -g)" -v <the data folder>:/fetch <the API image> \
  panther-engine refmap data verify --data-dir /fetch --panther 19
docker run --rm --user "$(id -u):$(id -g)" -v <the data folder>:/fetch <the API image> \
  panther-engine refmap data verify --data-dir /fetch --panther 20
```

The API reads the data when a job runs, so it needs no restart, though its startup line keeps saying the data is missing until the next one. The data changes only with a new pin in the engine; [api.md, The refmap Data](../testing/api.md#the-refmap-data) has the details.

`GET /refmap/organisms/{code}/classification` sends each organism's classification as a gzipped JSON file built from those files, `refmap/<release>/classification_json/<code>.json.gz`, 176 MB in all for 19. Build it for each release on the server, in the API image as `fetch` runs, or on any machine with the same release, such as the HPC system, and copy it.

**On the server,** as the user who owns the data folder. No copy is needed: the build writes each file beside its target and renames it into place, so the API never sends a half-written one:

```bash
docker run --rm --user "$(id -u):$(id -g)" -v <the data folder>:/fetch <the API image> \
  panther-engine refmap data build-json --data-dir /fetch --panther 19
docker run --rm --user "$(id -u):$(id -g)" -v <the data folder>:/fetch <the API image> \
  panther-engine refmap data build-json --data-dir /fetch --panther 20
```

**Elsewhere,** such as the HPC system, with the engine installed there:

```bash
panther-engine refmap data build-json --data-dir <the data folder> --panther 19
panther-engine refmap data build-json --data-dir <the data folder> --panther 20
```

Then copy each release's `classification_json/` into the server's `refmap/<release>/` so that no file is ever half-written where the API reads it: `rsync --delay-updates` writes each file beside its target and renames them into place only once every one has arrived, so a request during the copy gets the old file or the new one, never a truncated one. `-p` with `--chmod` sets every file's mode, new or replaced, so the API's user can read them whatever the receiving account's umask; without `-p`, rsync leaves a replaced file's mode as it was and masks a new one's, and a file the API can't read answers the generic error though the startup check, which only looks for each file, reports nothing missing. For release 20:

```bash
rsync -rtp --delay-updates --chmod=D755,F644 <the data folder>/refmap/20/classification_json/ \
  <server>:<the server's data folder>/refmap/20/classification_json/
```

Don't use `cp` or `scp` into the live folder: they write the server's copy in place. The build takes about a minute, and the same release gives the same bytes. Until a release's files are there, that endpoint answers the generic error for it, and the API's startup log says how many are missing (`refmap classifications for PANTHER 20 will fail until the classification JSON is built …`). Build them again whenever that release's refmap data changes.

### The HMM Library

HMM scoring reads each release's HMM library, a tarball on `data.pantherdb.org`:

| Release | Tarball | In place | Model files |
| ------- | ------- | -------- | ----------: |
| 19 | `hmm_scoring/19.0/PANTHER19.0_hmmscoring.tgz`, 18.5 GB | 67 GB under `hmmscore/19/` | 143,693 |
| 20 | `hmm_scoring/20.0/PANTHER20.0_hmmscoring.tgz`, 18.1 GB | 61 GB under `hmmscore/20/` | 133,525 |

Each unpacks to the README, `globals/` (`names.tab` and the four pressed `binHmm` files) and a model file for each family and subfamily under `books/`. Until a release's library is there, `hmmscore` jobs on that release fail with the generic error, and the API's log says at startup what's missing (`hmmscore jobs for PANTHER 20 will fail until the hmmscore data is in place: …`); everything else works.

Fetch each release once, before or with the deploy that serves it, as the refmap data is: download the tarball on the host, which trusts the proxy's CA, then hand the local copy to the engine's CLI in the API image, as the user who owns the data folder. From a folder with room for the tarball, one release at a time. For PANTHER 19:

```bash
curl -fO -C - https://data.pantherdb.org/ftp/hmm_scoring/19.0/PANTHER19.0_hmmscoring.tgz
docker run --rm --user "$(id -u):$(id -g)" -v <the data folder>:/fetch -v "$PWD:/release:ro" <the API image> \
  panther-engine hmmscore data fetch --data-dir /fetch --panther 19 --tarball /release/PANTHER19.0_hmmscoring.tgz
```

For PANTHER 20:

```bash
curl -fO -C - https://data.pantherdb.org/ftp/hmm_scoring/20.0/PANTHER20.0_hmmscoring.tgz
docker run --rm --user "$(id -u):$(id -g)" -v <the data folder>:/fetch -v "$PWD:/release:ro" <the API image> \
  panther-engine hmmscore data fetch --data-dir /fetch --panther 20 --tarball /release/PANTHER20.0_hmmscoring.tgz
```

`-C -` resumes a download that stopped. `fetch` checks the tarball's size and sha256 against that release's pin in the engine (`hmmscore/pins/<release>.json`), keeps only what scoring reads, and checks every file it writes, in a temporary folder inside the data folder, before moving any into place: the data folder needs room for the library while it's written, and the user `fetch` runs as must be able to write to the data folder itself, not only `hmmscore/`. On the server, the data folder belonged to root, and `fetch` stopped with `Permission denied` until `chown` gave its top level to that user ([2026-11-20-server.md](2026-11-20-server.md)). It writes nothing under `hmmscore/<release>/` unless every file matches, and run again, it only checks the files. On the server, 20's took 6 min 18 s. The tarball can be deleted afterwards.

To check a release already in place:

```bash
docker run --rm --user "$(id -u):$(id -g)" -v <the data folder>:/fetch <the API image> \
  panther-engine hmmscore data verify --data-dir /fetch --panther 19
docker run --rm --user "$(id -u):$(id -g)" -v <the data folder>:/fetch <the API image> \
  panther-engine hmmscore data verify --data-dir /fetch --panther 20
```

If `fetch` runs in a detached container (`docker run -d`), wait for it to exit (`docker wait <the container>`) before running `verify`: `fetch` moves files into `hmmscore/<release>/` only at the end, so a `verify` while it runs lists files as missing ([2026-12-14-server.md](2026-12-14-server.md#manual-steps)). The API reads the library when a job runs, so it needs no restart, though its startup line keeps saying the data is missing until the next one. [engine.md, The hmmscore Full Library](../testing/engine.md#the-hmmscore-full-library) has the details.

### The TreeGrafter Data

TreeGrafter reads each release's TreeGrafter library and one of its PAINT annotation releases, under `treegrafter/<release>/`: about 4.4 GB for the library and 320 MB per prepared annotation release.

| Release | Library | Families | Active annotation release |
| ------- | ------- | -------: | ------------------------- |
| 19 | `downloads/TreeGrafter/PANTHER19.0_data_trees_hmms_only.tar.gz`, 3.07 GB | 15,683 | 2026-08-28, from GO's 2026-08-05, about 24 MB |
| 20 | `downloads/TreeGrafter/PANTHER20.0_data.tar.gz`, 3.04 GB | 15,790 | 2026-12-15, from GO's 2026-08-05, about 21 MB |

Until a release's data is there, `treegrafter` jobs on that release fail with the generic error, and the API's log says at startup what's missing (`treegrafter jobs for PANTHER 20 will fail until the treegrafter data is in place: …`); everything else works.

Fetch each release once, before or with the deploy that serves it, with the engine's CLI in the API image, as the user who owns the data folder:

```bash
docker run --rm --user "$(id -u):$(id -g)" -v <the data folder>:/fetch <the API image> \
  panther-engine treegrafter data fetch --data-dir /fetch --panther 19 --annotations 2026-08-28
docker run --rm --user "$(id -u):$(id -g)" -v <the data folder>:/fetch <the API image> \
  panther-engine treegrafter data fetch --data-dir /fetch --panther 20 --annotations 2026-12-15
```

`fetch` downloads the library and the annotation release `--annotations` names, checks both against that release's pins in the engine (`treegrafter/pins/<release>.json`, which lists the pinned annotation releases), prepares the annotation release and makes it active. Preparing a release takes about 1.4 GB of memory. Always name the annotation release for 19: without `--annotations`, `fetch` takes the one `paint/current/` holds, and once that's 20's, fetching 19 stops, since 20's isn't one of 19's pins.

On our server, the container can't download through the proxy, so download each release's library and annotation release on the host, as for the HMM library, and hand `fetch` the local copies. Both releases' annotation files have the same name, so use a new, empty folder for each, with room for the library's tarball. For PANTHER 19:

```bash
curl -fO -C - https://data.pantherdb.org/ftp/downloads/TreeGrafter/PANTHER19.0_data_trees_hmms_only.tar.gz
curl -fO https://data.pantherdb.org/ftp/downloads/paint/19.0/2026-08-28/PAINT_TreeGrafter_Annotations_TOTAL.txt.gz
docker run --rm --user "$(id -u):$(id -g)" -v <the data folder>:/fetch -v "$PWD:/release:ro" <the API image> \
  panther-engine treegrafter data fetch --data-dir /fetch --panther 19 \
  --library /release/PANTHER19.0_data_trees_hmms_only.tar.gz \
  --annotations 2026-08-28 --annotation-file /release/PAINT_TreeGrafter_Annotations_TOTAL.txt.gz
```

For PANTHER 20:

```bash
curl -fO -C - https://data.pantherdb.org/ftp/downloads/TreeGrafter/PANTHER20.0_data.tar.gz
curl -fO https://data.pantherdb.org/ftp/downloads/paint/20.0/2026-12-15/PAINT_TreeGrafter_Annotations_TOTAL.txt.gz
docker run --rm --user "$(id -u):$(id -g)" -v <the data folder>:/fetch -v "$PWD:/release:ro" <the API image> \
  panther-engine treegrafter data fetch --data-dir /fetch --panther 20 \
  --library /release/PANTHER20.0_data.tar.gz \
  --annotations 2026-12-15 --annotation-file /release/PAINT_TreeGrafter_Annotations_TOTAL.txt.gz
```

On the server, 19's took 1 min 47 s ([2026-12-07-server.md](2026-12-07-server.md#manual-steps)) and 20's 1 min 41 s ([2026-12-14-server.md](2026-12-14-server.md#manual-steps)). The downloaded copies can be deleted afterwards. To check a release already in place:

```bash
docker run --rm --user "$(id -u):$(id -g)" -v <the data folder>:/fetch <the API image> \
  panther-engine treegrafter data verify --data-dir /fetch --panther 19
docker run --rm --user "$(id -u):$(id -g)" -v <the data folder>:/fetch <the API image> \
  panther-engine treegrafter data verify --data-dir /fetch --panther 20
```

[engine.md, The treegrafter Data](../testing/engine.md#the-treegrafter-data) has the details, and how to move to a newer annotation release.

### The API's Settings

`PANTHER_API_RESULTS_BUDGET_MIB` caps the memory the finished jobs' results may take; set it to suit the server ([api.md, Settings](../testing/api.md#settings)).

The five `hmmscore` settings bound what an HMM search may take: `PANTHER_API_HMMSCORE_MAX_RESIDUES` (10,000), `PANTHER_API_HMMSCORE_TIME_LIMIT_SECONDS` (720, at 10,000 residues), `PANTHER_API_HMMSCORE_MIN_TIME_LIMIT_SECONDS` (120, for the shortest sequence), `PANTHER_API_HMMSCORE_MAX_RUNNING` (1) and `PANTHER_API_HMMSCORE_CPU` (0). Their defaults were starting points, with times from a workstation. On 2026-11-20, a short and a long query timed on the server with the full library kept all five ([2026-11-20-server.md](2026-11-20-server.md), #68). Time them again after a change to the server or the library, and set the server's values from them; a lower residue limit goes into [divergence 11](../parity/divergences.md), and other time limits into divergence 14. [api.md, Settings](../testing/api.md#settings) says what each does.

The five `treegrafter` settings do the same for a graft: `PANTHER_API_TREEGRAFTER_MAX_RESIDUES` (10,000, divergence 16), `PANTHER_API_TREEGRAFTER_TIME_LIMIT_SECONDS` (720, at 10,000 residues), `PANTHER_API_TREEGRAFTER_MIN_TIME_LIMIT_SECONDS` (300, for the shortest sequence; divergence 17), `PANTHER_API_TREEGRAFTER_MAX_RUNNING` (1), and `PANTHER_API_HMM_LIBRARY_MAX_RUNNING` (1), the cap hmmscore and treegrafter jobs share, since each reads a PANTHER HMM library and a graft adds EPA-ng. With it at 1, an HMM search and a graft never run at once. On 2026-12-03, five grafts timed on the server with the full library kept all five ([2026-12-07-server.md](2026-12-07-server.md#the-settings), #94). Time them again after a change to the server or the library, and set the server's values from them; a change goes into the divergences named.

### The API's Container

Start the API's container with an init process: `--init` on its `docker run`, as compose's `init: true` does for the `api` service. When a worker process dies, however it dies, the kernel kills the tool it was running (`hmmscan`, `hmmsearch`, `blastp` or `epa-ng`), so no search or graft runs on without its time limit: the engine starts each search tool with `PR_SET_PDEATHSIG` (`wire-hmmscore`, design.md, decision 9). The killed tool is left to the container's first process to reap. Without an init, that's the API, which doesn't, so each such tool stays a zombie until the container restarts: harmless, but it shouldn't build up.

It runs as `panther-api`, published on the server's loopback only, with the data folder mounted read-only. To replace it with another image, keeping its settings (`docker inspect panther-api` shows them):

```bash
docker stop panther-api && docker rm panther-api
docker run -d --name panther-api --init --restart unless-stopped -p 127.0.0.1:8000:8000 \
  -v <the data folder>:/data:ro -e PANTHER_DATA_DIR=/data \
  -e PANTHER_API_JOB_WORKERS=4 -e PANTHER_API_CORS_ORIGINS=<the allowed origins> \
  <the API image>
```

Jobs are kept in the API's memory, so a job still running when it stops is lost. Check its log afterwards: `docker logs panther-api 2>&1 | grep -E 'ERROR|WARNING|will fail'` prints nothing when every release's data is in place.

**Rolling the API back:** run the previous image, as for the `web` container, but **never an API image older than `panther-api:09eecda`**, the oldest that serves every release the PANTHER website calls ([2026-12-15-server.md](2026-12-15-server.md#rolling-back)). The website names the release on every call (`panther`, `add-panther-20`):

- **An image older than `09eecda`,** such as `6944a6e`, serves 19 alone and ignores the `*/20/` folders, so the PANTHER 20 site's calls, which name 20, get a `422`.
- **An image older than `6944a6e`** also refuses the `panther` field, so every call from either site gets a `422` ([2026-12-11-server.md](2026-12-11-server.md#rolling-back)).

The oldest safe image moves up whenever the website starts calling something an older image doesn't serve. The dated deployment record of that change names the new one: put it in the rule above. The frontend works with any API image from `6944a6e` on.

### Serving a New PANTHER Release

PANTHER 20 was added beside 19 this way on 2026-12-14 ([2026-12-14-server.md](2026-12-14-server.md)):

1. **Check the disk** for the new release's folders and its downloads ([The API's Data](#the-apis-data)).
2. **Load the image that serves it** beside the running one. An image can fetch a release it pins before it serves it, so the data can come first, but verify with the image you'll deploy. A trial container's health and versions prove the image, not the data: neither reads the data folder, and Docker creates a mistyped host folder empty. Check its startup log, or a route that reads the data, such as an organism's classification.
3. **Fetch and verify the new release's data for each service while the running container serves:** it ignores the folders of a release it doesn't serve. Build refmap's classification JSON for it too.
4. **Switch the container** to the new image, with the same settings ([The API's Container](#the-apis-container)), and check its log.
5. **Check each service's example on each release** ([Each Release, Through the API](#each-release-through-the-api)), then the site ([Checking It Works](#checking-it-works)).

## Checking It Works

After either way, against the site's address:

- [ ] `/` shows the home page, with the four services.
- [ ] Reloading a job's page, `/jobs/<id>`, shows the job, not the web server's 404.
- [ ] `/api/v1/health` returns `{"status":"ok"}` through the site.
- [ ] The footer shows the API's versions, not "unavailable". If it says "unavailable" while `/` works, check `API_UPSTREAM`. A service with more than one release lists them as one entry, the default marked, such as "PANTHER 19, PANTHER 20 (default)".
- [ ] A cSNP job, such as the form's example, runs to **Succeeded**.
- [ ] An ID mapping job, such as the form's example, runs to **Succeeded**, with six mappings.
- [ ] An HMM scoring job, such as the form's example, runs to **Succeeded**, with `PTHR18976:SF2`, **APOLIPOPROTEIN E**.
- [ ] A TreeGrafter job, such as the form's example, runs to **Succeeded**, with `PTHR18976:SF2` and **Graft node** `AN163` on 19, or `AN113` on 20.
- [ ] **Each release:** where the API serves more than one release of a service, its form offers them, with the default chosen. Run the ID mapping, HMM scoring and TreeGrafter examples again with each other release chosen. Each job page says "Results from PANTHER <release>.", and gives that release's results from the table in [Each Release, Through the API](#each-release-through-the-api): on 20, `U1GCA1` at `PTHR21058:SF3` and `U1GJ40` at `PTHR13401:SF3`, a **Bit score** of 482.9, and **Graft node** `AN113`. A site built before #109 (`4d5f87e`) offers no choice: its forms send no `panther`, so its jobs read the default.
- [ ] The page has no **Mock data** banner.

### Each Release, Through the API

Whatever the site's build, check each release the API serves against the API itself too, from the server's checkout of this repository, which has the forms' example, human APOE. This can run before the site is updated, and it checks a release the API doesn't serve, which the site never sends:

```bash
API=http://localhost:8000/api/v1
curl -s "$API/versions"
curl -s "$API/refmap/organisms?panther=19" | grep -o '"code":' | wc -l
curl -s "$API/refmap/organisms?panther=20" | grep -o '"code":' | wc -l
APOE=$(grep -v '^>' engine/tests/golden/hmmscore/example/apoe.fasta | tr -d '\n')
curl -s -H 'Content-Type: application/json' "$API/jobs" \
  -d '{"service":"refmap","input":{"organism":"ENDPU","ids":["U1G4Q5","U1GCA1","U1HRR6","U1GLV9","U1GJ40","U1HQ27"],"panther":"20"}}'
curl -s -H 'Content-Type: application/json' "$API/jobs" \
  -d "{\"service\":\"hmmscore\",\"input\":{\"sequence\":\"$APOE\",\"panther\":\"20\"}}"
curl -s -H 'Content-Type: application/json' "$API/jobs" \
  -d "{\"service\":\"treegrafter\",\"input\":{\"sequence\":\"$APOE\",\"panther\":\"20\"}}"
curl -s "$API/jobs/<the job's id>"
```

Submit each job again with `"panther":"19"`, and poll each until its `status` is `succeeded`. A graft takes about 40 s on the server.

- [ ] The versions report's `data` lists `csnp` 9, then 19 and 20 for each of `refmap`, `hmmscore` and `treegrafter`, with `"default": true` on each service's default release.
- [ ] Each job's `versions.data` names the release it read.
- [ ] Each release gives what its goldens give:

  | Check | PANTHER 19 | PANTHER 20 |
  | ----- | ---------- | ---------- |
  | refmap's organisms | 1,533 | 1,457 |
  | ID mapping, ENDPU's six IDs | `U1GCA1` at `PTHR21058:SF0`, and `U1GJ40` at the family `PTHR13401` | `U1GCA1` at `PTHR21058:SF3`, and `U1GJ40` at `PTHR13401:SF3`. The other four as on 19 |
  | HMM scoring, APOE | `PTHR18976:SF2`, **APOLIPOPROTEIN E**, at 439.0 bits | The same subfamily, at 482.9 bits |
  | TreeGrafter, APOE | `PTHR18976:SF2`, at `AN163`, with annotation release 2026-08-28 | The same subfamily, at `AN113`, with 2026-12-15 |

- [ ] A release the API doesn't serve, such as `"21"`, gets a `422` on `panther` naming the releases it does.

## Changing Things Later

- **A new Node or nginx version:** a pull request that changes the pinned digest in `frontend/Dockerfile`. Dependabot doesn't update it.
- **The API moves to another container name or network:** restart `panther-web` with the new `API_UPSTREAM` and network. No rebuild needed.
- **The site moves under a path:** rebuild with `--build-arg BASE_PATH=/<path>/`, and serve it there, as above.
