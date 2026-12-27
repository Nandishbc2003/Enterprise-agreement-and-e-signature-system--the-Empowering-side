# Backup and Recovery

Admin backup export produces a ZIP with `backup.json` and `manifest.json` (checksum). Restore validates and inserts missing records; existing IDs are skipped. For production PostgreSQL also use `pg_dump`/managed snapshots and test restores regularly. Back up `.env` secrets separately in a secret manager, never inside the backup ZIP.
