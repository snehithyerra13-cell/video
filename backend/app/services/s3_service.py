import boto3
from botocore.client import Config
from botocore.exceptions import ClientError
from app.core.config import settings
from app.core.logger import logger
import os
import shutil

class S3Service:
    def __init__(self):
        self.use_local = False
        self.local_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "uploads"))
        
        try:
            self.s3_client = boto3.client(
                "s3",
                endpoint_url=settings.S3_ENDPOINT_URL,
                aws_access_key_id=settings.S3_ACCESS_KEY,
                aws_secret_access_key=settings.S3_SECRET_KEY,
                region_name=settings.S3_REGION_NAME,
                config=Config(signature_version="s3v4")
            )
            self.bucket = settings.S3_BUCKET_NAME
            self._ensure_bucket_exists()
        except Exception as e:
            logger.warning(
                f"Could not initialize S3 Client: {e}. "
                "Configuring local filesystem fallback storage."
            )
            self.use_local = True
            os.makedirs(self.local_dir, exist_ok=True)

    def _ensure_bucket_exists(self):
        """Creates the bucket if it does not exist (useful for local MinIO setup)."""
        try:
            try:
                self.s3_client.head_bucket(Bucket=self.bucket)
            except ClientError:
                # For local MinIO / standard S3 bucket creation
                self.s3_client.create_bucket(Bucket=self.bucket)
                logger.info(f"S3 Bucket '{self.bucket}' created successfully.")
        except Exception as e:
            logger.warning(
                f"Could not connect to S3/MinIO to verify bucket '{self.bucket}': {e}. "
                "Falling back to local filesystem storage (uploads/)."
            )
            self.use_local = True
            os.makedirs(self.local_dir, exist_ok=True)


    def generate_presigned_upload_url(self, object_key: str, expires_in: int = 3600) -> str:
        if self.use_local:
            # Return relative API path for local uploads. Relative path handles host:port automatically.
            return f"/api/videos/upload-local?key={object_key}"
            
        try:
            url = self.s3_client.generate_presigned_url(
                ClientMethod="put_object",
                Params={
                    "Bucket": self.bucket,
                    "Key": object_key,
                },
                ExpiresIn=expires_in,
            )
            return url
        except Exception as e:
            logger.error(f"Error generating presigned upload URL: {e}")
            raise e

    def generate_presigned_download_url(self, object_key: str, expires_in: int = 3600) -> str:
        if self.use_local:
            return f"/uploads/{object_key}"
            
        try:
            url = self.s3_client.generate_presigned_url(
                ClientMethod="get_object",
                Params={
                    "Bucket": self.bucket,
                    "Key": object_key,
                },
                ExpiresIn=expires_in,
            )
            return url
        except Exception as e:
            logger.error(f"Error generating presigned download URL: {e}")
            return f"{settings.S3_ENDPOINT_URL}/{self.bucket}/{object_key}"

    def download_file(self, object_key: str, local_path: str):
        if self.use_local:
            src_path = os.path.join(self.local_dir, object_key.replace("/", os.sep))
            if not os.path.exists(src_path):
                raise FileNotFoundError(f"Local file not found: {src_path}")
            os.makedirs(os.path.dirname(local_path), exist_ok=True)
            shutil.copy(src_path, local_path)
            logger.info(f"Downloaded local file {object_key} to {local_path}")
            return

        try:
            self.s3_client.download_file(self.bucket, object_key, local_path)
            logger.info(f"Downloaded S3 key {object_key} to {local_path}")
        except Exception as e:
            logger.error(f"Error downloading file {object_key}: {e}")
            raise e

    def upload_file(self, local_path: str, object_key: str, content_type: str = "binary/octet-stream"):
        if self.use_local:
            dest_path = os.path.join(self.local_dir, object_key.replace("/", os.sep))
            os.makedirs(os.path.dirname(dest_path), exist_ok=True)
            shutil.copy(local_path, dest_path)
            logger.info(f"Uploaded local file to {dest_path}")
            return

        try:
            self.s3_client.upload_file(
                local_path,
                self.bucket,
                object_key,
                ExtraArgs={"ContentType": content_type}
            )
            logger.info(f"Uploaded {local_path} to S3 key {object_key}")
        except Exception as e:
            logger.error(f"Error uploading file to {object_key}: {e}")
            raise e

    def delete_file(self, object_key: str):
        if self.use_local:
            dest_path = os.path.join(self.local_dir, object_key.replace("/", os.sep))
            if os.path.exists(dest_path):
                os.remove(dest_path)
                logger.info(f"Deleted local file: {dest_path}")
            return

        try:
            self.s3_client.delete_object(Bucket=self.bucket, Key=object_key)
            logger.info(f"Deleted S3 file: {object_key}")
        except Exception as e:
            logger.error(f"Error deleting file {object_key}: {e}")

    def delete_directory(self, prefix: str):
        """Deletes all objects under a directory prefix."""
        if self.use_local:
            dest_dir = os.path.join(self.local_dir, prefix.replace("/", os.sep))
            if os.path.exists(dest_dir):
                shutil.rmtree(dest_dir)
                logger.info(f"Deleted local directory: {dest_dir}")
            return

        try:
            paginator = self.s3_client.get_paginator("list_objects_v2")
            pages = paginator.paginate(Bucket=self.bucket, Prefix=prefix)
            delete_us = []
            for page in pages:
                if "Contents" in page:
                    for obj in page["Contents"]:
                        delete_us.append({"Key": obj["Key"]})
            
            if delete_us:
                self.s3_client.delete_objects(
                    Bucket=self.bucket,
                    Delete={"Objects": delete_us}
                )
                logger.info(f"Deleted directory prefix {prefix} ({len(delete_us)} files)")
        except Exception as e:
            logger.error(f"Error deleting prefix directory {prefix}: {e}")

s3_service = S3Service()
