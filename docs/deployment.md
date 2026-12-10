# Развёртывание AntiSpend

## Конфигурация

Скопируй `.env.example` в `.env`. Для рабочей среды установи `APP_ENV=prod`, сгенерируй `JWT_SECRET` длиной от 32 символов и укажи HTTPS-адреса приложения, API и разрешённых CORS origins. Установи пароли PostgreSQL и обнови `DATABASE_URL` вместе с ними. Ограничь доступ к Postgres, Redis и метрикам внутренней сетью. Сервис Compose для веб-разработки запускает `npm run dev`. Укажи `INTERNAL_API_BASE_URL` для запросов админ-страницы к API с сервера Next.js. Рабочий веб-процесс должен запускать `npm run build` и затем `npm run start`.

Публичный прокси принимает HTTPS, направляет клиентский трафик на web/API и закрывает `/metrics` от интернета. Укажи доверенный адрес прокси в `FORWARDED_ALLOW_IPS` для Uvicorn, если rate limit должен видеть IP клиента. Между репликами API используй Redis через `RATE_LIMIT_STORAGE=redis://redis:6379/1`.

```sh
docker compose up -d --build --wait db redis api
docker compose exec -T api alembic upgrade head
docker compose exec -T api python -m scripts.seed
```

## Напоминания

Для писем установи `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM` и учётные данные SMTP. Укажи `SMTP_STARTTLS` для порта 587 или `SMTP_TLS` для неявного TLS. Те же параметры обслуживают magic-link. Для push задай `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, `VAPID_SUBJECT` и включи уведомления в профиле. Укажи `REMINDER_CRON_SECRET` и запусти `docker compose up -d cron`. Время применяется по `REMINDER_TIMEZONE`, по умолчанию Europe/Moscow. На тестовой установке проверь письмо, уведомление Chrome Android и отписку из письма.

## AI-категоризация

Посмотри долю автокатегоризации в `/admin`. Для экспериментального запуска с долей ниже 80% задай `OLLAMA_ENABLED=true` и выполни команды.

```sh
docker compose --profile ai up -d ollama
docker compose exec ollama ollama pull qwen2.5-coder:3b
docker compose up -d --force-recreate api
```

В модель уходят названия неизвестных мерчантов. Пользователь может отключить AI в профиле. Лимит составляет 20 названий в день, по 10 в одном запросе. При ошибке Ollama импорт продолжится.

## PDF

После подтверждения спроса и проверки шаблона реальной выписки задай `PDF_ENABLED=true`, `S3_ACCESS_KEY_ID` и `S3_SECRET_ACCESS_KEY`, затем запусти профиль.

```sh
docker compose --profile pdf up -d --build api minio clamav worker pdf-parser
```

MinIO собирается из закреплённого коммита официального репозитория. ClamAV проверяет файл до постановки в очередь. Arq-воркер переносит файл через временный том, а процесс pdfplumber работает с `network_mode: none`. Исходник удаляется после обработки. Почасовая задача удаляет оставшиеся объекты старше суток. При поставке подключён демонстрационный шаблон; адаптеры банков размещаются в `backend/app/services/pdf_banks/`.

## Бэкап и восстановление

`docker compose --profile backup up -d backup` запускает ежедневное резервное копирование в 02:00 UTC. Файлы появляются в `./backups`. Для ручной проверки создай свежий архив и восстанови его в новую пустую БД.

```sh
docker compose --profile backup run --rm backup '/bin/sh /scripts/backup.sh'
docker compose exec -T db createdb -U antispend antispend_restore
docker compose --profile backup run --rm backup '/bin/sh /scripts/restore.sh /backups/antispend-ДАТА.dump antispend_restore'
docker compose exec -T db psql -U antispend -d antispend_restore -c 'SELECT version_num FROM alembic_version;'
```

Копии содержат личные данные. Ограничь доступ к каталогу и регулярно проверяй восстановление в изолированной среде.

## Мониторинг

Prometheus забирает `/metrics` по внутренней сети. P95 времени ответа в секундах вычисляется по гистограмме без `/health` и `/metrics`.

```promql
histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket[5m])))
```

Для подтверждения цели 300 мс измеряй P95 на тестовой нагрузке с репрезентативным объёмом данных.
