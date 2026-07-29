"""
Fetch a GOES soft X-ray flare catalog (ground truth) from the HEK for the
SoLEXS archive range, for scoring the Helio Sentinel nowcast.

Source: Heliophysics Events Knowledgebase (HEK), FL events that carry a GOES
class (fl_goescls). Deduplicated across feature-recognition methods by peak time.
"""
import urllib.request, json, time
import pandas as pd

OUT = r"C:\Users\harshil\Helio sentinel\goes_xrs\flare_catalog.csv"
START, END = "2024-07-01", "2025-04-01"

def hek(t0, t1):
    u = ("https://www.lmsal.com/hek/her?cmd=search&type=column&event_type=FL"
         f"&event_starttime={t0}T00:00:00&event_endtime={t1}T00:00:00"
         "&event_coordsys=helioprojective&x1=-1200&x2=1200&y1=-1200&y2=1200"
         "&result_limit=2000&cosec=2"
         "&return=fl_goescls,event_peaktime,event_starttime,event_endtime,frm_name")
    raw = urllib.request.urlopen(u, timeout=60).read().decode("utf-8", "replace")
    return json.loads(raw)["result"]

def parse_cls(c):
    if not c or c[0] not in "ABCMX":
        return None, None
    try:
        return c[0], float(c[1:])
    except Exception:
        return c[0], None

rows = []
for win in pd.date_range(START, END, freq="10D"):
    t0 = win.strftime("%Y-%m-%d")
    t1 = (win + pd.Timedelta("10D")).strftime("%Y-%m-%d")
    try:
        res = hek(t0, t1)
    except Exception as e:
        print("  WARN %s..%s: %s" % (t0, t1, str(e)[:120])); continue
    for r in res:
        L, M = parse_cls(r.get("fl_goescls", ""))
        if L is None:
            continue
        rows.append(dict(peak=r["event_peaktime"], start=r.get("event_starttime"),
                         end=r.get("event_endtime"), goes_class=r["fl_goescls"],
                         cls_letter=L, cls_mag=M, frm=r.get("frm_name", "")))
    print("  %s..%s -> %d classed flares (cum %d)" % (t0, t1, len([1 for r in res if parse_cls(r.get('fl_goescls',''))[0]]), len(rows)))
    time.sleep(0.3)

df = pd.DataFrame(rows)
df["peak"] = pd.to_datetime(df["peak"], utc=True)
# numeric magnitude in C-units for ranking: A=1e-4..., use letter scale
scale = {"A": 1e-2, "B": 1e-1, "C": 1, "M": 10, "X": 100}
df["rank"] = df["cls_letter"].map(scale) * df["cls_mag"].fillna(1.0)
# dedupe: same flare reported by multiple FRMs -> keep highest rank within 6 min
df = df.sort_values("rank", ascending=False)
keep = []
taken = []
for _, r in df.iterrows():
    if any(abs((r["peak"] - t).total_seconds()) < 360 for t in taken):
        continue
    keep.append(r); taken.append(r["peak"])
out = pd.DataFrame(keep).sort_values("peak").reset_index(drop=True)
out.to_csv(OUT, index=False)
print("\nSaved %d unique flares to %s" % (len(out), OUT))
print("by class:", out["cls_letter"].value_counts().to_dict())
print("X-class flares:")
print(out[out.cls_letter=="X"][["peak","goes_class"]].to_string())
