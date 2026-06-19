import json
import re
from datetime import datetime, timezone, timedelta
from http.server import BaseHTTPRequestHandler
from urllib.request import Request, urlopen

CHANNEL = "racun_shopee_receh"
TELEGRAM_URL = f"https://t.me/s/{CHANNEL}"
JAKARTA_TZ = timezone(timedelta(hours=7))

def parse_time_to_jakarta(iso_str):
    try:
        dt = datetime.fromisoformat(iso_str)
        jakarta_dt = dt.astimezone(JAKARTA_TZ)
        return jakarta_dt.strftime("%d/%m/%Y %H:%M:%S"), jakarta_dt.strftime("%H:%M"), jakarta_dt.strftime("%d %b %Y")
    except:
        return iso_str, "", ""

def fetch_messages():
    try:
        req = Request(TELEGRAM_URL, headers={"User-Agent": "Mozilla/5.0"})
        resp = urlopen(req, timeout=15)
        html = resp.read().decode("utf-8", errors="ignore")
        messages = []
        msg_pattern = r'data-post="([^"]+)".*?tgme_widget_message_bubble'
        msg_starts = [(m.start(), m.group(1)) for m in re.finditer(msg_pattern, html, re.DOTALL)]
        for i, (start, post_id) in enumerate(msg_starts):
            end = msg_starts[i+1][0] if i+1 < len(msg_starts) else min(start + 5000, len(html))
            block = html[start:end]
            author_match = re.search(r'tgme_widget_message_owner_name[^>]*>.*?<span[^>]*>(.*?)</span>', block, re.DOTALL)
            author = re.sub(r'<[^>]+>', '', author_match.group(1)).strip() if author_match else CHANNEL
            text_match = re.search(r'tgme_widget_message_text[^>]*>(.*?)</div>', block, re.DOTALL)
            raw_text = text_match.group(1) if text_match else ""
            text = raw_text.replace('<br/>', '\n').replace('<br>', '\n')
            text = re.sub(r'<[^>]+>', '', text).strip()
            text = text.replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>').replace('&#39;', "'").replace('&quot;', '"')
            images = []
            for img_m in re.finditer(r"background-image:url\('([^']+)'\)", block):
                url = img_m.group(1)
                if 'telesco.pe' in url or 'cdn' in url:
                    if url.startswith('//'): url = 'https:' + url
                    images.append(url)
            links = [link_m.group(1) for link_m in re.finditer(r'href="(https?://[^"]+)"', raw_text) if 't.me' not in link_m.group(1)]
            time_match = re.search(r'<time[^>]*datetime="([^"]*)"[^>]*>(.*?)</time>', block)
            dt_str = time_match.group(1) if time_match else ""
            full_time, short_time, date_str = parse_time_to_jakarta(dt_str) if dt_str else ("", "", "")
            messages.append({"id": post_id, "author": author, "text": text, "images": images, "links": links, "time": short_time, "full_time": full_time, "date": date_str, "datetime": dt_str, "url": f"https://t.me/{post_id}"})
        return messages
    except Exception as e:
        return [{"error": str(e)}]

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api/messages":
            messages = fetch_messages()
            data = {"messages": messages, "updated": datetime.now(JAKARTA_TZ).strftime("%H:%M:%S WIB"), "channel": CHANNEL, "count": len(messages)}
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Cache-Control", "s-maxage=30, stale-while-revalidate")
            self.end_headers()
