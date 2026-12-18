#!/usr/bin/env python3
"""
OneTik — простий локальний відеозастосунок у стилі коротких відео.
Потрібен лише Python 3. Запуск: python onetik.py
Відкриється сторінка у браузері. Відео зберігаються в папці uploads.
"""

from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import quote, unquote
import html
import json
import mimetypes
import os
import threading
import webbrowser
import email.parser
import email.policy

# Render та інші хостинги передають адресу й порт через змінні середовища.
HOST = "0.0.0.0"
PORT = int(os.environ.get("PORT", "8765"))
BASE = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("ONETIK_DATA_DIR", str(BASE)))
UPLOADS = DATA_DIR / "uploads"
UPLOADS.mkdir(parents=True, exist_ok=True)
METADATA_FILE = DATA_DIR / "video_titles.json"
ALLOWED = {".mp4", ".webm", ".mov", ".m4v"}

PAGE = r"""<!doctype html>
<html lang="uk">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>OneTik</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#101014;color:#fff;font:15px Arial,sans-serif}
header{height:62px;display:flex;align-items:center;justify-content:space-between;padding:0 22px;
background:#18181f;position:sticky;top:0;z-index:3;border-bottom:1px solid #30303a}
.logo{font-size:25px;font-weight:900;color:#ff3864}.logo span{color:#fff}
main{max-width:850px;margin:24px auto;padding:0 14px}
.upload{background:#1c1c25;padding:18px;border-radius:15px;margin-bottom:22px}
.upload h2{margin:0 0 12px;font-size:18px}
input[type=file],input[type=text]{max-width:100%;padding:10px;border-radius:8px;border:1px solid #444;background:#111;color:#fff}
button{border:0;border-radius:9px;padding:10px 15px;background:#ff3864;color:#fff;font-weight:bold;cursor:pointer}
button:hover{filter:brightness(1.12)}.feed{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:18px}
.card{background:#1c1c25;border-radius:15px;overflow:hidden;box-shadow:0 5px 20px #0005}
video{width:100%;aspect-ratio:9/14;object-fit:contain;background:#050507;display:block}
.info{padding:13px}.name{font-weight:bold;overflow-wrap:anywhere;margin-bottom:10px}
.actions{display:flex;gap:10px;align-items:center}.like{background:#343440}.like.active{background:#ff3864}
.comments{margin-top:12px}.comments input{width:100%;margin:6px 0}.comment-list{font-size:13px;color:#ddd;max-height:90px;overflow:auto}
.empty{text-align:center;padding:45px 15px;color:#aaa;background:#1c1c25;border-radius:15px}
.hint{color:#aaa;font-size:13px;margin-top:8px}
@media(max-width:520px){main{margin:14px auto}.feed{grid-template-columns:1fr}}
</style>
</head>
<body>
<header><div class="logo">One<span>Tok</span></div><div>Твоя стрічка відео</div></header>
<main>
<section class="upload">
<h2>Опублікувати відео</h2>
<form action="/upload" method="post" enctype="multipart/form-data">
<input type="text" name="title" maxlength="100" placeholder="Назва відео" required>
<input type="file" name="video" accept="video/mp4,video/webm,video/quicktime,.m4v" required>
<button type="submit">Опублікувати</button>
</form>
<div class="hint">Спочатку придумай назву, потім вибери відео. Підтримуються MP4, WEBM, MOV та M4V. Відео зберігаються тільки на цьому комп'ютері.</div>
</section>
<section id="feed" class="feed">Завантаження стрічки…</section>
</main>
<script>
async function loadFeed(){
 const box=document.getElementById('feed');
 try{
  const items=await (await fetch('/videos')).json();
  if(!items.length){box.className='';box.innerHTML='<div class="empty">Тут поки немає відео.<br>Завантаж перше відео вище!</div>';return}
  box.className='feed';
  box.innerHTML=items.map((v,i)=>{
   const key='clip-like-'+v.name, liked=localStorage.getItem(key)==='1';
   const title=v.title || v.name.replace(/\.[^.]+$/,'');
   return `<article class="card">
    <video controls playsinline preload="metadata" src="/uploads/${encodeURIComponent(v.name)}"></video>
    <div class="info"><div class="name">${escapeHtml(title)}</div>
     <div class="actions"><button class="like ${liked?'active':''}" onclick="toggleLike('${safeKey(v.name)}',this)">${liked?'♥ Вподобано':'♡ Подобається'}</button>
     <span id="count-${i}">${Number(localStorage.getItem('clip-count-'+v.name)||0)} вподобань</span></div>
     <div class="comments"><input id="comment-${i}" type="text" placeholder="Напиши коментар…">
      <button onclick="addComment(${i},'${safeKey(v.name)}')">Надіслати</button>
      <div class="comment-list" id="comments-${i}"></div></div>
    </div></article>`;
  }).join('');
  items.forEach((v,i)=>showComments(i,v.name));
 }catch(e){box.innerHTML='<div class="empty">Не вдалося завантажити відео. Перезапусти програму.</div>'}
}
function escapeHtml(s){return s.replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function safeKey(s){return encodeURIComponent(s).replace(/'/g,'%27')}
function toggleLike(key,btn){
 const name=decodeURIComponent(key), liked=localStorage.getItem('clip-like-'+name)==='1';
 localStorage.setItem('clip-like-'+name,liked?'0':'1');
 btn.classList.toggle('active',!liked);btn.textContent=!liked?'♥ Вподобано':'♡ Подобається';
 const count=Number(localStorage.getItem('clip-count-'+name)||0)+(!liked?1:-1);
 localStorage.setItem('clip-count-'+name,String(Math.max(0,count)));
 const span=btn.parentElement.querySelector('span');span.textContent=Math.max(0,count)+' вподобань';
}
function addComment(i,key){
 const name=decodeURIComponent(key), input=document.getElementById('comment-'+i), value=input.value.trim();
 if(!value)return;
 const k='clip-comments-'+name, arr=JSON.parse(localStorage.getItem(k)||'[]');
 arr.push(value);localStorage.setItem(k,JSON.stringify(arr));input.value='';showComments(i,name);
}
function showComments(i,name){
 const arr=JSON.parse(localStorage.getItem('clip-comments-'+name)||'[]');
 document.getElementById('comments-'+i).innerHTML=arr.map(x=>'• '+escapeHtml(x)).join('<br>');
}
loadFeed();
</script>
</body></html>"""

class Handler(BaseHTTPRequestHandler):
    def send_text(self, status, body, content_type="text/html; charset=utf-8"):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            return self.send_text(200, PAGE)
        if self.path == "/videos":
            videos = sorted(
                (p for p in UPLOADS.iterdir() if p.is_file() and p.suffix.lower() in ALLOWED),
                key=lambda p: p.stat().st_mtime,
                reverse=True
            )
            try:
                titles = json.loads(METADATA_FILE.read_text(encoding="utf-8")) if METADATA_FILE.exists() else {}
            except (OSError, json.JSONDecodeError):
                titles = {}
            data = json.dumps(
                [{"name": p.name, "title": titles.get(p.name, p.stem)} for p in videos],
                ensure_ascii=False
            )
            return self.send_text(200, data, "application/json; charset=utf-8")
        if self.path.startswith("/uploads/"):
            name = unquote(self.path[len("/uploads/"):]).replace("\\", "")
            path = (UPLOADS / name).resolve()
            if path.parent != UPLOADS.resolve() or not path.is_file():
                return self.send_text(404, "Файл не знайдено", "text/plain; charset=utf-8")
            mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            size = path.stat().st_size
            range_header = self.headers.get("Range")
            if range_header and range_header.startswith("bytes="):
                start_s, _, end_s = range_header[6:].partition("-")
                start = int(start_s or 0)
                end = int(end_s) if end_s else size - 1
                end = min(end, size - 1)
                if start >= size or start > end:
                    self.send_error(416)
                    return
                length = end - start + 1
                self.send_response(206)
                self.send_header("Content-Type", mime)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.send_header("Content-Length", str(length))
                self.end_headers()
                with path.open("rb") as f:
                    f.seek(start)
                    self.wfile.write(f.read(length))
            else:
                self.send_response(200)
                self.send_header("Content-Type", mime)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", str(size))
                self.end_headers()
                with path.open("rb") as f:
                    while chunk := f.read(1024 * 256):
                        self.wfile.write(chunk)
            return
        self.send_error(404)

    def do_POST(self):
        if self.path != "/upload":
            return self.send_error(404)
        try:
            content_type = self.headers.get("Content-Type", "")
            if "multipart/form-data" not in content_type.lower():
                return self.send_text(400, "Неправильний тип запиту.")
            body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            message = (
                f"Content-Type: {content_type}\r\n"
                "MIME-Version: 1.0\r\n\r\n"
            ).encode("utf-8") + body
            parsed = email.parser.BytesParser(policy=email.policy.default).parsebytes(message)
            item = None
            title = ""
            for part in parsed.iter_parts():
                field_name = part.get_param("name", header="content-disposition")
                if field_name == "video":
                    item = part
                elif field_name == "title":
                    title = (part.get_payload(decode=True) or b"").decode("utf-8", errors="replace").strip()[:100]
            if item is None:
                return self.send_text(400, "Вибери відеофайл.")
            original = Path(item.get_filename() or "").name
            if not original:
                return self.send_text(400, "Вибери відеофайл.")
            ext = Path(original).suffix.lower()
            if ext not in ALLOWED:
                return self.send_text(400, "Непідтримуваний формат. Використай MP4, WEBM, MOV або M4V.")
            safe = "".join(c for c in original if c.isalnum() or c in "._- ")[:100].strip()
            if not safe:
                safe = "video" + ext
            target = UPLOADS / safe
            stem, suffix, n = target.stem, target.suffix, 1
            while target.exists():
                target = UPLOADS / f"{stem}_{n}{suffix}"
                n += 1
            with target.open("wb") as out:
                out.write(item.get_payload(decode=True) or b"")

            # Зберігаємо назви окремо, щоб вони не губилися після перезапуску.
            try:
                titles = json.loads(METADATA_FILE.read_text(encoding="utf-8")) if METADATA_FILE.exists() else {}
            except (OSError, json.JSONDecodeError):
                titles = {}
            titles[target.name] = title or target.stem
            METADATA_FILE.write_text(
                json.dumps(titles, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()
        except Exception as exc:
            self.send_text(500, "Помилка завантаження: " + html.escape(str(exc)))

    def log_message(self, fmt, *args):
        print("[OneTik] " + (fmt % args))

def main():
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    url = f"http://{HOST}:{PORT}"
    print("OneTik запущено на", url)
    print("Сервер готовий приймати підключення.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nOneTok зупинено.")
    finally:
        server.server_close()

if __name__ == "__main__":
    main()
