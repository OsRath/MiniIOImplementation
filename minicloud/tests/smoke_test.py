"""Optional live test against a running MiniCloud instance. Python standard library only."""
import html
import http.cookiejar
import json
import re
import urllib.parse
import urllib.request
import uuid

BASE = 'http://localhost:8080'
client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

def read(path, data=None, headers=None):
    url = path if path.startswith('http') else BASE + path
    with client.open(urllib.request.Request(url, data=data, headers=headers or {}), timeout=20) as response:
        return response.read()

def main():
    assert json.loads(read('/health'))['status'] == 'ok'
    page = read('/').decode()
    token = re.search(r'name="csrf_token" value="([a-f0-9]+)"', page).group(1)
    name = f'smoke-{uuid.uuid4().hex}.txt'
    content = b'MiniCloud smoke test\n'
    boundary = uuid.uuid4().hex
    parts = (f'--{boundary}\r\nContent-Disposition: form-data; name="csrf_token"\r\n\r\n{token}\r\n'
             f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
             'Content-Type: text/plain\r\n\r\n').encode() + content + f'\r\n--{boundary}--\r\n'.encode()
    uploaded = read('/upload', parts, {'Content-Type': f'multipart/form-data; boundary={boundary}'}).decode()
    row = re.search(r'<tr data-file="' + re.escape(name) + r'">(.*?)</tr>', uploaded, re.S)
    assert row, 'Upload does not appear in the list'
    file_id = re.search(r'/download/([a-f0-9-]+)', row.group(1)).group(1)
    try:
        assert read('/download/' + file_id) == content
        tech = read('/technical').decode()
        assert tech.count(name) >= 3 and file_id in tech, 'Metadata or object is missing'
        share = read('/share/' + file_id).decode()
        link = html.unescape(re.search(r'<textarea[^>]+>(.*?)</textarea>', share, re.S).group(1))
        assert urllib.parse.parse_qs(urllib.parse.urlparse(link).query)['X-Amz-Expires'] == ['60']
        assert read(link) == content
        print('OK: Health, upload, download, technical view and signed link.')
    finally:
        read('/delete/' + file_id, urllib.parse.urlencode({'csrf_token': token}).encode(), {'Content-Type': 'application/x-www-form-urlencoded'})
    assert name not in read('/').decode()
    assert name not in read('/technical').decode()
    print('OK: Deletion from PostgreSQL and MinIO.')

if __name__ == '__main__':
    main()
