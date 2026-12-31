# Verification, Processing, Serving and Cleanup

## Pipeline

```
client PUT -> bucket (private, "incoming/" prefix)
          -> storage event (S3 EventBridge/SQS, Azure Event Grid BlobCreated, GCS Pub/Sub finalize)
          -> verifier worker: size, checksum, magic bytes, policy -> malware scan
                -> clean:    copy/move to "ready/", status=ready, emit file.ready
                -> infected: move to quarantine bucket (no read access for the app), status=rejected, alert
          -> processors on file.ready: thumbnails, transcoding, OCR, indexing (write derived keys, never overwrite the original)
```

Events are at least once and can arrive before `complete` returns: make the verifier idempotent (keyed by object key
plus ETag/version) and let both the event and the complete call move the row forward.

## Checksums

| Provider | Per part / block | Whole object |
|----------|------------------|--------------|
| S3 | `x-amz-checksum-sha256` / `crc32c` / `crc64nvme` per part, `Content-MD5` | Composite checksum on complete; CRC64NVME full-object checksum is computed by default on new uploads |
| Azure Blob | `Content-MD5` or `x-ms-content-crc64` per block | `x-ms-blob-content-md5` set on commit (compute client-side for block uploads) |
| GCS | `x-goog-hash: crc32c=...,md5=...` | `crc32c` (always) and `md5Hash` (non-composite objects) in metadata |

Ask the client for a SHA-256 of the whole file when you need content-addressed dedup or tamper evidence; compare it in
the verifier against a hash computed from storage, not against the client's header alone.

## Type checking

- Read the first bytes and match signatures: PNG `89 50 4E 47`, JPEG `FF D8 FF`, PDF `%PDF-`, ZIP/Office `PK\x03\x04`,
  GIF `GIF87a`/`GIF89a`, WebP `RIFF....WEBP`. Libraries: `python-magic`/`puremagic`, `file-type` (Node),
  `http.DetectContentType` (Go, basic), Apache Tika (Java).
- Allow-list types; reject mismatches between declared and sniffed type.
- SVG and HTML can carry script: rasterise SVG or sanitise, and never serve either inline from the app's origin.
- Office files and PDFs can carry macros or exploits: scan, and for high-risk flows convert (PDF -> image, CDR tools).
- Decompression bombs: cap decoded pixels (Pillow `Image.MAX_IMAGE_PIXELS`), video duration and resolution, and archive
  expansion ratio and entry count before extracting.

## Malware scanning

| Option | Notes |
|--------|-------|
| Microsoft Defender for Storage (malware scanning) | On-upload scanning for Blob; results as blob index tags and Event Grid events; per-GB pricing |
| Amazon GuardDuty Malware Protection for S3 | Scans new objects in chosen buckets/prefixes; tags results; EventBridge events |
| Google Cloud | No native scanner; run ClamAV in Cloud Run on finalize events (Google publishes a reference architecture) |
| ClamAV / commercial engine in a worker | Works everywhere; keep signatures updated (freshclam), cap file size per scan |

Gate access on the scan result tag or the database status. Quarantine bucket: separate account/project where possible,
deny reads to app identities, keep for incident review, then expire.

## Serving files

| Need | Approach |
|------|----------|
| Private, per-user | Short signed GET URLs (1-15 min) generated after an authorization check |
| High traffic, private | CDN with signed URLs or signed cookies (CloudFront, Azure Front Door with token auth, Cloud CDN signed cookies) |
| Public assets | Separate public bucket/container for derived, approved assets only |
| Download with original name | `response-content-disposition=attachment; filename*=UTF-8''<encoded>` on the signed URL (S3 `ResponseContentDisposition`, Azure SAS `rscd`, GCS `response-content-disposition`) |

Serve user content from a separate domain (`usercontent.example.com`) so a malicious file never runs with the app's
cookies, and set `X-Content-Type-Options: nosniff`.

## Lifecycle and cleanup

| Leftover | Cleanup |
|----------|---------|
| Incomplete S3 multipart uploads (billed, invisible in listings) | Lifecycle rule `AbortIncompleteMultipartUpload` with `DaysAfterInitiation: 1-7` on the bucket |
| Incomplete GCS XML multipart uploads | Lifecycle action `AbortIncompleteMultipartUpload` with an `age` condition |
| Azure uncommitted blocks | Discarded automatically after 7 days |
| Pending upload rows never completed | Sweeper: `status='pending' AND expires_at < now()` -> abort provider upload, mark `aborted` |
| Rejected files | Quarantine retention (e.g. 30 days) then delete |
| Deleted files | Soft-delete row, delete object async; enable versioning only with a noncurrent-version expiry rule |

```json
{
  "Rules": [{
    "ID": "abort-incomplete-mpu",
    "Status": "Enabled",
    "Filter": {"Prefix": "incoming/"},
    "AbortIncompleteMultipartUpload": {"DaysAfterInitiation": 2}
  }]
}
```

## Quotas and abuse

- Enforce per-user/tenant storage quotas at session creation using declared size, and reconcile with actual size after
  upload (reject and delete when over).
- Rate-limit session creation; cap concurrent pending uploads per user.
- Log upload ID, user, key, size, sniffed type, scan result: it is the audit trail when a file causes an incident.
