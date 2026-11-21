#!/usr/bin/env bash
# Download the course's Synthetic FHIR extract (public bucket, no AWS credentials needed).
set -euo pipefail
cd "$(dirname "$0")/.."
DEST=data/raw/FHIR
mkdir -p "$DEST"
BUCKET=https://dsan6000-final.s3.amazonaws.com
for key in $(curl -s "$BUCKET/?list-type=2&prefix=healthcare/FHIR/" | grep -o '<Key>[^<]*</Key>' | sed 's/<[^>]*>//g'); do
  echo "downloading $key"
  curl -sf -o "$DEST/$(basename "$key")" "$BUCKET/$key"
done
ls -lh "$DEST"
