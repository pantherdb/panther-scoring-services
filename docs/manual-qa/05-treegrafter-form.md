# 05: TreeGrafter Form

Checks the TreeGrafter form: the example, the checks it makes before sending, and the results page with mock data; then, against the real API with the engine's TreeGrafter fixture, that the example is grafted and its real graft shown with its links. The first four test cases use mock data, TC 5.4 the choice of PANTHER release; the last two use the real API: TC 5.5 grafts the example, and TC 5.6 leaves the form while a job starts. About 25 minutes.

## Before You Start

You need Node `^22.22.2` or `>=24.15.0`, and for TC 5.5 and TC 5.6, Docker (with compose) and uv. Ports 8000 and 5173 must be free.

For TC 5.1 to TC 5.4, start the website with mock data:

```sh
cd frontend
npm ci
npm run dev
```

Then open `http://localhost:5173` in a browser.

**With mock data, every sequence gets the same made-up graft,** `PTHR00000:SF1` at node `AN1`, graft point `PTN000000001`, protein class `PC00000` and GO terms `GO:0000001` and `GO:0000002`. None of them is real, so their links lead to pantherdb.org and AmiGO pages that don't exist. Every page says so in a dark **Mock data** banner at the top.

## TC 5.1 Open the Form and Use the Example

- [ ] The home page has a **TreeGrafter** section, with a **Graft a protein sequence** button. No section on the home page, and no tab in the header, is marked **Coming soon** or **Soon**.
- [ ] Click **Graft a protein sequence**. The address changes to `/treegrafter`, the page is headed **TreeGrafter**, and the **TreeGrafter** tab is underlined as the current page.
- [ ] The **Protein sequence** box is empty, and the **Graft sequence** button can be clicked.
- [ ] Click **Use an example**. The box fills with human APOE: ten lines, the first `MKVLWAALLVTFLAGCQAKVEQAVETEPEPELRQQ`, each 35 letters long but the last, `NH`, as on the HMM scoring form.
- [ ] Go home, and click the **TreeGrafter** tab in the header. The form opens again, empty.

**Pass / Fail:**
**Notes:**

## TC 5.2 Mistakes Show Before Sending

- [ ] Click **Graft sequence** with the box empty. The box turns red, and the message under it says the sequence has no residues. The address stays `/treegrafter`.
- [ ] Replace the text with `MKV~L`, and click **Graft sequence**. The message says which characters a sequence may hold: the letters A to Z, and `.`, `_` and `*`. It doesn't repeat `MKV~L`. Try `MKV-L` and `MKV1L`: the same message. (HMM scoring takes `~`; TreeGrafter doesn't.)
- [ ] Replace the text with `>one`, `MKV`, `>two`, `MKV`, each on its own line. The message says to submit one protein.
- [ ] Type a letter in the box. The red and the message go.
- [ ] Replace the text with `mkv.l_*`, and click **Graft sequence**. No message shows, and a job page opens: lower case, `.`, `_` and `*` are accepted.
- [ ] No message shows a port number, a file path or a command.

**Pass / Fail:**
**Notes:**

## TC 5.3 Graft the Example (Mock Data)

- [ ] Open `http://localhost:5173/treegrafter`, click **Use an example**, then **Graft sequence**. The button shows a spinner for a moment.
- [ ] The address changes to `/jobs/` followed by a long id, the page is headed **TreeGrafter**, and the **TreeGrafter** tab is marked as current.
- [ ] The status shows **Queued**, then **Running**, then **Succeeded**, without a reload.
- [ ] Above the result it says **Results from PANTHER 20.**
- [ ] The page shows **PANTHER ID** `PTHR00000:SF1`, **Graft node** `AN1`, **Graft point** `PTN000000001`, **Protein class** `PC00000`, **GO terms** `GO:0000001` then `GO:0000002`, **E-value** `5.7e-47`, **Bit score** `172.6` and **Annotations** naming the PAINT release of `2026-08-28`, written exactly so.
- [ ] Click `PTHR00000:SF1`. pantherdb.org's family page opens in a new tab, its address ending `clsAccession=PTHR00000%3ASF1`; this page stays open in the first tab.
- [ ] Click `PC00000`. pantherdb.org's category page opens in a new tab, its address ending `categoryAcc=PC00000`.
- [ ] Click `GO:0000001`. AmiGO's term page opens in a new tab, its address ending `GO%3A0000001`.
- [ ] With a screen reader, each of those links is named as opening in a new tab.
- [ ] **Versions used** lists the API, the engine and the four tools, matching the footer, and **treegrafter data** as **PANTHER 20**.
- [ ] Click **New TreeGrafter search**. The form opens, empty.
- [ ] Press the browser's Back button, and click **Edit and resubmit**. The form opens with a note that it was filled in from your earlier job, and the box holds the example as it was.
- [ ] On a phone, or with the browser window narrowed to phone width, the form and the results page don't scroll sideways.

**Pass / Fail:**
**Notes:**

## TC 5.4 Choose the PANTHER Release (Mock Data)

- [ ] Open `http://localhost:5173/treegrafter`. Under **Use an example**, **PANTHER release** offers **PANTHER 20 (default)**, then **PANTHER 19**, and 20 is chosen. The footer lists **treegrafter data** as **PANTHER 19, PANTHER 20 (default)**.
- [ ] Using only the keyboard, Tab to the release choice and press the left and right arrows. The choice moves between the two releases.
- [ ] Choose **PANTHER 19**, click **Use an example**, then **Graft sequence**. The job page says **Results from PANTHER 19.** above the result, and **Versions used** lists **treegrafter data** as **PANTHER 19**.
- [ ] Click **Edit and resubmit**. The form opens with **PANTHER 19** chosen and the example in the box.
- [ ] Click the **TreeGrafter** tab. The form opens empty, with **PANTHER 20 (default)** chosen.

**Pass / Fail:**
**Notes:**

## Against the Real API

Stop the mock website with Ctrl+C. If `.data/treegrafter/19/` isn't there yet, install the engine's TreeGrafter fixture, from `engine/`:

```sh
uv run panther-engine treegrafter data install-fixture --panther 19 --data-dir ../.data
```

The fixture holds three families, APOE's among them, so only they graft: any other protein gets no hit. Then, from the repository root, start the API:

```sh
docker compose up --build api
```

Leave it running. It's ready when `http://localhost:8000/api/v1/health` shows `{"status":"ok"}`. In a second terminal, start the website against it:

```sh
cd frontend
npm run dev:api
```

## TC 5.5 Graft the Example (Real API)

- [ ] Open `http://localhost:5173/treegrafter`. There is no **Mock data** banner at the top of the page.
- [ ] If the form offers a choice of **PANTHER release**, choose **PANTHER 19**: the data fetched above is release 19's.
- [ ] Click **Use an example**, then **Graft sequence**. A job page opens, and its status reaches **Succeeded** within about a minute; the first job takes longest. It says **Results from PANTHER 19.**
- [ ] The page shows **PANTHER ID** `PTHR18976:SF2`, **Graft node** `AN163`, **Graft point** `PTN002498710`, **Protein class** `PC00052`, **E-value** `5.7e-47` and **Bit score** `172.6`.
- [ ] **GO terms** lists 12 terms, starting `GO:0005543` and `GO:0008203`, each a link. Click one: AmiGO's page for that term opens in a new tab.
- [ ] Click `PC00052`. pantherdb.org's page for the protein class opens in a new tab.
- [ ] **Annotations** names the PAINT release of `2026-08-28`.
- [ ] **Versions used** lists **treegrafter data** as **PANTHER 19**, and `hmmsearch` as `3.4` and `epa-ng` as `0.3.8`.
- [ ] Click **Edit and resubmit**, replace the text with `MKV~L`, and click **Graft sequence**. The form's own message about the characters shows, as in TC 5.2, and no job starts.
- [ ] No message shows an error code, a port number, a file path or a command.

**Pass / Fail:**
**Notes:**

## TC 5.6 Leave the Form While the Job Starts

A job that's starting opens its page only if you're still on the form. Slowing the connection gives you time to leave first.

- [ ] Open `http://localhost:5173/treegrafter`. Open the browser's developer tools, and on the **Network** tab set the throttling to **3G**.
- [ ] Click **Use an example**, then **Graft sequence**, and straight away click the **HMM scoring** tab. The page goes to the HMM scoring form, at `/hmmscore`.
- [ ] Wait half a minute. The page stays on the HMM scoring form: no job page opens.
- [ ] Set the throttling back to **No throttling**, go back to `/treegrafter`, click **Use an example**, then **Graft sequence**, and don't click anything else. A job page opens.

**Pass / Fail:**
**Notes:**

## When You're Done

Stop the website with Ctrl+C, then stop the API with Ctrl+C and remove it with `docker compose down` from the repository root.
