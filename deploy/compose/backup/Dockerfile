# SPDX-License-Identifier: AGPL-3.0-or-later
# The backup service of deploy/compose (D-0097, D-0146): open-ams-backup with the tools it calls.
#   pg_dump, pg_restore, psql  PostgreSQL 18's own client programs (C, from the official postgres:18 image)
#   age                        encryption to the association's public key (Go, Debian package)
#   rclone                     copies to S3-compatible storage, or any other rclone remote (Go, Debian package)
# Build: docker build -t open-ams-backup deploy/compose/backup   (Compose builds it when the backup profile is on.)

FROM postgres:18
RUN apt-get update \
 && apt-get install -y --no-install-recommends age rclone ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && install -d -o 10001 -g 10001 /work
COPY --chmod=755 open-ams-backup /usr/local/bin/open-ams-backup
# Same uid as the app image, so restored media files belong to the app. HOME on /tmp: the root file system is
# read-only in Compose.
USER 10001:10001
ENV HOME=/tmp
WORKDIR /work
ENTRYPOINT ["open-ams-backup"]
CMD ["run"]
