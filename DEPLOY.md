# 🚀 Деплой ПАЛИТРА на сервер

---

## 1. Выбор и настройка сервера

### Рекомендуемый хостинг: Timeweb Cloud
1. Зайти на [timeweb.cloud](https://timeweb.cloud)
2. Создать VDS: **Ubuntu 22.04, 2 CPU, 2 GB RAM, 30 GB SSD** (~900₽/мес)
3. Сохранить IP-адрес сервера

### Подготовка домена
```
DNS А-запись: palitra-shop.ru → YOUR_SERVER_IP
DNS А-запись: www.palitra-shop.ru → YOUR_SERVER_IP
```
Изменения DNS распространяются до 24 часов.

---

## 2. Первоначальная настройка сервера

```bash
# Подключиться к серверу
ssh root@YOUR_SERVER_IP

# Обновить систему
apt update && apt upgrade -y

# Установить Docker и Docker Compose
curl -fsSL https://get.docker.com | sh
apt install -y docker-compose-plugin git make

# Создать пользователя (не работать под root)
adduser deploy
usermod -aG docker deploy
su - deploy
```

---

## 3. Загрузка проекта

```bash
# Вариант 1: через Git (рекомендуется)
git clone https://github.com/YOUR_USER/palitra.git
cd palitra

# Вариант 2: через SCP (загрузить ZIP с локальной машины)
# На локальной машине:
scp palitra_django.zip deploy@YOUR_SERVER_IP:~
# На сервере:
unzip palitra_django.zip && cd palitra
```

---

## 4. Настройка переменных окружения

```bash
cp .env.example .env
nano .env
```

Заполнить обязательно:
```env
SECRET_KEY=СГЕНЕРИРУЙТЕ: python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
DEBUG=False
ALLOWED_HOSTS=palitra-shop.ru,www.palitra-shop.ru

DB_PASSWORD=придумайте_сильный_пароль

# SMS — зарегистрироваться на smsc.ru
SMS_LOGIN=ваш_логин
SMS_PASSWORD=ваш_пароль

# СДЭК — получить в личном кабинете cdek.ru
CDEK_CLIENT_ID=...
CDEK_CLIENT_SECRET=...

# ЮKassa — yookassa.ru → Настройки → Ключи API
YUKASSA_SHOP_ID=12345
YUKASSA_SECRET_KEY=live_XXXX

# 1С — настроить точку обмена в 1С
ONEC_EXCHANGE_URL=http://1c.ваш-домен.ru/base/hs/exchange
ONEC_USERNAME=пользователь
ONEC_PASSWORD=пароль
```

---

## 5. SSL-сертификат (Let's Encrypt)

```bash
# Установить certbot
apt install -y certbot

# Получить сертификат (DNS уже должен указывать на сервер)
certbot certonly --standalone -d palitra-shop.ru -d www.palitra-shop.ru

# Сертификаты сохранятся в:
# /etc/letsencrypt/live/palitra-shop.ru/fullchain.pem
# /etc/letsencrypt/live/palitra-shop.ru/privkey.pem

# Скопировать в папку проекта
mkdir -p nginx/ssl
cp /etc/letsencrypt/live/palitra-shop.ru/fullchain.pem nginx/ssl/
cp /etc/letsencrypt/live/palitra-shop.ru/privkey.pem nginx/ssl/
chmod 644 nginx/ssl/*.pem

# Автообновление сертификата (в cron)
echo "0 3 * * * certbot renew --quiet && cp /etc/letsencrypt/live/palitra-shop.ru/*.pem /home/deploy/palitra/nginx/ssl/ && docker compose -f /home/deploy/palitra/docker-compose.yml restart nginx" | crontab -
```

---

## 6. Запуск проекта

```bash
cd ~/palitra

# Первый запуск: поднять БД и Redis, подождать, потом всё остальное
make setup
# Это выполнит:
# docker compose up -d db redis
# sleep 5
# docker compose up -d web celery celery-beat nginx
# python manage.py migrate
# python manage.py createsuperuser

# Первоначальная настройка магазина (категории, ShopSettings)
docker compose exec web python manage.py setup_shop
```

✅ Готово! Сайт работает на **https://palitra-shop.ru**

---

## 7. Импорт товаров из 1С

### Автоматически (каждые 15 минут через Celery Beat):
Celery Beat уже настроен и запущен.

### Вручную:
```bash
make sync-1c
```

### Через интерфейс 1С:
Настроить в 1С обмен с сайтом:
- URL: `https://palitra-shop.ru/api/1c/exchange/`
- Логин/пароль: из `.env` (`ONEC_USERNAME` / `ONEC_PASSWORD`)
- Формат: CommerceML 2.08

---

## 8. Настройка ЮKassa (вебхук)

В личном кабинете [yookassa.ru](https://yookassa.ru):
1. Настройки → HTTP-уведомления
2. URL: `https://palitra-shop.ru/api/payment/yukassa/webhook/`
3. События: `payment.succeeded`, `payment.cancelled`

---

## 9. Настройка СДЭК (вебхук)

В личном кабинете СДЭК:
- URL вебхука: `https://palitra-shop.ru/api/delivery/cdek/webhook/`

---

## 10. Мониторинг и обслуживание

```bash
# Посмотреть статус всех сервисов
docker compose ps

# Логи Django (ошибки, запросы)
make logs

# Логи Celery (SMS-очередь, синхронизация 1С)
make logs-celery

# Бэкап базы данных
make backup
# Файл: backup_YYYYMMDD_HHMMSS.sql

# Обновление кода
git pull
make build
make migrate
docker compose restart web

# Очистить старые Docker образы (экономия места)
docker system prune -f
```

---

## 11. После запуска — чеклист

- [ ] Открыть https://palitra-shop.ru — сайт работает
- [ ] Открыть https://palitra-shop.ru/panel/ — зайти как администратор
- [ ] Настройки магазина: адрес, телефон, порог бесплатной доставки
- [ ] Загрузить товары (импорт из 1С или вручную через /panel/products/)
- [ ] Сделать тестовый заказ — получить SMS
- [ ] Проверить ЮKassa: сделать тестовый платёж
- [ ] Настроить DNS MX (если нужна почта)

---

## Структура директорий на сервере

```
/home/deploy/palitra/
├── .env                    ← секретные данные (не в git!)
├── nginx/ssl/              ← SSL-сертификаты
├── media/                  ← фотографии товаров
├── backup_*.sql            ← бэкапы БД
└── htmlcov/                ← отчёт о покрытии тестами
```

---

*По вопросам деплоя: создайте issue в репозитории проекта*
