"""国土数値情報「高速道路時系列（N06）」を取ってきて、地図用に軽くして保存する（手動実行用）
出典：国土交通省 国土数値情報ダウンロードサイト https://nlftp.mlit.go.jp/ksj/
"""
import io, json, os, sys, urllib.request, zipfile
UA={"User-Agent":"Mozilla/5.0 (o-ut46 kaitaku-map; GitHub Actions)"}
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=120) as r: return r.read()
zb=None
for ver in ["N06-24","N06-23","N06-22"]:
    u=f"https://nlftp.mlit.go.jp/ksj/gml/data/N06/{ver}/{ver}_GML.zip"
    try: zb=get(u); print("got",u,len(zb)); break
    except Exception as e: print("fail",u,e)
if not zb: sys.exit(1)
z=zipfile.ZipFile(io.BytesIO(zb))
print("\n".join(z.namelist()))
def rnd(c):
    if isinstance(c[0],(int,float)): return [round(c[0],5),round(c[1],5)]
    return [rnd(x) for x in c]
os.makedirs("data/n06",exist_ok=True)
for n in z.namelist():
    if not n.lower().endswith(".geojson") or "UTF-8" not in n: continue
    d=json.loads(z.read(n).decode("utf-8"))
    fs=d.get("features",[])
    print(n,len(fs)); [print(" sample",json.dumps(f["properties"],ensure_ascii=False)) for f in fs[:3]]
    out=[{"p":f["properties"],"g":f["geometry"]["type"],"c":rnd(f["geometry"]["coordinates"])} for f in fs]
    base=os.path.basename(n).replace(".geojson","")
    json.dump(out,open(f"data/n06/{base}.json","w"),ensure_ascii=False,separators=(",",":"))
    print("wrote",base,os.path.getsize(f"data/n06/{base}.json"))
