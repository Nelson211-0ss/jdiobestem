"""Copy database dumps to a private Cloudflare R2 bucket, and prune old ones.

Runs inside the jdiobestem-web image (which already ships boto3), started by
backup-db.sh with the backup bucket's credentials from .env.backup:

    BACKUP_R2_ACCOUNT_ID, BACKUP_R2_BUCKET,
    BACKUP_R2_ACCESS_KEY_ID, BACKUP_R2_SECRET_ACCESS_KEY

This is a different bucket from the media one in .env.prod. That bucket is
world-readable by URL; this one must stay private, because a dump holds student
and donor personal data.

    python r2_backup.py upload /backups/daily-20261221T010000Z.dump
    python r2_backup.py list
    python r2_backup.py download daily/jdiobestem-20261221T010000Z.dump /backups/x.dump
"""

import hashlib
import os
import sys
from datetime import datetime, timedelta, timezone

import boto3
from botocore.config import Config

DAILY_DAYS = 30      # every nightly dump, for a month
MONTHLY_DAYS = 366   # the first dump of each month, for a year


def client():
    account = os.environ["BACKUP_R2_ACCOUNT_ID"]
    return boto3.client(
        "s3",
        endpoint_url=os.environ.get(
            "BACKUP_R2_ENDPOINT_URL", f"https://{account}.r2.cloudflarestorage.com"
        ),
        aws_access_key_id=os.environ["BACKUP_R2_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["BACKUP_R2_SECRET_ACCESS_KEY"],
        region_name="auto",
        config=Config(retries={"max_attempts": 5, "mode": "standard"}),
    )


BUCKET = os.environ.get("BACKUP_R2_BUCKET", "")


def log(msg):
    print(f"[{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}] r2: {msg}", flush=True)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def upload(path):
    s3 = client()
    now = datetime.now(timezone.utc)
    size = os.path.getsize(path)
    digest = sha256(path)
    key = f"daily/jdiobestem-{now:%Y%m%dT%H%M%SZ}.dump"

    s3.upload_file(path, BUCKET, key, ExtraArgs={"Metadata": {"sha256": digest}})
    head = s3.head_object(Bucket=BUCKET, Key=key)
    if head["ContentLength"] != size:
        raise SystemExit(f"uploaded size {head['ContentLength']} != local {size} for {key}")
    log(f"uploaded {key} ({size} bytes, sha256 {digest[:12]})")

    # Keep one dump per month for longer: the first one that lands in it.
    monthly = f"monthly/jdiobestem-{now:%Y%m}.dump"
    existing = s3.list_objects_v2(Bucket=BUCKET, Prefix=monthly, MaxKeys=1)
    if not existing.get("KeyCount"):
        s3.copy_object(
            Bucket=BUCKET, Key=monthly,
            CopySource={"Bucket": BUCKET, "Key": key},
        )
        log(f"kept {monthly} as this month's copy")

    prune(s3, now)


def prune(s3, now):
    for prefix, days in (("daily/", DAILY_DAYS), ("monthly/", MONTHLY_DAYS)):
        cutoff = now - timedelta(days=days)
        # Keys sort by timestamp. The newest is never pruned, so a wrong clock
        # or a long outage can never leave a prefix empty.
        keys = sorted(objects(s3, prefix), key=lambda o: o["Key"])[:-1]
        old = [o["Key"] for o in keys if o["LastModified"] < cutoff]
        for i in range(0, len(old), 1000):
            s3.delete_objects(
                Bucket=BUCKET,
                Delete={"Objects": [{"Key": k} for k in old[i:i + 1000]], "Quiet": True},
            )
        if old:
            log(f"pruned {len(old)} from {prefix} older than {days} days")


def objects(s3, prefix):
    out = []
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=BUCKET, Prefix=prefix):
        out.extend(page.get("Contents", []))
    return out


def list_all():
    s3 = client()
    for prefix in ("daily/", "monthly/"):
        for o in sorted(objects(s3, prefix), key=lambda o: o["Key"]):
            print(f"{o['LastModified']:%Y-%m-%d %H:%M}  {o['Size']:>12}  {o['Key']}")


def download(key, dest):
    s3 = client()
    s3.download_file(BUCKET, key, dest)
    want = s3.head_object(Bucket=BUCKET, Key=key).get("Metadata", {}).get("sha256")
    got = sha256(dest)
    if want and want != got:
        raise SystemExit(f"checksum mismatch for {key}: {got} != {want}")
    log(f"downloaded {key} -> {dest} (sha256 {'verified' if want else 'not recorded'})")


if __name__ == "__main__":
    if not BUCKET:
        raise SystemExit("BACKUP_R2_BUCKET is not set")
    cmd, args = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ("", [])
    if cmd == "upload" and len(args) == 1:
        upload(args[0])
    elif cmd == "list" and not args:
        list_all()
    elif cmd == "download" and len(args) == 2:
        download(*args)
    else:
        raise SystemExit(__doc__)
