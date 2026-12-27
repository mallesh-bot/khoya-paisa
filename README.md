# Khoya Paisa (खोया पैसा, "lost money")

**Turn old family share papers into a claim you can sign.**

Many Indian families hold paper share certificates from decades ago. The money can often be claimed, but the papers don't agree: "K. Venkat Rao" on the certificate, "Kondapalli Venkata Rao" on the death certificate. Khoya Paisa finds what doesn't match, shows the rule and the fix, and prepares the official papers.

Built for the Sarvam Year-End Hackathon 2026, track: Save More Money.

## Try it in 10 seconds

Open **https://khoya-paisa.onrender.com** and press **See one family's papers**. Every visitor gets a private copy of a fictional family with three problems to fix. No sign-up and no API key needed. After a quiet spell the free server takes about a minute to wake up.

## How it works

1. **Photos.** Document AI reads each paper. The family checks the result against the photo, and anything unclear is asked line by line. A grandparent can also answer five questions by speaking in their own language, and company names, places and years become leads.
2. **Questions.** One at a time, mostly yes or no, and read aloud. The app skips what the photo already answers, and stops early when a professional is needed.
3. **Fix.** Plain, tested rules compare the papers. Each problem comes with the proof, the fix, and the rule behind it.
4. **Sign.** Editable Word drafts in SEBI's own wording, for a professional to review.

There is also a quick value estimate that runs on the family's own device. We link to NSE and BSE but don't copy their prices, because NSE's terms don't allow it.

**AI reads, rules decide, people confirm.** No AI output can reach a legal form until a person has confirmed it, and no AI decides whether names match.

## Sarvam products, and what breaks without each

| Product | Job | Without it |
|---|---|---|
| Document AI (`doc_ai.extract`) | Reads certificates and IDs, with a position for every value | People type everything, and the match board has nothing to mark |
| Saaras (`saaras:v4`) | Turns a grandparent's speech into text in 11 languages | The memory interview becomes a form |
| Sarvam 105B (`sarvam-105b`) | Finds leads in the transcript. Code drops any lead whose quote isn't there | Leads must be spotted by hand |
| Bulbul (`bulbul:v4-flash`) | Reads questions and explanations aloud, from recordings in 11 languages | People who can't read easily are left out |
| Transliterate | Puts Indian-script names in English letters, so they can be compared | Mixed-script papers can't be matched |

The app still works when Sarvam is unreachable: people type the details instead.

## Run it

You need Python 3.12 or newer and Node 22 or newer.

```bash
python -m venv backend/.venv
backend/.venv/Scripts/python -m pip install -r backend/requirements.txt -r backend/requirements-dev.txt   # Mac or Linux: backend/.venv/bin/python
npm --prefix frontend ci
npm --prefix frontend run build
backend/.venv/Scripts/python -m uvicorn app.main:app --app-dir backend --port 8000
```

Open http://localhost:8000. For automatic reading and speech, set `SARVAM_API_KEY` first. See `.env.example` for the other settings.

```bash
cd backend && .venv/Scripts/python -m pytest -q    # server tests, no key needed
npm --prefix frontend test                         # value check tests
python tools/check_sarvam.py                       # calls each Sarvam service once
python tools/translate_texts.py                    # translates new or changed texts with Sarvam 105B
python tools/make_audio.py                         # records new or changed spoken texts with Bulbul
docker build -t khoya-paisa .                      # one container for the app and the API
python tools/check_site.py http://localhost:8000   # one full visit to a running site, then deletes it
```

### Put it online for free

[Deploy on Render](https://render.com/deploy?repo=https://github.com/mallesh-bot/khoya-paisa), then paste your Sarvam key when it asks. Settings are in `render.yaml`. The free plan sleeps after 15 quiet minutes, and sleeping wipes open cases.

## What is tested

- **Name matching:** 32 pairs, checked in both directions, including people who only look alike.
- **Rules:** a passing and a failing case for each rule, plus 5,832 answer combinations.
- **Drafts:** compared word for word with approved samples.
- **Privacy:** deleting a case leaves no file or row, one family's key never opens another's case, and full Aadhaar numbers are never stored.

- **Live Sarvam services, 25 December 2026:** all 15 details right on two sample papers, spoken test sentences heard correctly in English, Hindi, Telugu and Tamil, and 48 of 48 leads found. These are clean samples and computer voices, so real papers and real voices will be harder.
- **Bad photos, 27 December 2026:** eight difficult photos of a sample certificate, made by computer (tilted, shadowed, dark, creased, faded, glare, sideways, far away), were read with every checked detail right. Very blurry photos are refused. Slightly soft ones are read, but every detail is marked "Please check".

**Not tested yet:** real old certificates and real elderly voices.

## Limits

- Paper shares of listed Indian companies, one owner. Disputes, lost certificates, minors, nominees and cases abroad are sent to a professional.
- The value is an estimate from a typed price. Only the company's registrar can confirm what a family owns.
- "Likely minor" is our prediction. The company's registrar decides.
- The rules come from SEBI's circular of 23 July 2026 and its Master Circular of 6 February 2026. **A qualified professional has not reviewed them yet.**
- The app speaks 11 languages. English and Hindi were written by hand; Sarvam 105B translated the other nine, and the app says so. All of them still need checking by native speakers.
- One server process only.

This is not legal advice. Everything in `samples/` is invented.
