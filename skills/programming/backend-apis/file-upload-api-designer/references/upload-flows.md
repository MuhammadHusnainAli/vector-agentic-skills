# Upload Flows

## Data model

```sql
CREATE TABLE uploads (
  id            uuid PRIMARY KEY,
  tenant_id     uuid NOT NULL,
  owner_id      uuid NOT NULL,
  object_key    text NOT NULL UNIQUE,         -- server-chosen: {tenant}/{yyyy}/{mm}/{uuid}
  original_name text NOT NULL,                -- sanitised, display only
  content_type  text NOT NULL,                -- declared; re-checked after upload
  declared_size bigint NOT NULL,
  sha256        text,                         -- optional client checksum
  provider_upload_id text,                    -- S3 UploadId / GCS session URI / null for single PUT
  status        text NOT NULL DEFAULT 'pending', -- pending | uploaded | scanning | ready | rejected | aborted
  created_at    timestamptz NOT NULL DEFAULT now(),
  expires_at    timestamptz NOT NULL          -- pending rows past this are swept
);
```

## Single presigned PUT

### Python (boto3) in FastAPI

```python
import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated

import boto3
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

s3 = boto3.client("s3")
BUCKET = "uploads-private"
ALLOWED = {"image/png", "image/jpeg", "application/pdf"}
MAX_SIZE = 50 * 1024 * 1024

router = APIRouter(prefix="/v1/uploads", tags=["uploads"])


class CreateUpload(BaseModel):
    filename: str = Field(max_length=255)
    content_type: str
    size: int = Field(gt=0, le=MAX_SIZE)


class UploadTicket(BaseModel):
    upload_id: uuid.UUID
    url: str
    headers: dict[str, str]
    expires_at: datetime


@router.post("", status_code=201)
def create_upload(body: CreateUpload, user: CurrentUserDep) -> UploadTicket:
    if body.content_type not in ALLOWED:
        raise HTTPException(415, "unsupported content type")
    upload_id = uuid.uuid4()
    key = f"{user.tenant_id}/{datetime.now(UTC):%Y/%m}/{upload_id}"
    save_pending(upload_id, user, key, body)                  # row first, status=pending
    url = s3.generate_presigned_url(
        "put_object",
        Params={"Bucket": BUCKET, "Key": key, "ContentType": body.content_type,
                "ContentLength": body.size},                  # client must send the same type and length
        ExpiresIn=600,
    )
    return UploadTicket(upload_id=upload_id, url=url,
                        headers={"Content-Type": body.content_type},
                        expires_at=datetime.now(UTC) + timedelta(seconds=600))
```

The client sends `PUT url` with the same `Content-Type`; a different type fails the signature. Whether
`Content-Length` ends up in the signed headers depends on the SDK version, so always re-check the stored object's size
in the verifier (or use presigned POST, where `content-length-range` is enforced by S3). `CurrentUserDep` and
`save_pending` stand for your auth dependency and repository.

### Browser form with enforced limits: presigned POST

```python
post = s3.generate_presigned_post(
    Bucket=BUCKET, Key=key,
    Fields={"Content-Type": content_type},
    Conditions=[
        ["content-length-range", 1, MAX_SIZE],      # S3 rejects anything outside
        {"Content-Type": content_type},
    ],
    ExpiresIn=600,
)
# return post["url"] and post["fields"]; the browser posts a multipart form with the fields and then the file
```

### Node.js (AWS SDK v3, Express or Fastify)

```ts
import { S3Client, PutObjectCommand } from "@aws-sdk/client-s3";
import { getSignedUrl } from "@aws-sdk/s3-request-presigner";

const s3 = new S3Client({});
const url = await getSignedUrl(
  s3,
  new PutObjectCommand({ Bucket: BUCKET, Key: key, ContentType: contentType, ContentLength: size }),
  { expiresIn: 600 },
);
```

### Go (aws-sdk-go-v2)

```go
presigner := s3.NewPresignClient(client)
req, err := presigner.PresignPutObject(ctx, &s3.PutObjectInput{
    Bucket: aws.String(bucket), Key: aws.String(key),
    ContentType: aws.String(contentType), ContentLength: aws.Int64(size),
}, s3.WithPresignExpires(10*time.Minute))
// req.URL, req.SignedHeader
```

### Java / Spring (AWS SDK v2)

```java
PutObjectRequest put = PutObjectRequest.builder()
    .bucket(bucket).key(key).contentType(contentType).contentLength(size).build();
PresignedPutObjectRequest p = presigner.presignPutObject(PutObjectPresignRequest.builder()
    .signatureDuration(Duration.ofMinutes(10)).putObjectRequest(put).build());
return new UploadTicket(id, p.url().toString(), p.signedHeaders());
```

### Azure Blob: user-delegation SAS

User-delegation SAS is signed with an Entra ID key obtained by the app's managed identity, so no account key exists in
the app. The identity needs `Storage Blob Delegator` on the account plus a data role (`Storage Blob Data Contributor`)
on the container.

```python
from datetime import UTC, datetime, timedelta

from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobSasPermissions, BlobServiceClient, generate_blob_sas

service = BlobServiceClient("https://<account>.blob.core.windows.net", credential=DefaultAzureCredential())

def upload_sas(container: str, blob_name: str) -> str:
    now = datetime.now(UTC)
    key = service.get_user_delegation_key(now - timedelta(minutes=5), now + timedelta(hours=1))  # cache ~1 h
    sas = generate_blob_sas(
        account_name=service.account_name, container_name=container, blob_name=blob_name,
        user_delegation_key=key,
        permission=BlobSasPermissions(create=True, write=True),  # no read, no delete
        start=now - timedelta(minutes=5), expiry=now + timedelta(minutes=10),
    )
    return f"https://{service.account_name}.blob.core.windows.net/{container}/{blob_name}?{sas}"
```

Client: `PUT <url>` with `x-ms-blob-type: BlockBlob` for up to 5000 MiB in one request. SAS cannot bind content length,
so check `size` from the `BlobCreated` event or a properties call before accepting the file.

### Google Cloud Storage: V4 signed URL

```python
from datetime import timedelta
from google.cloud import storage

blob = storage.Client().bucket(BUCKET).blob(key)
url = blob.generate_signed_url(version="v4", expiration=timedelta(minutes=10), method="PUT",
                               content_type=content_type)
```

With `x-goog-content-length-range` in the signed headers, GCS rejects bodies outside the range.

## Multipart / block uploads

### S3 multipart session

```python
def start_multipart(key: str, content_type: str, size: int, part_size: int):
    mpu = s3.create_multipart_upload(Bucket=BUCKET, Key=key, ContentType=content_type,
                                     ChecksumAlgorithm="SHA256")
    parts = []
    for n in range(1, -(-size // part_size) + 1):            # ceil division
        url = s3.generate_presigned_url("upload_part", ExpiresIn=900, Params={
            "Bucket": BUCKET, "Key": key, "UploadId": mpu["UploadId"], "PartNumber": n})
        parts.append({"number": n, "url": url})
    return mpu["UploadId"], parts

def complete_multipart(key: str, upload_id: str, parts: list[dict]):
    s3.complete_multipart_upload(
        Bucket=BUCKET, Key=key, UploadId=upload_id,
        MultipartUpload={"Parts": [{"PartNumber": p["number"], "ETag": p["etag"],
                                    "ChecksumSHA256": p["checksum"]} for p in sorted(parts, key=lambda p: p["number"])]},
    )
```

- The browser reads the `ETag` response header from each part PUT: the bucket CORS rule must `ExposeHeaders: ["ETag"]`.
- For thousands of parts, return URLs in pages (`GET /v1/uploads/{id}/parts?from=101`) instead of all at once.
- Calling complete twice: the second call fails with `NoSuchUpload`; treat it as success when the upload row is already
  `uploaded` (idempotent complete).
- Abort on `DELETE /v1/uploads/{id}` with `abort_multipart_upload`, and keep the lifecycle rule as a safety net.

### Azure block blobs

1. Client splits the file and sends `PUT <blob-url>?comp=block&blockid=<base64 id>&<sas>` for each block. Block IDs
   must be Base64 strings of equal length per blob (e.g. `base64(f"{n:08d}")`).
2. Client (or server) commits with `Put Block List` listing the IDs in order; only then does the blob exist.
3. Uncommitted blocks are discarded automatically after 7 days.

The Azure SDKs (`upload_blob(..., max_concurrency=8)`, `BlockBlobClient.uploadData`) do this for you when the client
can use the SDK with a SAS URL.

### GCS resumable and tus

- GCS: the server calls `blob.create_resumable_upload_session(content_type=..., size=...)` and returns the session URI.
  The client sends chunks (multiples of 256 KiB) with `Content-Range`, and asks for the committed offset with an empty
  `PUT` plus `Content-Range: bytes */<size>` after a failure. Session URIs are bearer credentials valid for a week:
  treat them like signed URLs.
- tus (open protocol, `tus-js-client`, `tusd`, Uppy): `POST` creates an upload, `PATCH` appends at `Upload-Offset`,
  `HEAD` returns the offset to resume. Good when you can't use provider-specific multipart from the client, or need
  resume across devices. `tusd` can store into S3, Azure or GCS.

## Through-the-API uploads (small files)

```python
from fastapi import APIRouter, UploadFile

small = APIRouter(prefix="/v1/avatars", max_body_size=5 * 1024 * 1024)   # FastAPI 0.164+: 413 above 5 MiB

@small.post("", status_code=201)
async def upload_avatar(file: UploadFile, user: CurrentUserDep) -> FileOut:
    head = await file.read(16)
    if not sniff_image(head):
        raise HTTPException(415, "not a PNG or JPEG")
    await file.seek(0)
    return await store_avatar(user, file)        # stream to storage, never read() the whole file
```

Also cap the body at the edge (nginx `client_max_body_size`, Azure Front Door/App Gateway, ALB has no body cap so the
app must enforce it). Express: `multer({ limits: { fileSize, files: 1 } })`; Spring: `spring.servlet.multipart.max-file-size`.
