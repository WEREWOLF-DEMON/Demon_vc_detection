"""Docker build: har pack kholkar dekho usmein kaunsi bhasha hai."""
import glob
import json
import os

from tinyasr_engine import ASR_DIR, lib, load_pack, pack_langs

packs = {}
# chhote pack pehle: ek bhasha kai pack mein ho to pehla wala rahega
for file in sorted(glob.glob(os.path.join(ASR_DIR, "*.tzf"))):
    name = os.path.basename(file)
    model = load_pack(name)
    for lang in pack_langs(model):
        packs.setdefault(lang, name)
    lib.shim_free(model)
if not packs:
    raise SystemExit("Koi TinyASR model nahi mila")
with open(os.path.join(ASR_DIR, "map.json"), "w", encoding="utf-8") as f:
    json.dump(packs, f, indent=1)
print(f"{len(packs)} languages: {', '.join(sorted(packs))}")
