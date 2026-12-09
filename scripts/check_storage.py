"""Check whether a signed read against the configured object store succeeds."""

from ingestion.storage import ObjectStore


def main():
    store = ObjectStore.from_settings()
    store.client.list_objects_v2(Bucket=store.bucket, MaxKeys=1)
    print("storage.preflight=PASS")


if __name__ == "__main__":
    main()
