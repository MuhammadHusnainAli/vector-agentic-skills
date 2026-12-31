---
name: file-upload-api-designer
description: "Design file upload APIs that scale and stay safe: direct-to-storage uploads with S3 presigned PUT/POST, Azure Blob user-delegation SAS and GCS signed URLs instead of streaming bytes through the app, upload sessions (create, upload parts, complete) with idempotency, S3 multipart (5 MiB-5 GiB parts, 10,000 parts, 48.8 TiB objects), Azure block blobs (4000 MiB blocks, 50,000 blocks) and GCS resumable uploads or tus, checksums (Content-MD5, x-amz-checksum-sha256, CRC64), size and type limits at the proxy, app (FastAPI max_body_size and form_limits) and signature, content sniffing, malware scanning with a quarantine bucket, event-driven image and document processing, download URLs and CDN, lifecycle cleanup of abandoned multipart uploads, and filename and path-traversal safety. Ships upload_part_plan.py, which picks a valid part or block size, counts parts and estimates upload time per provider. Use when adding uploads, large-file or resumable uploads, presigned URLs or SAS tokens, or reviewing an upload endpoint."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# File Upload API Designer

The upload endpoint that reads the whole file into the app server works in the demo and falls over in production.
Workers sit blocked on slow mobile uplinks, memory spikes with every 2 GB video, the load balancer cuts requests at 60
seconds, and a failed upload at 95% starts over. The pattern that scales is to keep bytes off the API: the API
authorizes and records the upload, then hands the client a short-lived signed URL to send the bytes straight to object
storage. Large files go up in parts that can be retried one by one, and processing happens after storage emits an event.
This skill designs that flow end to end, including the limits each provider enforces and the security checks the
signature alone does not cover.

## Trigger Conditions

Activate this skill when the user:
- Adds file, image, video or document uploads to an API or app
- Needs large-file, resumable or parallel uploads (multipart, block blobs, tus)
- Generates presigned URLs, SAS tokens or signed URLs, or reviews their scope and expiry
- Sees upload timeouts, memory spikes, 413 errors or abandoned partial uploads
- Needs virus scanning, thumbnails or document processing after upload

Endpoint shape and errors: [rest-api-endpoint-designer](../rest-api-endpoint-designer/SKILL.md),
[api-error-response-designer](../api-error-response-designer/SKILL.md). Retried completes:
[idempotency-key-designer](../idempotency-key-designer/SKILL.md). FastAPI body limits and `UploadFile`:
[fastapi-api-designer](../../fastapi/fastapi-api-designer/SKILL.md). Azure identity for SAS:
[azure-identity-rbac-designer](../../../cloud/azure/azure-identity-rbac-designer/SKILL.md).

## Choose the Flow

| File size / need | Flow | Why |
|------------------|------|-----|
| Small (< 10 MB), few per minute, needs inline validation | Through the API (multipart/form-data) with a hard body limit | Simplest; acceptable when bounded |
| Up to a few GB, browser or mobile | Presigned single PUT (S3, Azure SAS, GCS signed URL) | No app bandwidth; one request |
| Browser form posting with server-enforced size/type | S3 presigned POST with a policy (`content-length-range`, `Content-Type` starts-with) | Storage enforces the limits |
| Large (> 100 MB), flaky networks, parallel speed | Multipart / block upload with per-part signed URLs | Retry one part, not the file |
| Pause and resume across app restarts | GCS resumable session, tus, or a stored multipart upload ID | Resume from the server-confirmed offset |

## Upload Session API

```
POST   /v1/uploads                    {filename, content_type, size, sha256?}  Idempotency-Key: ...
  -> 201 {upload_id, key, part_size, parts: [{number, url, expires_at}], complete_url}
PUT    <signed url per part>          (client -> storage directly; storage returns ETag / block ID)
POST   /v1/uploads/{id}/complete      {parts: [{number, etag, checksum}]}
  -> 200 {file_id, status: "scanning"}     (or 202 + webhook/poll when processing is async)
DELETE /v1/uploads/{id}               abort: AbortMultipartUpload / discard uncommitted blocks
GET    /v1/files/{file_id}            {status: scanning|ready|rejected, download_url?}
```

| Rule | Why |
|------|-----|
| The server picks the object key (`tenant/{id}/{uuid}`); the filename is metadata only | Stops path traversal, overwrites and enumeration |
| Record the upload row before signing (`pending`), mark `uploaded` on complete or on the storage event | Orphans and quotas stay accountable |
| Sign for exactly one key, one method, the declared content type and length where the provider allows | A leaked URL can't write anything else |
| Expiry 5-15 minutes per URL; re-sign parts on demand for long uploads | Short blast radius |
| Complete is idempotent: the same parts list returns the same file | Clients retry after timeouts |
| Verify size, checksum and type after upload, from storage, not from the client's claim | The client controls every header it sent |
| Files are unusable until scanned (`scanning` -> `ready` / `rejected`) | Malware never reaches other users |

## Provider Limits

| Provider | Part / block size | Max parts | Max object | Single request |
|----------|-------------------|-----------|------------|----------------|
| Amazon S3 | 5 MiB - 5 GiB (last part any size) | 10,000 | 48.8 TiB (50 TB since Dec 2025; GovCloud 5 TiB) | PUT up to 5 GiB |
| Azure Blob (block blob, API 2019-12-12+) | up to 4000 MiB | 50,000 blocks | ~190.7 TiB | Put Blob up to 5000 MiB |
| Google Cloud Storage | XML multipart 5 MiB - 5 GiB; resumable chunks in multiples of 256 KiB | 10,000 | 5 TiB | 5 TiB (resumable recommended > 8 MiB) |

Run `scripts/upload_part_plan.py` to choose a part size: too small runs out of parts, too large makes every retry
expensive.

## Workflow

```
1. SIZE      -> expected and maximum file sizes, client networks, files per minute
2. FLOW      -> through-API vs presigned single PUT vs multipart (table above)
3. PARTS     -> python scripts/upload_part_plan.py --size <max> --provider <p> --bandwidth-mbps <uplink>
4. API       -> upload session endpoints, idempotent complete, abort, status (references/upload-flows.md)
5. SIGN      -> presigned/SAS/signed URL with key, method, type, length and short expiry bound in
6. VERIFY    -> storage event -> size/checksum/magic-byte check -> malware scan -> ready or quarantine
7. PROCESS   -> thumbnails, transcoding, OCR from the event, writing derived files to separate keys
8. SERVE     -> private bucket, signed download URLs or CDN with signed cookies, Content-Disposition
9. CLEAN     -> lifecycle rule to abort incomplete multipart uploads, expire pending rows, quarantine retention
```

## Security Checklist

| Check | Detail |
|-------|--------|
| Private buckets/containers only | Public access blocked at account level; reads through signed URLs or CDN |
| User-delegation SAS on Azure, not account-key SAS | Signed with Entra ID, revocable, scoped to the container/blob, max 7 days (use minutes) |
| Bind constraints into the signature | S3 POST policy `content-length-range`; signed `Content-Type`; S3 checksum header in the signature |
| Content sniffing | Check magic bytes server-side; never trust the extension or `Content-Type` alone |
| Dangerous types | Block or convert HTML, SVG, XML; serve user files from a separate domain with `Content-Disposition: attachment` |
| Filenames | Normalise Unicode, strip path separators and control characters, cap length; store original name as metadata |
| Image bombs and archives | Cap decoded pixels (decompression bombs) and archive expansion ratio before processing |
| Scan before use | Defender for Storage malware scanning, GuardDuty Malware Protection for S3, or ClamAV in a worker; quarantine on detection |

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| FU001 | high | Large files streamed through app servers with no body limit (memory, timeouts, DoS) |
| FU002 | high | Client-supplied filename or path used as the storage key (traversal, overwrite) |
| FU003 | high | Public bucket/container or long-lived signed URLs (hours/days) for uploads |
| FU004 | high | Uploaded files served or processed before validation and malware scanning |
| FU005 | medium | Signed URL does not bind content type/length; no server-side size check after upload |
| FU006 | medium | Large uploads without multipart/resume; one failure restarts the whole file |
| FU007 | medium | No lifecycle rule for incomplete multipart uploads or uncommitted blocks (silent storage cost) |
| FU008 | medium | Complete endpoint not idempotent; retries create duplicate files |
| FU009 | low | No checksum verification (Content-MD5, x-amz-checksum-*, CRC64) end to end |
| FU010 | low | User files served from the main app origin without `Content-Disposition` or `nosniff` |

## Output

The chosen flow with reasons, API contract for the upload session, signing code for the provider and stack, part size
plan from the script, verification and scanning pipeline, serving strategy, lifecycle rules, and review findings.

## Scripts

```bash
python scripts/upload_part_plan.py --size 12GiB --provider s3
python scripts/upload_part_plan.py --size 2TiB --provider azure-blob --bandwidth-mbps 1000 --parallel 8
python scripts/upload_part_plan.py --size 600GiB --provider s3 --part-size 32MiB   # evaluate a chosen part size
python scripts/upload_part_plan.py --size 1GiB --provider gcs --part-size 8MiB --json
```
Sizes accept B, KB/MB/GB/TB (decimal) and KiB/MiB/GiB/TiB (binary). Exit codes: 0 valid plan, 1 impossible or risky
configuration (UPL001-UPL005), 2 bad input.

## Additional Resources

| File | Content |
|------|---------|
| [upload-flows.md](references/upload-flows.md) | Presigned PUT/POST, Azure user-delegation SAS, GCS signed URLs, multipart session code (FastAPI, Express, Go, Spring), tus and resumable uploads |
| [verification-and-processing.md](references/verification-and-processing.md) | Checksums, magic-byte sniffing, malware scanning and quarantine, event-driven processing, serving and CDN, lifecycle cleanup |
