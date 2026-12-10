# Локальная разработка

Требуется Docker с Compose. Для фронтенд-тестов вне контейнера нужен Node.js 20. Рабочий PostgreSQL и Redis обслуживают API, а сервис `db-test` хранит временную тестовую БД в отдельной сети.

```sh
test -f .env || cp .env.example .env
docker compose up -d --build --wait db redis api web
docker compose exec -T api alembic upgrade head
docker compose exec -T api python -m scripts.seed
```

Веб-приложение доступно на `http://localhost:3000`, API — на `http://localhost:8000`, Swagger — на `/docs`. В dev-режиме кнопка входа принимает токен из ответа API. Для страницы `/admin` укажи свой адрес в `ADMIN_EMAILS` перед созданием контейнера API.

## Проверки

```sh
docker compose up -d --wait db-test
docker compose build api
docker compose run --rm --no-deps -T api pytest
docker compose run --rm --no-deps -T -e COVERAGE_FILE=/tmp/antispend.coverage api pytest \
  --cov=app.services.import_parser --cov-report=term-missing \
  tests/test_import_parser.py tests/test_import_commit.py
```

После подготовки схемы и seed для обычного API выполни команды из `web`.

```sh
npm ci
npm run build
npx playwright install --with-deps chromium
npm run e2e
```

Для установленного Google Chrome можно задать `PLAYWRIGHT_CHROME=1`. Если порт 8000 занят, задай `API_PORT` и обнови `API_BASE_URL` и `NEXT_PUBLIC_API_BASE_URL`. Для браузерных тестов передай `NEXT_PUBLIC_API_BASE_URL` и при сборке, и при запуске.

Браузерные проверки создают тестовых пользователей в dev-БД. Используй отдельный экземпляр PostgreSQL. Если курсовой проект открыт в пути с нестандартной нормализацией Unicode и Buildx сообщает об `fs.read`, передай канонический путь через `docker compose --project-directory` или запусти проект из каталога с ASCII-именем.
