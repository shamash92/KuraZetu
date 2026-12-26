from storages.backends.s3boto3 import S3Boto3Storage


class StaticRootS3BotoStorage(S3Boto3Storage):
    """CSS, JavaScript and images, which browsers fetch without signing in."""

    location = "static"
    default_acl = "public-read"


class MediaRootS3BotoStorage(S3Boto3Storage):
    location = "media"


class PrivateUploadS3BotoStorage(S3Boto3Storage):
    """Results form photos: private objects, read only through signed URLs."""

    location = "private/result-uploads"
    default_acl = "private"
    querystring_auth = True
    file_overwrite = False
