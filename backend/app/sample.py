"""The fictional sample family, turned into the shape the rules engine reads."""
import json
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[2] / "samples"
FAMILY = json.loads((FOLDER / "family.json").read_text(encoding="utf-8"))
_boxes = FOLDER / "boxes.json"
BOXES = json.loads(_boxes.read_text(encoding="utf-8")) if _boxes.exists() else {}


def papers():
    return {d["paper"]: d for d in FAMILY["documents"] + FAMILY["extra"]}


def as_case(extra=()):
    """A case dict without a database, for tests."""
    docs = FAMILY["documents"] + [d for d in FAMILY["extra"] if d["paper"] in extra]
    return {
        "facts": {**FAMILY["facts"]}, "heirs": [dict(h) for h in FAMILY["heirs"]], "attached": [], "reviews": {},
        "documents": [{
            "id": d["paper"], "type": d["type"], "side": d["side"], "role": d["role"], "status": "done",
            "fields": {k: {"id": f"{d['paper']}.{k}", "value": f["read"], "read": f["read"], "latin": None, "confirmed": f["confirmed"], "bbox": BOXES.get(d["paper"], {}).get(k)} for k, f in d["fields"].items()},
        } for d in docs],
    }
