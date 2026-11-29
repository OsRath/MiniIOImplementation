# MiniCloud – Hands-on MinIO Demo

A small English-language cloud application for a presentation about backends, databases and object storage. No performance comparison or external cloud accounts required.

## 1. Getting started (Windows, macOS or Linux)

**Requirements:** Docker Desktop with the Docker engine running, or Docker Engine with Compose v2. Internet access is needed for the initial build; the demo can then run offline using the built images. The MinIO build requires considerably more resources than the Python backend. Allow sufficient memory and disk space (recommended: at least 8 GB of host RAM and around 10 GB of free disk space).

1. Extract the ZIP archive and open the `minicloud` folder.
2. Open a terminal in this folder (where `compose.yaml` is located).
3. Run:

```sh
docker compose up --build -d
```

4. Run `docker compose ps` to check that all three services are `healthy`. Then open `http://localhost:8080` in your browser.

On the first run, MinIO is compiled from a pinned release of the official Community Edition source code. The former official community container images are no longer regularly provided, so the initial build may take longer. You do not need to install Python, PostgreSQL or Go on your host computer.

### Browser addresses

| Service | Address | Access |
|---|---|---|
| MiniCloud | http://localhost:8080 | No login (local demo) |
| Technical view | http://localhost:8080/technical | No login |
| MinIO Object Browser | http://localhost:9001 | Username `demo-admin`, password `demo-minio-password` |
| MinIO S3 API | http://localhost:9000 | Used by the application |
| Health status | http://localhost:8080/health | JSON health check |

PostgreSQL is accessible only within the Docker network. All three published ports are bound to 127.0.0.1. The demo is intended for your own computer, not public hosting.

## 2. Live demonstration (approximately 5 minutes)

**Preparation:** Build, start and test the project before your presentation. Sample files are provided in the `examples` folder. You can also use any PDF or image. On presentation day, start the existing containers without rebuilding if possible:

```sh
docker compose up -d --no-build
```

1. **Open MiniCloud:** Show the “My files” page and the empty file storage. Explain that the browser communicates with a Python backend connected to two storage systems.
2. **Upload a file:** Select `examples/sample.txt` and click “Upload”. The file appears in the table.
3. **Open the technical view:** Show the PostgreSQL record and the MinIO object. Both have the same object key. SQL contains only metadata; the actual file contents are stored in the MinIO bucket.
4. **Show MinIO separately:** Open the MinIO console and sign in. In the `cloud-files` bucket, find the object with the UUID prefix. This is the actual file. Do not delete it directly from the console, as the backend would then have a record pointing to a missing object.
5. **Test the download:** Go back to “My files” and click “Download”. The original file should be returned unchanged.
6. **Optional – Share:** Click “Share” to generate a URL signed for MinIO. Click “Test download” immediately. After 60 seconds, open the same link again: MinIO should reject the new download request. The bucket remains private. The link only works on your local computer.
7. **Delete:** Delete the file in MiniCloud and revisit the technical view. Both the SQL record and the object should be gone.

**Key takeaway:** PostgreSQL knows which files exist and where they are located. MinIO stores the actual files.

## 3. Architecture

```text
                Browser (HTML/CSS/JavaScript)
                           |
                         HTTP
                           |
                   Python / Flask
                   /            \
              SQL /              \ S3 API (MinIO SDK)
                 /                \
          PostgreSQL              MinIO
          files table             cloud-files bucket
          - ID / file name        - File contents
          - Size / date           - Object key
          - Object key            - Object metadata
```

**Upload:** The backend generates a UUID and uses it to create a unique object key, such as `uuid/sample.txt`. It sends the file bytes to MinIO through the S3 API, then inserts a metadata record into PostgreSQL.

**Download:** The UUID in the HTTP request identifies a SQL record. The backend reads its object key, retrieves the file using `get_object()` and returns it to the browser as a download.

**Share:** The backend uses the S3 SDK to sign a download URL for a specific object. The URL contains an expiration time and a signature. The browser can retrieve the file directly from MinIO without contacting the backend again.

**Delete:** The backend first deletes the object and then removes the metadata. A SQL transaction protects the database operation, but the two storage systems do not share a transaction. Failures can cause inconsistencies, which the technical view detects by comparing object keys.

## 4. Explaining the code

```text
minicloud/
├── compose.yaml              # Start all three services, volumes and ports
├── minio/Dockerfile          # Build MinIO from a pinned upstream release
├── backend/
│   ├── Dockerfile            # Python container
│   ├── requirements.txt      # Python libraries
│   ├── app.py                # Routes, SQL operations and MinIO SDK
│   ├── schema.sql            # Database table
│   ├── templates/            # Browser interface (Jinja/HTML)
│   └── static/               # CSS and JavaScript
├── examples/                 # Sample files for uploads
├── tests/smoke_test.py        # Optional end-to-end test
└── README.md                 # This guide
```

For the presentation, focus on `upload()`, `download()`, `delete()` and `technique()` in `backend/app.py`. The most important calls are `storage.put_object()`, `storage.get_object()`, `storage.remove_object()` and the SQL statements. The database schema in `schema.sql` deliberately has no column for binary file contents.

### Inspect PostgreSQL independently (optional)

```sh
docker compose exec postgres psql -U cloud -d minicloud -c "SELECT original_name, object_key, size_bytes FROM files;"
```

### HTTP routes

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Cloud interface and file list |
| POST | `/upload` | Store a file |
| GET | `/download/<uuid>` | Retrieve a file |
| GET | `/share/<uuid>` | Generate a signed link |
| POST | `/delete/<uuid>` | Delete the object and SQL record |
| GET | `/technical` | Inspect both storage systems |
| GET | `/health` | Check whether both services are available |

The original `/technik` route remains available for compatibility.

## 5. Testing and stopping the application

Optional: If Python 3 is installed on your computer, run the included test after the services have started. It checks health, upload, byte-for-byte download, the technical view, signed download and deletion. It creates its own test file and removes it at the end.

```sh
python tests/smoke_test.py
```

On Windows, you may need `py tests/smoke_test.py`; on macOS/Linux, use `python3 tests/smoke_test.py` if necessary.

**Stop (stored data is preserved):**

```sh
docker compose down
```

**Reset completely (WARNING: deletes all stored files and metadata):**

```sh
docker compose down -v
docker compose up -d --no-build
```

### Troubleshooting

- Docker is unavailable: start Docker Desktop and run `docker info`.
- The application does not open: run `docker compose ps` and `docker compose logs --tail=100 backend minio postgres`.
- A port is already in use: stop the other application using port 8080, 9000 or 9001. If you change the S3 port, update `MINIO_PUBLIC_ENDPOINT` as well. For the console, update `MINIO_BROWSER_REDIRECT_URL` and the HTML links.
- MinIO build fails: check internet connectivity, free disk space, Docker memory and the build output. The build downloads the official Go source code and its dependencies. If you already have a compatible MinIO image, you may replace `build: ./minio` in Compose with `image: <your-image>`. The image must support the configured server command; its health check may also need adjustment.
- Signed link is invalid: generate a new link, open it within 60 seconds, do not change `localhost:9000` in the URL, and check your system clock.

## 6. Intentional limitations

This is a single-user learning demo without user accounts, permission management, TLS, a production web server, backups or high availability. It uses fixed demo credentials and allows a maximum of 25 MiB per upload. Files are processed in memory for simplicity. Do not use it for sensitive data or as a production cloud system. The MinIO Community Edition is archived and no longer regularly maintained; use this setup locally for learning only. PostgreSQL and MinIO use separate persistent Docker volumes. A crash between SQL and S3 operations may cause inconsistencies. The technical view reports missing or extra object keys but does not automatically repair them.

### Sources and licenses

- MinIO Community Edition (AGPLv3): https://github.com/minio/minio – the Docker build uses the pinned upstream release `RELEASE.2025-10-15T17-29-55Z`, not a modified version of MinIO. Source code and license are available there.
- MinIO Python SDK: https://github.com/minio/minio-py
- PostgreSQL: https://www.postgresql.org/docs/
- Flask: https://flask.palletsprojects.com/

The ZIP contains all application source code and build configuration, but no prebuilt container images or third-party binaries.
