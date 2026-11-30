"""MiniCloud: a deliberately simple local learning application."""
import io
import os
import secrets
import time
import uuid
from datetime import timedelta
from pathlib import Path
from urllib.parse import quote

import psycopg
from psycopg.rows import dict_row
from minio import Minio
from minio.error import S3Error
from flask import (Flask, abort, flash, jsonify, redirect, render_template,
                   request, send_file, session, url_for)
from werkzeug.exceptions import RequestEntityTooLarge

app = Flask(__name__)
app.secret_key = os.getenv('FLASK_SECRET_KEY', 'local-demo-only-change-me')
MAX_FILE = 25 * 1024 * 1024
app.config.update(MAX_CONTENT_LENGTH=MAX_FILE + 1024 * 1024,
                  SESSION_COOKIE_SAMESITE='Strict', SESSION_COOKIE_HTTPONLY=True)
DATABASE_URL = os.getenv('DATABASE_URL', 'postgresql://cloud:cloud-demo-password@localhost:5432/minicloud')


## Step 1: Initialize MinIO Bucket

BUCKET = os.getenv('MINIO_BUCKET', 'cloud-files')



ACCESS_KEY = os.getenv('MINIO_ACCESS_KEY', 'demo-admin')
SECRET_KEY = os.getenv('MINIO_SECRET_KEY', 'demo-minio-password')
# Fixed region: the public client can sign URLs without contacting
# localhost:9000 from inside the backend container
storage = Minio(os.getenv('MINIO_ENDPOINT', 'localhost:9000'),
                access_key=ACCESS_KEY, secret_key=SECRET_KEY, secure=False, region='us-east-1')
public_storage = Minio(os.getenv('MINIO_PUBLIC_ENDPOINT', 'localhost:9000'),
                       access_key=ACCESS_KEY, secret_key=SECRET_KEY, secure=False, region='us-east-1')


def db():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=5)


def initialize():
    for attempt in range(40):
        try:
            with db() as conn:
                conn.execute(Path(__file__).with_name('schema.sql').read_text(encoding='utf-8'))
            if not storage.bucket_exists(BUCKET):
                storage.make_bucket(BUCKET, location='us-east-1')
            return
        except Exception:
            if attempt == 39:
                raise
            app.logger.warning('Waiting for PostgreSQL and MinIO ...')
            time.sleep(2)


def files():
    with db() as conn:
        return conn.execute('SELECT * FROM files ORDER BY uploaded_at DESC').fetchall()


def find_file(file_id):
    with db() as conn:
        row = conn.execute('SELECT * FROM files WHERE id = %s', (file_id,)).fetchone()
    if row is None:
        abort(404)
    return row


@app.context_processor
def csrf_context():
    if 'csrf' not in session:
        session['csrf'] = secrets.token_hex(24)
    return {'csrf_token': session['csrf'], 'bucket': BUCKET}


def require_csrf():
    expected = session.get('csrf', '')
    if not expected or not secrets.compare_digest(expected, request.form.get('csrf_token', '')):
        abort(400, 'Invalid form. Please reload the page.')


@app.template_filter('size')
def readable_size(value):
    if value < 1024:
        return f'{value} B'
    if value < 1024 ** 2:
        return f'{value / 1024:.1f} KB'
    return f'{value / 1024 ** 2:.1f} MB'


@app.template_filter('date')
def readable_date(value):
    return value.strftime('%Y-%m-%d, %H:%M UTC')


@app.get('/')
def index():
    rows = files()
    return render_template('index.html', rows=rows, total=sum(r['size_bytes'] for r in rows))


@app.post('/upload')
def upload():
    require_csrf()
    item = request.files.get('file')
    if not item or not item.filename:
        flash('Please select a file.', 'error')
        return redirect(url_for('index'))


## Step 2: Upload to MinIO and store metadata in PostgreSQL

    # Display filename; a random key prevents collisions.
    name = item.filename.replace('\\', '/').rsplit('/', 1)[-1].strip()
    if not name or name in ('.', '..') or len(name) > 255 or any(ord(c) < 32 or ord(c) == 127 for c in name):
        flash('Invalid file name.', 'error')
        return redirect(url_for('index'))
    data = item.stream.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        raise RequestEntityTooLarge()
    file_id = uuid.uuid4()
    key = f'{file_id}/{name}'
    mime = item.mimetype or 'application/octet-stream'
    # 1. Send file contents to MinIO via the S3 API.
    storage.put_object(BUCKET, key, io.BytesIO(data), len(data), content_type=mime)
    # 2. Write only metadata to PostgreSQL.
    try:
        with db() as conn:
            conn.execute('''INSERT INTO files
                (id, original_name, object_key, content_type, size_bytes)
                VALUES (%s, %s, %s, %s, %s)''', (file_id, name, key, mime, len(data)))
    except Exception:
        # Best-effort cleanup if the SQL write fails.
        try:
            storage.remove_object(BUCKET, key)
        except Exception:
            app.logger.exception('Cleanup failed: %s', key)
        raise
    flash(f'"{name}" was stored in MinIO. Its metadata is in PostgreSQL.', 'success')
    return redirect(url_for('index'))


@app.get('/download/<uuid:file_id>')
def download(file_id):
    row = find_file(file_id)
    # SQL provides the key, MinIO provides the contents. Demo limit: 25 MB.
    response = storage.get_object(BUCKET, row['object_key'])
    try:
        data = response.read()
    finally:
        response.close()
        response.release_conn()
    return send_file(io.BytesIO(data), download_name=row['original_name'],
                     mimetype='application/octet-stream', as_attachment=True)


@app.get('/share/<uuid:file_id>')
def share(file_id):
    row = find_file(file_id)
    # The signature includes the host and expiration. No public bucket is required.
    link = public_storage.presigned_get_object(
        BUCKET, row['object_key'], expires=timedelta(seconds=60),
        response_headers={'response-content-type': 'application/octet-stream',
                          'response-content-disposition': "attachment; filename*=UTF-8''" + quote(row['original_name'], safe='')})
    return render_template('share.html', row=row, link=link)


@app.post('/delete/<uuid:file_id>')
def delete(file_id):
    require_csrf()
    # Lock the SQL row during concurrent deletion attempts.
    with db() as conn:
        row = conn.execute('SELECT * FROM files WHERE id = %s FOR UPDATE', (file_id,)).fetchone()
        if row is None:
            abort(404)
        storage.remove_object(BUCKET, row['object_key'])
        conn.execute('DELETE FROM files WHERE id = %s', (file_id,))
    flash(f'"{row["original_name"]}" was deleted from both storage systems.', 'success')
    return redirect(url_for('index'))


@app.get('/technik')
@app.get('/technical')
def technique():
    # Query both systems independently; no simulated data.
    rows = files()
    objects = list(storage.list_objects(BUCKET, recursive=True))
    sql_keys = {r['object_key'] for r in rows}
    s3_keys = {o.object_name for o in objects}
    return render_template('technique.html', rows=rows, objects=objects,
                           only_sql=sql_keys-s3_keys, only_s3=s3_keys-sql_keys)


@app.get('/health')
def health():
    try:
        with db() as conn:
            conn.execute('SELECT 1')
        if not storage.bucket_exists(BUCKET):
            raise RuntimeError('Bucket is missing')
        return jsonify(status='ok', postgres='ok', minio='ok')
    except Exception:
        return jsonify(status='unavailable'), 503


@app.errorhandler(413)
def too_large(_):
    return render_template('error.html', message='The file is too large. Maximum 25 MB per file.'), 413


@app.errorhandler(404)
def missing(_):
    return render_template('error.html', message='File or page not found.'), 404


@app.errorhandler(S3Error)
@app.errorhandler(psycopg.Error)
def storage_error(error):
    app.logger.exception('Storage error: %s', error)
    return render_template('error.html', message='A storage operation failed. Please check the Docker logs and technical view.'), 503


if __name__ == '__main__':
    initialize()
    app.run(host='0.0.0.0', port=8080, debug=False)
