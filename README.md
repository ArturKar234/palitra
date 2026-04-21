# 🎨 ПАЛИТРА — Интернет-магазин игрушек

**Django 5 · PostgreSQL · Redis · Celery · HTMX · Docker**

---

## 🚀 Быстрый старт (3 команды)

```bash
git clone ...
cp .env.example .env      # заполните .env
make setup                # запускает всё + миграции + суперпользователь
```

Готово! Откройте **https://palitra-shop.ru**

---

## 📁 Структура проекта

```
palitra/
├── 🐳 docker-compose.yml     # PostgreSQL + Redis + Django + Celery + Nginx
├── 🐳 Dockerfile
├── ⚙️  nginx/nginx.conf       # SSL, статика, проксирование
├── 📋 Makefile               # удобные команды
├── 🔑 .env.example           # шаблон переменных
│
├── palitra/
│   ├── settings.py           # все настройки
│   ├── urls.py               # роутинг
│   └── celery.py             # асинхронные задачи
│
└── apps/
    ├── catalog/              # товары, категории, поиск, 1С-обмен
    ├── orders/               # заказы, оформление, ЮKassa
    ├── accounts/             # пользователи, бонусы, адреса
    ├── cart/                 # корзина (сессия + Redis)
    ├── delivery/             # СДЭК, Яндекс.Доставка
    ├── sms_notifications/    # SMS (smsc.ru) + Celery-задачи
    └── admin_panel/          # кастомная панель администратора
```

---

## 🛠 Команды (Makefile)

| Команда | Описание |
|---------|----------|
| `make up` | Запустить проект |
| `make down` | Остановить |
| `make build` | Пересобрать после изменений кода |
| `make migrate` | Применить миграции |
| `make createsuperuser` | Создать администратора |
| `make setup` | Первый запуск: всё + суперюзер |
| `make logs` | Логи Django |
| `make logs-celery` | Логи Celery (SMS, 1С) |
| `make backup` | Бэкап базы данных |
| `make sync-1c` | Ручная синхронизация с 1С |

---

## 🔌 Интеграции

### 1С (CommerceML/XML)
```
POST /api/1c/import/     — загрузка товаров из 1С
GET  /api/1c/export/     — выгрузка заказов в 1С
GET  /api/1c/exchange/   — точка обмена CommerceML
```
Настройки в `.env`: `ONEC_EXCHANGE_URL`, `ONEC_USERNAME`, `ONEC_PASSWORD`

### СДЭК
```
GET /delivery/calculate/?type=cdek   — расчёт стоимости
GET /delivery/offices/?city_code=44  — список ПВЗ
POST /api/delivery/cdek/webhook/     — вебхук статусов
```

### ЮKassa
```
POST /api/payment/yukassa/webhook/   — вебхук оплаты
```

### SMS (smsc.ru)
Автоматически при: создании заказа, смене статуса.
Настройка шаблонов: `apps/sms_notifications/service.py`

---

## 🗃 Ключевые модели

| Модель | Поля |
|--------|------|
| `User` | **phone** (PK вместо username), bonus_points, is_guest |
| `Product` | onec_id, name, price, stock, category, images |
| `Order` | number, status (9 статусов), delivery_type, payment, total |
| `ShopSettings` | free_delivery_threshold, bonus_percent, shop_address |
| `PromoCode` | code, discount%, valid_until, max_uses |

---

## 📊 Статусы заказа

```
new → confirmed → assembling → shipped → transit → delivered → received
                                                    ↘ cancelled / refund
```
SMS отправляется автоматически при: `shipped`, `delivered`

---

## 🌐 URL-адреса

**Покупатель:**
- `/` — главная
- `/catalog/` — каталог с фильтрами
- `/product/<slug>/` — карточка товара
- `/cart/` — корзина
- `/checkout/` — оформление заказа
- `/orders/track/<uuid>/` — отслеживание (без авторизации)
- `/accounts/profile/` — личный кабинет

**Администратор:**
- `/panel/` — дашборд
- `/panel/orders/` — заказы
- `/panel/products/` — товары
- `/panel/customers/` — клиенты
- `/panel/settings/` — настройки магазина

---

## 🔐 Первоначальная настройка .env

```env
SECRET_KEY=длинная-случайная-строка-50+-символов
DEBUG=False
ALLOWED_HOSTS=palitra-shop.ru,www.palitra-shop.ru

DB_PASSWORD=сильный_пароль

SMS_LOGIN=smsc_логин
SMS_PASSWORD=smsc_пароль

CDEK_CLIENT_ID=...
CDEK_CLIENT_SECRET=...

YUKASSA_SHOP_ID=123456
YUKASSA_SECRET_KEY=live_XXXX

ONEC_EXCHANGE_URL=http://1c-server/base/hs/exchange
```

---

## 📦 Хостинг (рекомендации)

| Вариант | Цена | Подходит |
|---------|------|----------|
| Timeweb Cloud | от 800₽/мес | ✅ Отлично для старта |
| VDS.ru | от 600₽/мес | ✅ Хорошее соотношение |
| Selectel | от 1000₽/мес | ✅ Надёжный |

Минимальные требования: **2 CPU, 2 GB RAM, 20 GB SSD**

После выбора хостинга:
1. Настройте DNS домена на IP сервера
2. Получите SSL-сертификат: `certbot --nginx -d palitra-shop.ru`
3. `make setup`

---

*Следующий шаг: тесты (pytest) и деплой на хостинг*
