# Khoya Paisa (खोया पैसा, "lost money")

**Turn old family share papers into a claim you can sign.**

Built for the Sarvam Year-End Hackathon 2026, track: Save More Money.

This part holds the server: it reads papers with Sarvam Document AI, listens with Saaras, finds leads with Sarvam 105B, checks names and numbers with plain tested rules, and writes the official claim drafts. The website comes next.

**AI reads, rules decide, people confirm.**

```bash
python -m venv backend/.venv
backend/.venv/Scripts/python -m pip install -r backend/requirements.txt -r backend/requirements-dev.txt   # Mac or Linux: backend/.venv/bin/python
cd backend && .venv/Scripts/python -m pytest -q      # no key needed
```

Set `SARVAM_API_KEY`, then run `python tools/check_sarvam.py` to call each Sarvam service once.

This is not legal advice. A qualified professional has not reviewed the rules yet. Everything in `samples/` is invented.
