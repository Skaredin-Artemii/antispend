# API AntiSpend

Префикс маршрутов приложения — `/api/v1`. Пользовательские маршруты принимают `Authorization: Bearer <JWT>`. Схемы и коды ответа доступны в `/docs` и `/openapi.json`.

| Метод и путь | Вход | Успешный ответ |
|---|---|---|
| POST `/me/import/{id}/commit` | `{mapping: {date, amount?, debit?, credit?, merchant?, note?}, default_category_id?, auto_categorize?}` | `{imported, skipped, errors, auto_categorized}`. При заданных сумме и расходе сумма имеет приоритет. Приход не импортируется при раздельных колонках. |
| POST `/events` | `{event, props?}` | 204. Принимает события интерфейса из списка в OpenAPI. |
| GET `/admin/me` | JWT администратора | `{is_admin: true}`. Обычный пользователь получает 404. |
| GET `/admin/analytics/summary` | JWT администратора | Прежние метрики и `onboarding_funnel`, `import_funnel`, `categories_distribution`, `top_merchants`. Воронки считают уникальных пользователей по шагам за семь дней. Категории и мерчанты учитывают текущий месяц. |
| POST `/cron/send-reminders` | `X-Cron-Secret` | `{sent}`, количество пользователей, получивших хотя бы один канал. |
| GET `/auth/unsubscribe?token=…` | JWT для отписки из письма | 303 на `/unsubscribed`. |
| GET `/me/push/public-key` | JWT | `{public_key}`. 503, если VAPID не настроен. |
| POST `/me/push/subscribe` | `{endpoint, keys: {p256dh, auth}}` | 204. |
| DELETE `/me/push/subscribe` | `{endpoint}` | 204. Удаляет подписку текущего пользователя. |
| GET `/me/category-budgets` | JWT | Массив `{category_id, category_name, amount, period, spent}` за текущий месяц. |
| PUT `/me/category-budgets/{category_id}` | `{amount, period?}` | Обновлённый бюджет. Поддерживаемый период — `month`. |
| DELETE `/me/category-budgets/{category_id}` | JWT | 204. |
| PATCH `/me` | Существующие поля и необязательное `ai_enabled` | Профиль с `ai_enabled`. |
| POST `/me/import/pdf` | Multipart-поле `file`, PDF до 5 МБ | 202 и объект импорта со статусом `parsing`. |
| GET `/me/import/{id}` | JWT | Данные задания. PDF может перейти из `parsing` в `ready` или `error`. |
| GET `/metrics` без префикса | Внутренний запрос | Метрики Prometheus. В рабочей конфигурации путь закрывается от внешнего трафика на прокси. |

Ошибки API возвращаются в поле `detail`. Состояние импорта `error` доступно через чтение задания и сбрасывается удалением задания. Повторный commit применённого импорта возвращает 400.
