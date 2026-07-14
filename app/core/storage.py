import uuid

import boto3
from botocore.config import Config

from app.core.config import settings

_r2_client = boto3.client(
    "s3",
    endpoint_url=settings.r2_endpoint_url,
    aws_access_key_id=settings.r2_access_key_id,
    aws_secret_access_key=settings.r2_secret_access_key,
    config=Config(
        signature_version="s3v4",
        request_checksum_calculation="when_required",
        response_checksum_validation="when_required",
    ),
    region_name="auto"
)

PRESIGNED_URL_EXPIRATION = settings.presigned_url_expiration

# R2 object key for resume upload
def generate_upload_key(user_id: int, filename: str) -> str:
    unique_id = uuid.uuid4()
    upload_key = f"resumes/{user_id}/{unique_id}/{filename}"
    return upload_key

# Presigned PUT URL for frontend upload
def create_presigned_upload_url(key: str) -> str:
    return _r2_client.generate_presigned_url(
        "put_object",
        Params={
            "Bucket": settings.r2_bucket_name,
            "Key": key,
            "ContentType": "application/pdf"
        },
        ExpiresIn=PRESIGNED_URL_EXPIRATION
    )

def download_bytes(key: str) -> bytes:
    response = _r2_client.get_object(Bucket=settings.r2_bucket_name, Key=key)
    return response["Body"].read()

def create_presigned_download_url(key: str) -> str:
    return _r2_client.generate_presigned_url(
        "get_object",
        Params={
            "Bucket": settings.r2_bucket_name,
            "Key": key,
        },
        ExpiresIn=PRESIGNED_URL_EXPIRATION
    )

def delete_object(key: str) -> None:
    _r2_client.delete_object(
        Bucket=settings.r2_bucket_name,
        Key=key
    )

def delete_objects(keys: list[str]) -> None:
    # S3/R2 has no "delete a folder/prefix" call, but delete_objects removes up to
    # 1000 keys per request, so batching avoids one round-trip per file.
    for start in range(0, len(keys), 1000):
        chunk = keys[start:start + 1000]
        _r2_client.delete_objects(
            Bucket=settings.r2_bucket_name,
            Delete={"Objects": [{"Key": k} for k in chunk], "Quiet": True},
        )