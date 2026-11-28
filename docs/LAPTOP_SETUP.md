# Running Bima Sahayak on your own laptop

Written for someone who has never used a terminal. If a step does not look like
what you see on screen, skip to **Troubleshooting** at the end — the five most
likely problems are there, with the fix for each.

**You need:** a Windows or Mac laptop, about 500 MB of free disk space (1.5 GB
with the optional trained models), and fifteen minutes. **You do not need:** a
GPU, an internet connection at demo time, any API key, or a Hugging Face
account.

---

## 1. Install Python

Python is the language the engine is written in. The demo needs **version 3.11
or newer**.

### Windows

1. Go to <https://www.python.org/downloads/>
2. Click the big yellow **Download Python** button
3. Open the file you just downloaded
4. **Tick the box that says "Add python.exe to PATH"** at the bottom of the
   first screen. This is the single most common thing to get wrong — without
   it, every later step fails with "python is not recognized".
5. Click **Install Now**, then **Close**

### Mac

1. Go to <https://www.python.org/downloads/>
2. Click **Download Python**, open the file, and click through the installer

---

## 2. Open a terminal

A terminal is a window where you type commands instead of clicking.

- **Windows:** press the Windows key, type `powershell`, press Enter.
- **Mac:** press Cmd+Space, type `terminal`, press Enter.

A window opens with a blinking cursor. Everything below is typed there, one
line at a time, pressing Enter after each.

Check Python arrived:

```
python --version
```

You should see `Python 3.11.something` or higher. If you see an error, go to
**Troubleshooting 1**.

---

## 3. Unzip the project

1. Find `bima-laptop.zip` (wherever you saved it)
2. Right-click it → **Extract All** (Windows) or double-click it (Mac)
3. Note where it ended up. Say it is in your Downloads folder.

Now tell the terminal to go there. Type `cd `, then **drag the unzipped folder
onto the terminal window** — it fills in the path for you — then press Enter:

```
cd C:\Users\yourname\Downloads\bima-sahayak
```

Check you are in the right place:

```
dir          (Windows)
ls           (Mac)
```

You should see `prototype`, `src`, `scripts`, `requirements-demo.txt`.

---

## 4. Install the one thing the demo needs

```
pip install -r requirements-demo.txt
```

This downloads two small packages: `pydantic`, which the engine needs, and
`uharfbuzz`, which prints the rupee sign and Hindi in the appeal letter's PDF
(without it the PDF falls back to a built-in font and the Word file is the one
to send). It takes a few seconds. You need internet **for this step only** —
never again (unless you also do the optional step 6b).

**Optional extras**, each for one thing the demo otherwise does without:

```
pip install pymupdf==1.28.2               # reading an uploaded PDF (policy wording, ULIP illustration)
pip install rapidocr-onnxruntime==1.4.4   # reading a PHOTO of a hospital bill offline
```

Without `pymupdf` you paste text instead of uploading a PDF; without the OCR
reader, "My claim" asks for typed lines or a PDF with selectable text when a
photo is uploaded offline. The worked examples in the demo script use neither.

---

## 5. Check everything is ready

```
python scripts/doctor.py
```

This prints a list with `[  ok  ]`, `[ note ]` or `[ FAIL ]` beside each item.

- **`ok`** — fine.
- **`note`** — optional, and the demo works without it. Missing API keys and
  missing trained models are both notes, not problems.
- **`FAIL`** — must be fixed. The line underneath tells you how.

The lines to look for are:

```
[  ok  ] data the screens read                 all 17 present
[  ok  ] the engine computes the demo claim    The room upgrade: Rs 261,000 billed -> Rs 148,275 payable
```

The first means every screen has its data (a missing file is a note naming
the screen that needs it); the second means the engine works. If you see both,
the demo will run.

---

## 6. Run it

```
python prototype/app.py
```

Your browser opens at <http://127.0.0.1:8000>. If it does not, open a browser
and type that address yourself.

**To stop it:** click the terminal window and press **Ctrl+C**.

That is the whole demo. It works with the wifi switched off.

---

## 6b. Optional: download the trained models (once, with internet)

Three screens use trained models: the appeal screen's **model estimates** (the
win chance and the entailment reading) and the **precedent search**. Without
them those panels say the model is not on this machine; every rupee figure,
and every other screen, is unchanged.

The models (442 MB) are on the project's **private GitHub** release, so the
download needs a **GitHub login** with read access to the repository. Nothing
is downloaded from Hugging Face, so no Hugging Face login or `HF_TOKEN` is
needed on the laptop (`HF_TOKEN` is only for publishing the award corpus).

1. Install the model packages (about 1 GB, CPU only):

   ```
   pip install -r requirements-demo-models.txt
   pip install torch --index-url https://download.pytorch.org/whl/cpu
   ```

   Use that second line exactly: a plain `pip install torch` pulls the 2.5 GB
   GPU build.

2. Log in to GitHub once, either way:
   - install the GitHub CLI (<https://cli.github.com/>) and run `gh auth login`
     (choose GitHub.com, HTTPS, log in with a browser); or
   - set a token with read access for this terminal only:
     `$env:GITHUB_TOKEN="..."` (Windows PowerShell) or
     `export GITHUB_TOKEN=...` (Mac). Do not put it in a file you share.

   If `git clone` of the repository already works on this laptop, Git's
   credential manager holds a token and this step is already done.

3. Download and check them:

   ```
   python scripts/fetch_models.py
   ```

   Every file is checked against the hashes committed in
   `data/manifests/models_manifest.json`; a file that does not match is
   deleted, never loaded. At the end it writes `models/MANIFEST.json`, which is
   what the app looks for.

**No internet, or the download is blocked?** Copy the `models/` folder from the
USB stick into the project folder, then run
`python scripts/fetch_models.py --verify-only`. Run `python scripts/doctor.py`
again: the models line now says `trained models loaded`.

---

## 7. Optional: turn on the live explanations and voice

The demo works completely without this. With keys, written explanations come
from a language model instead of templates, and the voice button records speech
instead of showing a text box.

1. In the project folder, find the file `.env.example`
2. Copy it and name the copy `.env` (just `.env`, no other extension)
3. Open `.env` in Notepad or TextEdit and paste your keys after the `=` signs:

```
ANTHROPIC_API_KEY=your-key-here
SARVAM_API_KEY=your-key-here
OPENROUTER_API_KEY=your-key-here
BIMA_SPEND_LEDGER=C:/Users/you/bima-laptop/results/spend.jsonl
BIMA_MODE=online
```

What each one turns on:

| Line | Turns on | Without it |
|---|---|---|
| `ANTHROPIC_API_KEY` | model-phrased replies on **Find a policy** and **Ask**, and model-drafted appeal letters (the fact lock still checks every figure) | templates, which is how the demo is rehearsed |
| `SARVAM_API_KEY` | **Speak** and **Listen** (voice, English and Hindi) | the text box |
| `OPENROUTER_API_KEY` | reading a **photo** or scanned PDF of a bill on **My claim** with Gemini 2.5 Flash-Lite. The photo then leaves this laptop, and the screen says so; tick "Keep a photo or scan on this computer" to stop that | the offline OCR reader, if installed (step 4) |
| `BIMA_SPEND_LEDGER` | **required by all three above.** Every paid call is written to this file before it is sent, and refused without it | every paid call falls back to its offline path |

4. Save, and restart the demo (Ctrl+C, then `python prototype/app.py` again)

**Never share the `.env` file or put it on GitHub.** It is already excluded from
the project's version control for that reason.

Set `BIMA_MODE=offline` to go back to templates without deleting your keys —
which is what you should do before presenting, so a bad wifi connection cannot
interrupt you.

**Voice** needs `SARVAM_API_KEY`, `BIMA_MODE=online` and the spend ledger, not
the Anthropic key. Use the real path for `BIMA_SPEND_LEDGER`, to a file inside
the project folder; it is created on the first call. `python scripts/doctor.py`
says `spend ledger set` when it is right, and warns when keys are set without
it. On **Ask about a policy**, **Speak** records up to 25 seconds and
**Listen** reads an answer aloud. The browser asks for the microphone the
first time. Open the demo at `http://127.0.0.1:8000` (as the server prints it),
because browsers only allow the microphone on this machine's own address or
https. Cost (Sarvam prices on 26 Nov 2026,
before GST): speech to text Rs 0.49 per minute of audio, so a 5-second question
costs about 4 paise; read-aloud Rs 2 per 1,000 characters, so a 200-character
answer costs about 40 paise.

---

## 8. Editing the user interface

This section is for whoever redesigns the screens. **You do not need any of it
to run the demo** — the built interface is already included.

You need **Node.js** (a separate thing from Python): <https://nodejs.org/>,
download the **LTS** version.

```
cd web
npm install
npm run dev:fixtures
```

`dev:fixtures` runs the interface against **recorded responses** with no Python
running. Everything renders with real numbers, so you can redesign freely
without the backend.

To work against the real engine instead, run `python prototype/app.py` in one
terminal and `npm run dev` in another.

When you are finished:

```
npm run build
```

That rebuilds `web/dist`, which the Python server serves. Commit the result.

**Read `web/UI_BRIEF.md` first.** It lists what you may change freely and the
few rules that must survive a redesign.

---

## Troubleshooting

### 1. "python is not recognized" / "command not found"

Python is installed but the terminal cannot find it.

- **Windows:** you missed the "Add python.exe to PATH" tick box. Re-run the
  installer, choose **Modify**, and tick it. Then **close and reopen the
  terminal** — it only reads PATH when it starts.
- **Mac:** try `python3 --version` instead, and use `python3` everywhere below.

### 2. "No module named pydantic"

Step 4 did not finish. Run it again and read the output:

```
pip install -r requirements-demo.txt
```

If `pip` is also not recognised, use `python -m pip install -r requirements-demo.txt`.

### 3. "Address already in use" / the page does not load

Something else is using port 8000. Start on a different one:

```
python prototype/app.py 8080
```

then open <http://127.0.0.1:8080>.

### 4. The browser shows "This site can't be reached"

The server is not running. Check the terminal — if it shows an error, or you
pressed Ctrl+C, start it again with `python prototype/app.py`. The terminal must
stay open the whole time the demo is running.

### 5. The page loads but says "Cannot reach the backend"

The interface loaded from a file instead of from the server. Make sure the
address bar says `127.0.0.1:8000` and not something starting `file://`.

---

## Measured on the development machine

The owner's laptop was not available to measure, so these are from the lab PC
(Windows 11, Python 3.11.16) and are stated as such rather than predicted.

| | |
|---|---|
| Cold start to first response | about 2 seconds |
| Memory, engine and gate only | about 300 MB |
| `/api/adjudicate`, 17-line bill | under 100 ms |
| Built frontend | 314 kB (90 kB gzipped), 28 Nov |
| Install size, `requirements-demo.txt` | about 18 MB (15 MB, plus 3.4 MB for uharfbuzz since 27 Nov: the letter PDF with ₹ and Hindi) |
| `bima-laptop.zip` contents | about 8 MB compressed, 432 files (the A8 part 2 build of 28 Nov; the data every screen reads, no models). Checked by a clean unpack into a fresh venv with only `requirements-demo.txt`: the doctor says "The demo will run", `scripts/verify_bundle.py` passes, and every recorded endpoint answers (`tests/test_demo_minimal_install.py`) |

The trained models (step 6b) add 442 MB on disk; the RAM they take while a
model panel is open was not measured. The claim screen — the main demo — does
not load them at all.
