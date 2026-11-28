# SPDX-License-Identifier: AGPL-3.0-or-later
# The backup service of deploy/compose (D-0097, D-0146): open-ams-backup with the tools it calls.
#   pg_dump, pg_restore, psql  PostgreSQL 18's own client programs (C, from the official postgres:18 image)
#   age                        encryption to the association's public key (Go, Debian package)
#   rclone                     copies to S3-compatible storage, or any other rclone remote (Go, Debian package)
# Published with each release as ghcr.io/jeremeybingham/open-ams-backup (D-0147), tagged like the app image.
# Build it yourself: docker build -t open-ams-backup:local deploy/compose/backup

FROM postgres:18
LABEL org.opencontainers.image.title="open-ams-backup" \
      org.opencontainers.image.description="Backup and restore for the open-ams Compose install" \
      org.opencontainers.image.licenses="AGPL-3.0-or-later" \
      org.opencontainers.image.source="https://github.com/jeremeybingham/open-ams"
# Debian security updates newer than the base image, then the tools. gosu (the base image's entrypoint helper) is
# removed: this image never switches users, and the image scan (D-0147) flags its old Go runtime.
RUN apt-get update \
 && apt-get upgrade -y --no-install-recommends \
 && apt-get install -y --no-install-recommends age rclone ca-certificates \
 && rm -rf /var/lib/apt/lists/* /usr/local/bin/gosu \
 && install -d -o 10001 -g 10001 /work
COPY --chmod=755 open-ams-backup /usr/local/bin/open-ams-backup
# Same uid as the app image, so restored media files belong to the app. HOME on /tmp: the root file system is
# read-only in Compose.
USER 10001:10001
ENV HOME=/tmp
WORKDIR /work
ENTRYPOINT ["open-ams-backup"]
CMD ["run"]
