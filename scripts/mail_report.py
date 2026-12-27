"""Offline, deterministic HTML email from a dated snapshot. No credentials or network."""
import json, sys
from datetime import datetime
from html import escape as e
from pathlib import Path
from zoneinfo import ZoneInfo


def render(d):
    stamp = datetime.fromisoformat(d["generated_at"]).astimezone(ZoneInfo("Asia/Shanghai"))
    day = d["report_date"]
    if stamp.date().isoformat()!=day or stamp.hour<15 or d["market_status"]!="open":
        raise ValueError("需要当日收盘后快照")
    themes=d.get("themes",[])
    signals=d.get("screen",{}).get("signals",{})
    title="A股盘后日报" + (" · 历史测试" if d.get("replay_note") else "")
    lines=['<div lang="zh-CN" style="max-width:640px;margin:auto;color:#1b3546;font:15px/1.75 Arial,sans-serif">',
           f'<div style="background:#12344a;color:white;padding:18px"><b style="font-size:21px">{title}</b><br>{day}　·　强势板块与核心股</div>']
    def para(msg):
        lines.append('<p style="margin:8px 0">'+e(msg)+'</p>')
    def section(msg):
        lines.append('<h3 style="color:#087568;border-top:1px solid #c9ddde;padding-top:12px">'+e(msg)+'</h3>')
    if d.get("replay_note"):
        para(d["replay_note"])
    elif d.get("board_count"):
        para(f"采集到 {d['board_count']} 个有效行业及概念，其中 {d['positive_count']} 个上涨。行业和概念有重叠，不能等同于个股上涨比例。")
    if d.get("board_errors"): para("部分数据缺失，仅汇总已取得的样本。")
    if not themes:
        para("本次没有可确认的强势组合，可能因成分数据不全。")
        if d.get("hot_sectors"): para("涨幅榜参考："+"、".join(x["name"] for x in d["hot_sectors"]))
    else:
        para("重点方向："+"、".join(b["name"] for b in themes))
        for label,key in [("涨幅领先","pct"),("净流入领先","flow")]:
            valid=[b for b in themes if (b.get(key) or 0)>0]
            if len([b for b in themes if b.get(key) is not None])>=2 and valid:
                top=max(valid,key=lambda b:b[key])
                para(f"入选方向中{label}：{top['name']} "+(f"{top[key]:+.2f}%" if key=="pct" else f"{top[key]/1e8:.2f} 亿元"))
        cores=[b for b in themes if b.get("core")]
        if cores:
            heavy=max(cores,key=lambda b:b["core"]["amount"])
            para(f"成交最活跃的中军：{heavy['core']['name']}（{heavy['name']}），成交 {heavy['core']['amount']/1e8:.2f} 亿元。")
        broad=[b["name"] for b in themes if (b.get("breadth") or 0)>=.7]
        if broad: para("七成以上成分股上涨："+"、".join(broad))
        weak=d.get("weak_themes",[])
        if weak: para("回落较多："+ "、".join(f"{b['name']} {b['pct']:+.2f}%" for b in weak))
        divergent=[b["name"] for b in themes if (b.get("flow") or 0)<0]
        if divergent: para("上涨但资金净流出："+"、".join(divergent)+"。留意冲高回落。")
    for i,b in enumerate(themes,1):
        section(f"{i:02}　"+b["name"])
        info=[]
        if b.get("pct") is not None: info.append(f"板块 {b['pct']:+.2f}%")
        if b.get("breadth") is not None: info.append(f"上涨占比 {b['breadth']:.0%}")
        if b.get("flow") is not None: info.append(f"资金净额 {b['flow']/1e8:+.2f} 亿")
        if info: para("　".join(info))
        for role,key in [("龙头","leader"),("中军","core")]:
            x=b.get(key)
            if not x:
                para(role+"｜暂无足够证据")
                continue
            details=[x["name"],x["code"],f"{x['pct']:+.2f}%",f"成交 {x['amount']/1e8:.2f} 亿"]
            if x.get("price"): details.insert(2,f"{x['price']:.2f} 元")
            details.extend(signals.get(x["code"],[]))
            para(role+"｜"+" · ".join(details))
        a,c=b["leader"],b.get("core")
        if b.get("comment"): para(b["comment"])
        elif not c: para("强度集中于领涨股，尚缺大成交个股确认。")
        elif a["pct"]-c["pct"]>=5:
            para(f"两者相差 {a['pct']-c['pct']:.1f} 个百分点。观察{c['name']}能否跟上，防范单股冲高后板块回落。")
        else:
            para(f"两股同步走强。若{a['name']}回落，观察{c['name']}能否守住 {c['price']:.2f} 元收盘参考位。")
    if d.get("replay_note"):
        para("历史样本由当日收评和成交数据补录，角色只在所列样本中比较，未复原全市场排名。")
        lines.append('<a href="https://finance.eastmoney.com/a/202612253964324567.html">新华财经收评</a> · <a href="https://finance.eastmoney.com/a/202612253964315645.html">市场概览</a>')
    else:
        para("口径：按涨幅、上涨占比、资金和成交额综合筛选。沪深主板内，龙头看涨幅、量比与成交；中军取其余上涨股中成交最高且不低于5亿元者。仅为当日样本判断。")
    return "".join(lines)+"</div>"


if __name__=="__main__":
    print(render(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))))
