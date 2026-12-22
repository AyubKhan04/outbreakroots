import os, random, time
from pipeline.extract import OUTBREAKS_PATH, read_rows
from pipeline.gold import GROUPS, SAMPLE_PATH, group_of
from pipeline.label import ask, LABELS
used = {r["outbreak_id"] for r in read_rows(SAMPLE_PATH)}
rows = [r for r in read_rows(OUTBREAKS_PATH) if r["follow_up"] == "False" and r["outbreak_id"] not in used]
random.seed(1)
pick = []
for name, _, _ in GROUPS:
    found = [r for r in rows if group_of(r["comment"]) == name]
    pick += [(name, r) for r in random.sample(found, min(len(found), 8 if name == "no keyword" else 2))]
start = time.time()
for name, r in pick:
    t = time.time()
    try:
        a = ask(r["comment"], model=os.environ["MODEL"])
        out = " | ".join(f"{a[l]} {a[l+'_confidence']} [{a[l+'_evidence'][:70]}]" for l in LABELS)
    except Exception as e:
        out = f"ERROR {type(e).__name__} {str(e)[:200]}"
    print(f"{r['outbreak_id']} <{name}> {time.time()-t:.1f}s :: {out}", flush=True)
print("average", (time.time() - start) / len(pick))
ex = [{**r, "setting": "Unknown", "source": "Not stated", "lab_confirmed": "Not stated"} for _, r in pick]
t = time.time()
for i in range(5):
    ask(pick[i][1]["comment"], ex[i + 5:i + 10], os.environ["MODEL"])
print("average with 5 examples", (time.time() - t) / 5)
