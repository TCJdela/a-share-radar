"""Offline, deterministic HTML email from a dated snapshot. No credentials or network."""
import json, sys
from datetime import datetime
from html import escape as e
from pathlib import Path
from zoneinfo import ZoneInfo


def render(d):
    stamp = datetime.fromisoformat(d["generated_at"]).astimezone(ZoneInfo("Asia/Shanghai"))
    day = d["report_date"]
    if (stamp.date().isoformat()!=day or stamp.hour<15 or d["market_status"]!="open"
            or not d.get("candidates")):
        raise ValueError("需要当日收盘后生成且含候选数据的快照")
    pool = {x["code"]:x for x in d["candidates"] if x["code"].startswith(("00","60"))}
    count = sum(bool(b.get("resolved")) for b in d["fixed_sectors"])
    screen = d.get("screen",{})
    metrics = screen.get("metrics",{})
    signals = screen.get("signals",{})
    lines = ['<div lang="zh-CN" style="max-width:650px;margin:auto;font:15px/1.7 Arial,sans-serif;color:#20334a">',
             f'<div style="background:#102d46;color:white;padding:20px"><b style="font-size:22px">A股盘后日报</b><br>{day}　·　上海时间 {stamp:%H:%M} 快照</div>']
    def section(title):
        lines.append(f'<h3 style="color:#08746e;border-bottom:1px solid #cfdddf;padding-bottom:6px">{e(title)}</h3>')
    def para(t):
        lines.append('<p style="margin:9px 0">'+e(t)+'</p>')
    def table(headers,rows):
        lines.append('<table width="100%" cellspacing="0" cellpadding="5" style="font-size:13px;text-align:left">')
        for i,row in enumerate([headers]+rows):
            bg = "#daeaea" if not i else ("#f2f6f8" if i%2 else "#ffffff")
            lines.append(f'<tr bgcolor="{bg}">'+''.join('<td>'+e(str(v))+'</td>' for v in row)+'</tr>')
        lines.append('</table>')
    para(f"快照 {len(d['candidates'])} 条，主板去重 {len(pool)} 只。固定板块匹配 {count}/{len(d['fixed_sectors'])}，只代表采集范围。")
    missing=[b["name"] for b in d["fixed_sectors"] if not b.get("resolved")]
    if missing: para("未匹配："+ "、".join(missing))
    if d.get("board_errors"): para("部分板块接口异常，排名不完整。")
    section("板块表现与资金")
    para("　".join(f"{b['name']} {b['pct']:+.2f}%" for b in d["hot_sectors"] if isinstance(b.get("pct"),(int,float))) or "板块缺失")
    for key,label,sign in [("inflow_sectors","净流入",1),("outflow_sectors","净流出",-1)]:
        para(label+"（亿元）："+("、".join(f"{x['name']} {x['flow']/1e8:+.2f}" for x in d[key] if isinstance(x.get("flow"),(int,float)) and sign*x["flow"]>0) or "暂无"))
    para("行业、概念和风格存在交叉，资金不可相加。")
    section("主板观察池")
    table(["股票","收盘","涨跌","成交亿","量/前5日"],[
        [x["name"],f"{x['price']:.2f}",f"{x['pct']:+.2f}%",f"{x['amount']/1e8:.2f}",f"{x['volume_ratio']:.2f}×"]
        for x in pool.values()])
    section("策略验证")
    if not signals: para("无可复算的完整日线，无法回测或确认新策略信号。")
    else:
        for name,t in metrics.items():
            status="样本不足" if not t["sufficient"] else ("历史达标" if t["passed"] else "未达标")
            result=f"{t['wins']}/{t['n']} 笔盈利，胜率 {t['rate']:.1%}，平均净收益 {t['avg']:+.2f}%" if t["n"] else "0 笔"
            para(f"{name} · {status} · {result}")
        para("最多250根日线，次日开盘至第5日收盘，扣0.3%成本。今日样本池回看有选择偏差，不代表实盘。")
    section("个股与公告线索")
    for code,x in pool.items():
        sig="、".join(signals[code]) or "未命中" if code in signals else "旧版标签："+x["signal"]
        para(f"{x['name']} {code} · {sig} · 10日 {x['return_10d']:+.2f}% / 20日 {x['return_20d']:+.2f}%")
        titles=x.get("announcements") or []
        if titles: para(titles[0]["title"])
    para("公告仅摘录标题，非当日披露确认。仅供复盘教学。")
    return ''.join(lines)+'</div>'


if __name__=="__main__":
    print(render(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))))
