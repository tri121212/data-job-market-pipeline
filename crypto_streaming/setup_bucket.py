"""Create the isolated demo bucket if it does not yet exist."""

import os

import boto3
from botocore.exceptions import ClientError


def main():
    client = boto3.client(
        "s3",
        endpoint_url="http://127.0.0.1:19000",
        aws_access_key_id=os.environ["STREAM_S3_ACCESS_KEY"],
        aws_secret_access_key=os.environ["STREAM_S3_SECRET_KEY"],
        region_name="us-east-1",
    )
    try:
        client.head_bucket(Bucket="stream-demo")
    except ClientError as error:
        if error.response.get("ResponseMetadata", {}).get("HTTPStatusCode") != 404:
            raise
        client.create_bucket(Bucket="stream-demo")
    print("stream-demo bucket ready")


if __name__ == "__main__":
    main()
