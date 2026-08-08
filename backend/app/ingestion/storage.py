"""S3-compatible object storage for source documents. Works against real AWS
S3 or any S3-compatible endpoint (MinIO, etc.) by setting S3_ENDPOINT_URL."""
import uuid

import boto3

from app.config import get_settings

settings = get_settings()


def _client():
    return boto3.client(
        "s3",
        endpoint_url=settings.S3_ENDPOINT_URL,
        aws_access_key_id=settings.S3_ACCESS_KEY,
        aws_secret_access_key=settings.S3_SECRET_KEY,
        region_name=settings.S3_REGION,
    )


def put_document(tenant_id: str, filename: str, content: bytes) -> str:
    """Stores the original, unmodified document and returns its S3 key.
    Documents are never overwritten or mutated after upload."""
    key = f"{tenant_id}/{uuid.uuid4()}/{filename}"
    _client().put_object(Bucket=settings.S3_BUCKET, Key=key, Body=content, ServerSideEncryption="AES256")
    return key


def get_document(key: str) -> bytes:
    resp = _client().get_object(Bucket=settings.S3_BUCKET, Key=key)
    return resp["Body"].read()


def presigned_url(key: str, expires_in: int = 3600) -> str:
    return _client().generate_presigned_url(
        "get_object", Params={"Bucket": settings.S3_BUCKET, "Key": key}, ExpiresIn=expires_in
    )
