# Download integrity

1. **Pinned revision.** Details come from `/api/models/{repo}/revision/{rev}?blobs=true`; the download uses the
   40-character commit it returns, never `main`, so files cannot change during or after the download.
2. **HTTPS to huggingface.co only.** Redirects must stay on HTTPS; the token is dropped when the host changes
   (files are served from a CDN). Other hosts and plain HTTP are refused.
3. **Disk space.** Free space must exceed the remaining bytes plus 2 GB before starting.
4. **Staging.** Files go to `models/.partial/…`; nothing in `models/` is touched until everything is verified.
5. **Resume.** A paused or interrupted file continues with an HTTP `Range` request. If the server does not answer
   `206`, that file restarts from zero. Up to 6 attempts per file with exponential backoff and jitter; `429` and `5xx`
   are retried, `401/403/404` are not.
6. **Verification of every file.** Size must match. Large files: SHA-256 must equal the LFS `sha256` published in the
   repository at that commit. Small files: git blob SHA-1 must equal the published blob id. Safetensors headers are
   parsed and the data length checked; JSON files must parse. A mismatch deletes the file and fails the download.
7. **Atomic promotion.** One `os.replace` moves the verified folder into place.
8. **Test answer.** The model is loaded in a separate process under the GPU lock and asked for a one-word reply; only
   then is it `READY`.

What this proves: the files are exactly what the repository published at that commit. What it does not prove: who
published them. Hugging Face checksums are not publisher signatures, and the app does not claim otherwise.

Tested offline with crafted files (`tests/test_models.py`: corrupt shard, truncated and padded safetensors, wrong blob
id, refused hosts) and with real downloads (see CUSTOMER_INSTALL_TESTS.md).
