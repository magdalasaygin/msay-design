#!/usr/bin/env bash
# claude.ai layout: uploads sit in /mnt/user-data/uploads and downloads go to /mnt/user-data/outputs.
set -eu
here="$(dirname "$0")"
cp -R "$here/files/." .
if ! mkdir -p /mnt/user-data/uploads /mnt/user-data/outputs 2>/dev/null; then
  echo "claude-ai-upload-paths needs a writable /mnt (a Linux sandbox like claude.ai's)" >&2
  exit 1
fi
cp "$here/files/kavruk-kurumsal-kimlik.pdf" /mnt/user-data/uploads/
