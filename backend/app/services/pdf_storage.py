import json
from contextlib import closing
from datetime import datetime
from uuid import UUID

import boto3
import magic
import pyclamd
from arq.connections import RedisSettings, create_pool
from botocore.config import Config
from botocore.exceptions import ClientError

from app.config import settings
from app.services.pdf_parser import MAX_PDF_SIZE

QUEUE_NAME = "antispend:pdf"


def serialize_job(payload: dict) -> bytes:
    return json.dumps(payload, separators=(",", ":")).encode()


def object_key(job_id: UUID) -> str:
    return f"statements/{job_id}.pdf"


def verify_pdf(content: bytes) -> None:
    if magic.from_buffer(content, mime=True) != "application/pdf":
        raise ValueError("Файл не является PDF")
    scanner = pyclamd.ClamdNetworkSocket(settings.CLAMAV_HOST, settings.CLAMAV_PORT, timeout=6)
    if scanner.scan_stream(content):
        raise ValueError("Антивирус отклонил файл")


def s3_client():
    if not settings.S3_ACCESS_KEY_ID or not settings.S3_SECRET_ACCESS_KEY:
        raise RuntimeError("S3 credentials are required for PDF import")
    return boto3.client(
        "s3",
        endpoint_url=settings.S3_ENDPOINT_URL,
        aws_access_key_id=settings.S3_ACCESS_KEY_ID,
        aws_secret_access_key=settings.S3_SECRET_ACCESS_KEY,
        region_name=settings.S3_REGION,
        config=Config(
            connect_timeout=3,
            read_timeout=8,
            retries={"total_max_attempts": 2},
            s3={"addressing_style": "path"},
        ),
    )


def upload_object(key: str, content: bytes) -> None:
    with closing(s3_client()) as s3:
        try:
            s3.head_bucket(Bucket=settings.S3_BUCKET)
        except ClientError as exc:
            if exc.response["Error"]["Code"] not in {"404", "NoSuchBucket", "NotFound"}:
                raise
            try:
                params = {"Bucket": settings.S3_BUCKET}
                if settings.S3_REGION != "us-east-1":
                    params["CreateBucketConfiguration"] = {"LocationConstraint": settings.S3_REGION}
                s3.create_bucket(**params)
            except ClientError as creation:
                if creation.response["Error"]["Code"] != "BucketAlreadyOwnedByYou":
                    raise
        s3.put_object(Bucket=settings.S3_BUCKET, Key=key, Body=content, ContentType="application/pdf")


def download_object(key: str) -> bytes:
    with closing(s3_client()) as s3:
        response = s3.get_object(Bucket=settings.S3_BUCKET, Key=key)
        with closing(response["Body"]) as body:
            data = body.read(MAX_PDF_SIZE + 1)
    if len(data) > MAX_PDF_SIZE:
        raise ValueError("PDF больше 5 МБ")
    return data


def delete_object(key: str) -> None:
    with closing(s3_client()) as s3:
        s3.delete_object(Bucket=settings.S3_BUCKET, Key=key)


def purge_expired_objects(cutoff: datetime) -> None:
    with closing(s3_client()) as s3:
        pages = s3.get_paginator("list_objects_v2").paginate(Bucket=settings.S3_BUCKET, Prefix="statements/")
        try:
            for page in pages:
                for item in page.get("Contents", []):
                    if item["LastModified"] <= cutoff:
                        s3.delete_object(Bucket=settings.S3_BUCKET, Key=item["Key"])
        except ClientError as exc:
            if exc.response["Error"]["Code"] != "NoSuchBucket":
                raise


async def enqueue_pdf(job_id: UUID, key: str) -> None:
    redis = await create_pool(
        RedisSettings.from_dsn(settings.REDIS_URL),
        default_queue_name=QUEUE_NAME,
        job_serializer=serialize_job,
        job_deserializer=json.loads,
    )
    try:
        await redis.enqueue_job("parse_pdf", str(job_id), key, _job_id=f"pdf:{job_id}", _expires=86400)
    finally:
        await redis.aclose()
