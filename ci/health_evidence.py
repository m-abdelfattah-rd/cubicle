"""Use the same evidence for health, agents and page counters."""
import json
from feed_counters import save
c=save()
for path,key in (("public/agents.json","agents"),("public/health.json","layers")):
    with open(path,encoding="utf-8") as f:d=json.load(f)
    d["counters"]={k:v for k,v in c.items() if k!="evidence"}
    if key=="agents":
        for a in d[key]:
            a.update(c["evidence"].get(a["id"],{k:False for k in ("ran","produced","accepted")}))
    else:
        for l in d[key]:
            l["running"]=sum(e["ran"] for i,e in c["evidence"].items() if i.startswith("el")) if l["name"].startswith("E") else 0
            l["basis"]="cycle evidence only, not acceptance"
    with open(path,"w",encoding="utf-8") as f:json.dump(d,f,ensure_ascii=False,indent=1)
print("shared counters",c["ran"],c["produced"],c["accepted"])
