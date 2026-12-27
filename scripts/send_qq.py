"""Deliver one self-addressed QQ mail; no credential or SMTP text in logs."""
import hashlib
import json
import os
import smtplib
import ssl
import subprocess
import sys
from datetime import datetime
from email.message import EmailMessage
from email.utils import format_datetime, make_msgid
from pathlib import Path
from zoneinfo import ZoneInfo
from mail_report import render


def report(test, now):
    day = "2026-12-25" if test else now.date().isoformat()
    if test:
        body = render(json.loads(Path("reports/2026-12-25-themes.json").read_text(encoding="utf8")))
        if day not in body or "历史测试" not in body:
            raise ValueError("Invalid replay")
        return "【测试】A股盘后日报｜"+day, body
    data = json.loads(Path("data/latest.json").read_text(encoding="utf8"))
    if data.get("report_date") != day or data.get("mode") != "close":
        raise ValueError("No current close snapshot; refusing stale mail")
    if data.get("market_status") == "closed":
        print("No trading session; no email")
        return None
    return "A股盘后日报｜"+day, render(data)


def mailbox():
    # Use the owner's verified existing commit metadata, not the triggering actor.
    address = os.getenv("QQ_MAILBOX","").strip()
    if not address:
        address = subprocess.check_output(
            ["git","show","-s","--format=%ae","d1bacf35114ff519a5ff17964e719073fa18b23c"],
            text=True).strip()
    if hashlib.sha256(address.encode()).hexdigest() != "3b287bebd1c19842ad2eea8d61d454695d8f856a77815f538a50cecaa30d7aa6":
        raise ValueError("Mailbox mismatch")
    return address


def main():
    now = datetime.now(ZoneInfo("Asia/Shanghai"))
    item = report(sys.argv[1]=="test",now)
    if not item:
        return
    address = mailbox()
    password = os.environ.pop("QQ_SMTP_PASSWORD","").strip()
    if not password:
        sys.exit("QQ_SMTP_PASSWORD unavailable")
    msg = EmailMessage()
    msg["From"] = msg["To"] = address
    msg["Subject"], body = item
    msg["Date"] = format_datetime(now)
    msg["Message-ID"] = make_msgid(domain="qq.com")
    msg.set_content(body,subtype="html",charset="utf-8")
    stage = "connect"
    try:
        server = smtplib.SMTP_SSL("smtp.qq.com",465,timeout=35,context=ssl.create_default_context())
        try:
            stage = "login"
            server.login(address,password)
            stage = "submit"
            server.send_message(msg)
            print("QQ SMTP accepted:",msg["Subject"])
        finally:
            server.close()
    except (OSError,smtplib.SMTPException) as exc:
        sys.exit(f"QQ SMTP {stage}: {type(exc).__name__} {getattr(exc,'smtp_code','')}")


if __name__=="__main__":
    main()
