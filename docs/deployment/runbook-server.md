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

The API reads each service's data from the folder `PANTHER_DATA_DIR` names, mounted read-only into its container: the cSNP data under `csnp/`; for ID mapping, the refmap data under `refmap/19/`, PANTHER 19's generic mapping release; for HMM scoring, PANTHER 19's HMM library under `hmmscore/19/` ([below](#the-hmm-library)); and for TreeGrafter, PANTHER 19's TreeGrafter library and a PAINT annotation release under `treegrafter/19/` ([below](#the-treegrafter-data)). Until the refmap data is there, every `refmap` job fails with the generic error, and the API's log says at startup which files are missing (`refmap jobs for PANTHER 19 will fail until the refmap data is in place: …`); everything else works.

Fetch it into the same folder once, before or with the deploy that wires `refmap` in. The server's outbound HTTPS goes through a TLS-inspecting proxy whose CA the container doesn't trust: the CA secret is used only while the image builds, and leaves nothing in it. So download the release on the host, which trusts the CA, then hand the local copies to the engine's CLI in the API image, as the user who owns the data folder. From a new, empty folder:

```bash
curl -fO https://data.pantherdb.org/ftp/generic_mapping/archive/2024-06-20/panther_classifications.tar.gz
curl -fO https://data.pantherdb.org/ftp/generic_mapping/archive/2024-06-20/stats
docker run --rm --user "$(id -u):$(id -g)" -v <the data folder>:/fetch -v "$PWD:/release:ro" <the API image> \
  panther-engine refmap data fetch --data-dir /fetch \
  --tarball /release/panther_classifications.tar.gz --stats /release/stats
```

It checks each copy's size and sha256 against the pinned manifest, then every file it writes, and writes nothing under `refmap/19/` unless every file matches. Run again, it writes nothing and only checks the files. The downloaded copies can be deleted afterwards. On a host whose container can reach `data.pantherdb.org` directly, leave out the second `-v`, `--tarball` and `--stats`, and it downloads the release itself. The API reads the data when a job runs, so it needs no restart, though its startup line keeps saying the data is missing until the next one. The data changes only with a new manifest in the engine; [api.md, The refmap Data](../testing/api.md#the-refmap-data) has the details.

`GET /refmap/organisms/{code}/classification` sends each organism's classification as a gzipped JSON file built from those files, `refmap/19/classification_json/<code>.json.gz`, 176 MB in all. Build it on the server, in the API image as `fetch` runs, or on any machine with the same release, such as the HPC system, and copy it.

**On the server,** as the user who owns the data folder. No copy is needed: the build writes each file beside its target and renames it into place, so the API never sends a half-written one:

```bash
docker run --rm --user "$(id -u):$(id -g)" -v <the data folder>:/fetch <the API image> \
  panther-engine refmap data build-json --data-dir /fetch
```

**Elsewhere,** such as the HPC system, with the engine installed there:

```bash
panther-engine refmap data build-json --data-dir <the data folder>
```

Then copy `classification_json/` into the server's `refmap/19/` so that no file is ever half-written where the API reads it: `rsync --delay-updates` writes each file beside its target and renames them into place only once every one has arrived, so a request during the copy gets the old file or the new one, never a truncated one. `-p` with `--chmod` sets every file's mode, new or replaced, so the API's user can read them whatever the receiving account's umask; without `-p`, rsync leaves a replaced file's mode as it was and masks a new one's, and a file the API can't read answers the generic error though the startup check, which only looks for each file, reports nothing missing:

```bash
rsync -rtp --delay-updates --chmod=D755,F644 <the data folder>/refmap/19/classification_json/ \
  <server>:<the server's data folder>/refmap/19/classification_json/
```

Don't use `cp` or `scp` into the live folder: they write the server's copy in place. The build takes about a minute, and the same release gives the same bytes. Until the files are there, that endpoint answers the generic error, and the API's startup log says how many are missing (`refmap classifications for PANTHER 19 will fail until the classification JSON is built …`). Build them again whenever the refmap data changes.

### The HMM Library

HMM scoring reads PANTHER 19's HMM library, `PANTHER19.0_hmmscoring.tgz` on `data.pantherdb.org`, a tarball of 18.5 GB that unpacks to 67 GB under `hmmscore/19/`: the README, `globals/` (`names.tab` and the four pressed `binHmm` files) and a model file for each of the 143,693 families and subfamilies under `books/`. Until it's there, every `hmmscore` job fails with the generic error, and the API's log says at startup what's missing (`hmmscore jobs will fail until the hmmscore data is in place: …`); everything else works.

Fetch it once, before or with the deploy that wires `hmmscore` in, as the refmap data is: download the tarball on the host, which trusts the proxy's CA, then hand the local copy to the engine's CLI in the API image, as the user who owns the data folder. From a new, empty folder with room for the tarball:

```bash
curl -fO -C - https://data.pantherdb.org/ftp/hmm_scoring/19.0/PANTHER19.0_hmmscoring.tgz
docker run --rm --user "$(id -u):$(id -g)" -v <the data folder>:/fetch -v "$PWD:/release:ro" <the API image> \
  panther-engine hmmscore data fetch --data-dir /fetch --tarball /release/PANTHER19.0_hmmscoring.tgz
```

`-C -` resumes a download that stopped. `fetch` checks the tarball's size and sha256 against release 19's pin in the engine (`hmmscore/pins/19.json`), keeps only what scoring reads, and checks every file it writes, in a temporary folder inside the data folder, before moving any into place: the data folder needs room for the library while it's written, and the user `fetch` runs as must be able to write to the data folder itself, not only `hmmscore/`. On the server, the data folder belonged to root, and `fetch` stopped with `Permission denied` until `chown` gave its top level to that user ([2026-11-20-server.md](2026-11-20-server.md)). It writes nothing under `hmmscore/19/` unless every file matches, and run again, it only checks the files. `panther-engine hmmscore data verify --data-dir /fetch`, in the same `docker run`, checks a folder already in place. The tarball can be deleted afterwards. The API reads the library when a job runs, so it needs no restart, though its startup line keeps saying the data is missing until the next one. [engine.md, The hmmscore Full Library](../testing/engine.md#the-hmmscore-full-library) has the details.

### The TreeGrafter Data

TreeGrafter reads PANTHER 19's TreeGrafter library, `PANTHER19.0_data_trees_hmms_only.tar.gz` on `data.pantherdb.org`, 3.07 GB, and one PAINT annotation release, about 24 MB, under `treegrafter/19/`: about 4.4 GB for the library and 320 MB per prepared release. Until they're there, every `treegrafter` job fails with the generic error, and the API's log says at startup what's missing (`treegrafter jobs will fail until the treegrafter data is in place: …`); everything else works.

Fetch them once, before or with the deploy that wires `treegrafter` in, with the engine's CLI in the API image, as the user who owns the data folder:

```bash
docker run --rm --user "$(id -u):$(id -g)" -v <the data folder>:/fetch <the API image> \
  panther-engine treegrafter data fetch --data-dir /fetch
```

`fetch` downloads the library and the current annotation release, checks both against release 19's pins in the engine (`treegrafter/pins/19.json`), prepares the release and makes it active. Preparing a release takes about 1.4 GB of memory.

On our server, the container can't download through the proxy, so download the library and the release on the host, as for the HMM library, and hand `fetch` the local copies. From a new, empty folder with room for the 3.07 GB tarball:

```bash
curl -fO -C - https://data.pantherdb.org/ftp/downloads/TreeGrafter/PANTHER19.0_data_trees_hmms_only.tar.gz
curl -fO https://data.pantherdb.org/ftp/downloads/paint/19.0/2026-08-28/PAINT_TreeGrafter_Annotations_TOTAL.txt.gz
docker run --rm --user "$(id -u):$(id -g)" -v <the data folder>:/fetch -v "$PWD:/release:ro" <the API image> \
  panther-engine treegrafter data fetch --data-dir /fetch \
  --library /release/PANTHER19.0_data_trees_hmms_only.tar.gz \
  --annotations 2026-08-28 --annotation-file /release/PAINT_TreeGrafter_Annotations_TOTAL.txt.gz
```

`--annotations` names the pinned release to make active, here 2026-08-28; release 19's pin file, `treegrafter/pins/19.json`, lists the pinned releases. On the server, this took 1 min 47 s ([2026-12-07-server.md](2026-12-07-server.md#manual-steps)). The downloaded copies can be deleted afterwards. `panther-engine treegrafter data verify --data-dir /fetch` checks a folder already in place. [engine.md, The treegrafter Data](../testing/engine.md#the-treegrafter-data) has the details, and how to move to a newer annotation release.

### The API's Settings

`PANTHER_API_RESULTS_BUDGET_MIB` caps the memory the finished jobs' results may take; set it to suit the server ([api.md, Settings](../testing/api.md#settings)).

The five `hmmscore` settings bound what an HMM search may take: `PANTHER_API_HMMSCORE_MAX_RESIDUES` (10,000), `PANTHER_API_HMMSCORE_TIME_LIMIT_SECONDS` (720, at 10,000 residues), `PANTHER_API_HMMSCORE_MIN_TIME_LIMIT_SECONDS` (120, for the shortest sequence), `PANTHER_API_HMMSCORE_MAX_RUNNING` (1) and `PANTHER_API_HMMSCORE_CPU` (0). Their defaults were starting points, with times from a workstation. On 2026-11-20, a short and a long query timed on the server with the full library kept all five ([2026-11-20-server.md](2026-11-20-server.md), #68). Time them again after a change to the server or the library, and set the server's values from them; a lower residue limit goes into [divergence 11](../parity/divergences.md), and other time limits into divergence 14. [api.md, Settings](../testing/api.md#settings) says what each does.

The five `treegrafter` settings do the same for a graft: `PANTHER_API_TREEGRAFTER_MAX_RESIDUES` (10,000, divergence 16), `PANTHER_API_TREEGRAFTER_TIME_LIMIT_SECONDS` (720, at 10,000 residues), `PANTHER_API_TREEGRAFTER_MIN_TIME_LIMIT_SECONDS` (300, for the shortest sequence; divergence 17), `PANTHER_API_TREEGRAFTER_MAX_RUNNING` (1), and `PANTHER_API_HMM_LIBRARY_MAX_RUNNING` (1), the cap hmmscore and treegrafter jobs share, since each reads a PANTHER HMM library and a graft adds EPA-ng. With it at 1, an HMM search and a graft never run at once. On 2026-12-03, five grafts timed on the server with the full library kept all five ([2026-12-07-server.md](2026-12-07-server.md#the-settings), #94). Time them again after a change to the server or the library, and set the server's values from them; a change goes into the divergences named.

### The API's Container

Start the API's container with an init process: `--init` on its `docker run`, as compose's `init: true` does for the `api` service. When a worker process dies, however it dies, the kernel kills the tool it was running (`hmmscan`, `hmmsearch`, `blastp` or `epa-ng`), so no search or graft runs on without its time limit: the engine starts each search tool with `PR_SET_PDEATHSIG` (`wire-hmmscore`, design.md, decision 9). The killed tool is left to the container's first process to reap. Without an init, that's the API, which doesn't, so each such tool stays a zombie until the container restarts: harmless, but it shouldn't build up.

**Rolling the API back:** run the previous image, as for the `web` container. But once the PANTHER website names the release in its calls (`panther`, `add-panther-20`), never roll back to an API image from before that change: it refuses the field, so every call from the website gets a `422`. The dated deployment record of the change names the oldest image that's safe to roll back to. The frontend works with any API image from that one on.

## Checking It Works

After either way, against the site's address:

- [ ] `/` shows the home page, with the four services.
- [ ] Reloading a job's page, `/jobs/<id>`, shows the job, not the web server's 404.
- [ ] `/api/v1/health` returns `{"status":"ok"}` through the site.
- [ ] The footer shows the API's versions, not "unavailable". If it says "unavailable" while `/` works, check `API_UPSTREAM`.
- [ ] A cSNP job, such as the form's example, runs to **Succeeded**.
- [ ] An ID mapping job, such as the form's example, runs to **Succeeded**, with six mappings.
- [ ] An HMM scoring job, such as the form's example, runs to **Succeeded**, with `PTHR18976:SF2`, **APOLIPOPROTEIN E**.
- [ ] A TreeGrafter job, such as the form's example, runs to **Succeeded**, with `PTHR18976:SF2` and **Graft node** `AN163`.
- [ ] The page has no **Mock data** banner.

## Changing Things Later

- **A new Node or nginx version:** a pull request that changes the pinned digest in `frontend/Dockerfile`. Dependabot doesn't update it.
- **The API moves to another container name or network:** restart `panther-web` with the new `API_UPSTREAM` and network. No rebuild needed.
- **The site moves under a path:** rebuild with `--build-arg BASE_PATH=/<path>/`, and serve it there, as above.
