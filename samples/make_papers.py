"""Draws the fictional sample papers and records where each detail sits.

Run only when a paper changes:  python samples/make_papers.py   (needs Microsoft Edge or Chrome, and Pillow)
"""
import html
import json
import math
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

HERE = Path(__file__).parent
BROWSER = next(p for p in (shutil.which("chrome"), r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
                           "/usr/bin/chromium", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome") if p and Path(p).exists())


def rosette(cx, cy, r, petals, colour, turns=9):
    paths = []
    for k in range(turns):
        inner = r * (0.45 + 0.055 * k)
        points = []
        for i in range(361):
            a = math.radians(i)
            rad = inner + (r - inner) * 0.5 * (1 + math.sin(petals * a + k * 0.7))
            points.append(f"{cx + rad * math.cos(a):.1f},{cy + rad * math.sin(a):.1f}")
        paths.append(f'<polyline points="{" ".join(points)}" fill="none" stroke="{colour}" stroke-width="0.7" opacity=".75"/>')
    return "".join(paths)


def border(w, h, colour, pad=34, band=46):
    """An engraved edge made of woven waves, like old share certificates."""
    lines = []
    for k in range(7):
        phase = k * math.pi / 3.5
        for along, fixed in ((w, pad + band / 2), (w, h - pad - band / 2)):
            pts = " ".join(f"{x},{fixed + math.sin(x / 13 + phase) * band * 0.42:.1f}" for x in range(pad, along - pad + 1, 4))
            lines.append(f'<polyline points="{pts}" fill="none" stroke="{colour}" stroke-width=".8"/>')
        for fixed in (pad + band / 2, w - pad - band / 2):
            pts = " ".join(f"{fixed + math.sin(y / 13 + phase) * band * 0.42:.1f},{y}" for y in range(pad, h - pad + 1, 4))
            lines.append(f'<polyline points="{pts}" fill="none" stroke="{colour}" stroke-width=".8"/>')
    corners = "".join(rosette(x, y, 62, 12, colour) for x in (pad + 23, w - pad - 23) for y in (pad + 23, h - pad - 23))
    frame = "".join(f'<rect x="{o}" y="{o}" width="{w - 2 * o}" height="{h - 2 * o}" fill="none" stroke="{colour}" stroke-width="{s}"/>' for o, s in ((pad - 8, 3), (pad + band + 6, 1.5)))
    return f'<svg class="edge" width="{w}" height="{h}">{frame}{"".join(lines)}{corners}</svg>'


def f(name, text, cls="typed"):
    return f'<span class="{cls}" data-field="{name}">{html.escape(text)}</span>'


STYLE = """
*{box-sizing:border-box;margin:0}body{width:%(w)dpx;height:%(h)dpx;position:relative;overflow:hidden;background:%(bg)s;color:#23302a;font-family:Georgia,'Palatino Linotype',serif}
.edge{position:absolute;inset:0}.in{position:absolute;inset:112px 130px 96px;display:flex;flex-direction:column}
.typed{font-family:'Courier New',monospace;font-weight:700;color:#1d2433;letter-spacing:.5px}
h1{font-weight:700;letter-spacing:3px;text-align:center;color:%(ink)s}
.specimen{position:absolute;right:14%%;bottom:12%%;transform:rotate(-14deg);border:5px double #a8231b;color:#a8231b;font:700 40px/1 Georgia,serif;letter-spacing:7px;padding:14px 22px;opacity:.72}
.age{position:absolute;inset:0;background:radial-gradient(circle at 12%% 88%%,rgba(126,86,30,.20),transparent 26%%),radial-gradient(circle at 92%% 8%%,rgba(126,86,30,.16),transparent 22%%),linear-gradient(90deg,transparent 49.7%%,rgba(80,60,20,.16) 50%%,transparent 50.4%%)}
table{border-collapse:collapse;width:100%%}td,th{border:1.5px solid #6d7a72;padding:12px 14px;text-align:left;font-size:21px;font-weight:400}
.row{display:flex;gap:26px;font-size:25px;line-height:1.9}.k{color:#56645d;min-width:330px}
"""

SCRIPT = """<script>addEventListener('load',()=>{const b={},W=document.body.offsetWidth,H=document.body.offsetHeight;document.querySelectorAll('[data-field]').forEach(e=>{const r=e.getBoundingClientRect(),n=e.dataset.field;
const v=[r.left/W,r.top/H,r.right/W,r.bottom/H];const o=b[n];b[n]=o?[Math.min(o[0],v[0]),Math.min(o[1],v[1]),Math.max(o[2],v[2]),Math.max(o[3],v[3])]:v});
const p=document.createElement('pre');p.id='boxes';p.textContent=JSON.stringify(b);p.style.display='none';document.body.append(p)})</script>"""


def page(w, h, body, bg="#efe6cd", ink="#1f4d3a", edge=True, aged=True):
    return w, h, f"<!doctype html><meta charset=utf-8><style>{STYLE % dict(w=w, h=h, bg=bg, ink=ink)}</style><body>{border(w, h, ink) if edge else ''}{body}{'<div class=age></div>' if aged else ''}<div class=specimen>SPECIMEN</div>{SCRIPT}"


FRONT = page(1600, 1130, f"""<div class=in>
<div style="display:flex;justify-content:space-between;font-size:20px"><span>Regd. Folio No. {f('folio_number', 'K-00417')}</span><span>Certificate No. {f('certificate_number', '08231')}</span></div>
<h1 style="font-size:58px;margin-top:26px"><span data-field="company_name">BHARAT LOOM MILLS LIMITED</span></h1>
<p style="text-align:center;font-size:19px;margin-top:8px">(A fictional company, invented for this sample)</p>
<p style="text-align:center;font-size:40px;letter-spacing:10px;margin:26px 0 20px;color:#1f4d3a">SHARE CERTIFICATE</p>
<p style="font-size:25px;line-height:2.05">This is to certify that the person named below is the Registered Holder of the within mentioned Equity Shares of Rupees Ten each, fully paid up, subject to the Memorandum and Articles of Association of the Company.</p>
<div style="margin-top:22px;font-size:27px;line-height:1.95">
<div>Name of holder&ensp;{f('holder_name', 'K. VENKAT RAO')}</div>
<div>Son of&ensp;{f('relative_name', 'K. SUBBA RAO')}&emsp;Address&ensp;{f('holder_address', '12 Temple Street, Sample Town 530001')}</div>
<div>No. of shares&ensp;<span style="position:relative;display:inline-block"><span class="typed" data-field="number_of_shares" style="filter:blur(1.1px);opacity:.72">500</span><i style="position:absolute;left:8px;top:14px;width:34px;height:27px;border-radius:50%;background:radial-gradient(rgba(60,45,20,.62),rgba(60,45,20,.12) 70%,transparent)"></i></span>&emsp;Distinctive Nos.&ensp;{f('distinctive_ranges', '0012501')} to {f('distinctive_ranges', '0013000')}</div></div>
<div style="margin-top:auto;display:flex;justify-content:space-between;align-items:end;font-size:21px"><span>Given under the Common Seal on {f('issue_date', '14 August 1987')}</span><span style="text-align:center"><span style="font:italic 34px 'Segoe Script',cursive;color:#2b3a8c">R. Sample</span><br>Director</span></div></div>""")

BACK = page(1600, 1130, f"""<div class=in><h1 style="font-size:32px;margin-bottom:26px">MEMORANDUM OF TRANSFERS</h1>
<table data-field="transfers"><tr><th>Date</th><th>Transfer No.</th><th>Regd. Folio</th><th style="width:38%">Name of transferee</th><th>Authorised signatory</th></tr>{'<tr>' + '<td>&nbsp;</td>' * 5 + '</tr>'}{('<tr>' + '<td>&nbsp;</td>' * 5 + '</tr>') * 7}</table>
<p style="margin-top:28px;font-size:20px">No transfer will be registered without this certificate.</p></div>""")


def sheet(title, sub, rows, w=1100, h=1400, bg="#f6f3ea", ink="#1b2a24"):
    body = "".join(f'<div class=row><span class=k>{k}</span>{f(n, v) if n else html.escape(v)}</div>' for k, n, v in rows)
    return page(w, h, f'<div class=in style="inset:110px 100px"><h1 style="font-size:36px;letter-spacing:1.5px">{title}</h1><p style="text-align:center;font-size:21px;margin:12px 0 56px;color:#56645d">{sub}</p>{body}</div>', bg, ink, edge=False, aged=False)


DEATH = sheet("CERTIFICATE OF DEATH", "Sample Registrar of Births and Deaths (fictional)", [
    ("Name", "name", "KONDAPALLI VENKATA RAO"), ("Son of", "relative_name", "KONDAPALLI SUBBA RAO"), ("Date of death", "date_of_death", "3 March 2019"),
    ("Address", "address", "12 Temple Street,"), ("", "address", "Sample Town 530001"), ("Registration No.", "registration_number", "SPECIMEN/2019/0117"), ("Date of registration", None, "9 March 2019")])
PAN = sheet("PAN CARD COPY", "Plain sample layout, not a real card", [
    ("Name", "name", "KONDAPALLI ARUN"), ("Father's name", "relative_name", "KONDAPALLI VENKATA RAO"), ("Date of birth", "date_of_birth", "21/06/1992"), ("Number", "id_number", "ABCDE1234F")], 1200, 760, "#eef1f0")
LICENCE = sheet("DRIVING LICENCE COPY", "Plain sample layout, not a real card", [
    ("Name", "name", "KONDAPALLI VENKATA RAO"), ("Son of", "relative_name", "K. SUBBA RAO"), ("Date of birth", "date_of_birth", "09/01/1941")], 1200, 760, "#f2efe6")
ACCOUNT = sheet("CLIENT MASTER LIST", "Sample Depository Participant (fictional)", [
    ("First holder", "name", "KONDAPALLI ARUN"), ("Father's name", "relative_name", "KONDAPALLI VENKATA RAO"), ("Date of birth", "date_of_birth", "21/06/1992"), ("Client ID", None, "0000 0000 0000 0000"), ("Account status", None, "Active")], 1100, 1000, "#fbfbfb")

PAPERS = {"certificate_front": FRONT, "certificate_back": BACK, "death_certificate": DEATH, "claimant_pan": PAN, "owner_licence": LICENCE, "client_master_list": ACCOUNT}


def draw(name):
    w, h, markup = PAPERS[name]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        (folder / "p.html").write_text(markup, encoding="utf-8")
        base = [BROWSER, "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars", f"--user-data-dir={folder / 'profile'}", f"--window-size={w},{h}"]
        url = (folder / "p.html").as_uri()
        subprocess.run([*base, f"--screenshot={folder / 'p.png'}", url], check=True, capture_output=True, timeout=50)
        dom = subprocess.run([*base, "--dump-dom", url], check=True, capture_output=True, timeout=50).stdout.decode("utf-8")
        Image.open(folder / "p.png").convert("RGB").crop((0, 0, w, h)).save(HERE / f"{name}.jpg", quality=88, optimize=True)
    boxes = json.loads(html.unescape(re.search(r'id="boxes"[^>]*>(.*?)</pre>', dom, re.S)[1]))
    return {k: [round(x, 4) for x in v] for k, v in boxes.items()}


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as pool:
        boxes = dict(zip(PAPERS, pool.map(draw, PAPERS)))
    (HERE / "boxes.json").write_text(json.dumps(boxes, indent=1), encoding="utf-8")
    print({k: len(v) for k, v in boxes.items()})
