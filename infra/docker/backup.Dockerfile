# syntax=docker/dockerfile:1
# Nightly encrypted backups (see infra/backup/backup.sh). Runs cron as a non-root user.
FROM postgres:16-alpine
# Optional build secret "extra_ca": a CA bundle for building behind a TLS-intercepting proxy.
RUN --mount=type=secret,id=extra_ca,required=false \
    if [ -s /run/secrets/extra_ca ]; then cat /run/secrets/extra_ca >> /etc/ssl/certs/ca-certificates.crt; fi \
    && apk add --no-cache age rclone tzdata supercronic
COPY --chmod=755 infra/backup/backup.sh infra/backup/restore.sh infra/backup/test-restore.sh /usr/local/bin/
# 02:30 every night in Taiz (Asia/Aden).
RUN echo "30 2 * * * /usr/local/bin/backup.sh" > /etc/sehati-crontab
ENV TZ=Asia/Aden
RUN mkdir -p /backups && chown postgres /backups
USER postgres
CMD ["supercronic", "/etc/sehati-crontab"]
