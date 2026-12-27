"""Rank sectors without using watchlists. All amounts are RMB."""
import math
import re


def n(x, default=0):
    try:
        v=float(x)
        return v if math.isfinite(v) else default
    except (TypeError,ValueError):
        return default


def shortlist(boards):
    ranked=[]
    for b in boards:
        name=re.sub(r"[ⅠⅡⅢⅣ]+$", "", b["f14"])
        if re.search("重仓|龙头|市盈率|央视|茅指数|地域|昨日|市净率|板块$|基金|新股|指数",name):
            continue
        pct=n(b.get("f3"))
        amount=n(b.get("f6"))
        up=n(b.get("f104"))
        total=up+n(b.get("f105"))+n(b.get("f106"))
        breadth=up/total if total and b.get("f105") not in (None,"-") else None
        if pct<=0 or not b.get("f12") or (breadth is not None and (up<2 or breadth<.35)):
            continue
        flow=n(b.get("f62"),None)
        share=max(-1,min(1,(flow or 0)/amount*10)) if amount else 0
        score=45*min(1,pct/5)+25*(breadth if breadth is not None else .5)+15*share+15*min(1,math.log10(1+max(0,amount)/1e8)/3)
        ranked.append(dict(b,display_name=name,heat_score=round(score,1),breadth=breadth))
    return sorted(ranked,key=lambda b:-b["heat_score"])


def roles(rows,used):
    valid={}
    for x in rows:
        code=str(x.get("f12",""))
        name=x.get("f14") or ""
        if not re.fullmatch(r"(00|60)\d{4}",code) or not name or re.search(r"ST|退|^[NC]",name,re.I):
            continue
        if n(x.get("f6"))>=1e8 and n(x.get("f3"))>0 and n(x.get("f2"))>0:
            valid[code]=x
    available=[x for code,x in valid.items() if code not in used]
    def strength(x):
        return n(x["f3"])+.45*min(3,n(x.get("f10")))+.5*math.log10(n(x["f6"])/1e8)
    leader=max(available,key=strength,default=None)
    if not leader or n(leader["f3"])<2 or len(valid)<2:
        return [],set(valid)
    rest=[x for x in available if x!=leader and n(x["f6"])>=5e8]
    core=max(rest,key=lambda x:n(x["f6"]),default=None)
    return [leader]+([core] if core else []),set(valid)


def discover(boards,fetch,errors):
    selected,seen,used,groups=[],set(),set(),[]
    for b in shortlist(boards)[:14]:
        if len(selected)>=5: break
        name=b["display_name"]
        if name in seen: continue
        rows=[]
        for field in ("f3","f6"):
            try:
                rows.extend(fetch("b:"+b["f12"],60,field))
            except Exception as exc:
                errors.append(f"{name} {field}: {exc}")
        pair,codes=roles(rows,used)
        if not pair or any(len(codes & prev)>=.6*min(len(codes),len(prev)) for prev in groups):
            continue
        seen.add(name)
        groups.append(codes)
        used.update(x["f12"] for x in pair)
        selected.append(dict(b,pair=pair,members=rows))
    return selected


def summary(b):
    def stock(x):
        return dict(code=x["f12"],name=x["f14"],pct=n(x["f3"]),amount=n(x["f6"]),price=n(x["f2"]))
    return dict(name=b["display_name"],pct=n(b["f3"]),flow=n(b.get("f62"),None),
                breadth=b["breadth"],leader=stock(b["pair"][0]),
                core=stock(b["pair"][1]) if len(b["pair"])>1 else None)
