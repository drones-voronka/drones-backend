# media-uploader — заливка записей в S3

Sidecar к MediaMTX. Вызывается хуком `runOnRecordSegmentComplete` с аргументами
`<segment_path> <mtx_path>`: заливает готовый fMP4-сегмент в SeaweedFS (бакет
`media-recordings`) и регистрирует метаданные через `POST /internal/media/recordings`
(shared-secret `MEDIA_INTERNAL_SECRET`). Идемпотентен по `s3_key`; ретраит с бэкоффом.

`org_id`/`team_id` пока берутся из env-дефолтов; боевой резолв борт→команда — позже.
