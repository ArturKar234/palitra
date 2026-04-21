.PHONY: up down build migrate shell logs restart

# Запуск всего проекта
up:
	docker-compose up -d
	@echo "✅ Проект запущен: https://palitra-shop.ru"

# Остановка
down:
	docker-compose down

# Пересборка после изменений в коде
build:
	docker-compose build web celery celery-beat

# Миграции БД
migrate:
	docker-compose exec web python manage.py migrate

# Django shell
shell:
	docker-compose exec web python manage.py shell

# Создать суперпользователя (админ)
createsuperuser:
	docker-compose exec web python manage.py createsuperuser

# Логи Django
logs:
	docker-compose logs -f web

# Логи Celery (SMS + 1С)
logs-celery:
	docker-compose logs -f celery

# Перезапуск после изменений
restart:
	docker-compose restart web celery celery-beat

# Первый запуск (установка с нуля)
first-run:
	cp .env.example .env
	@echo "⚠️  Заполните .env файл, затем запустите: make setup"

setup:
	docker-compose up -d db redis
	sleep 5
	docker-compose up -d web celery celery-beat nginx
	docker-compose exec web python manage.py migrate
	docker-compose exec web python manage.py createsuperuser
	@echo "✅ Готово! Откройте https://palitra-shop.ru"

# Бэкап базы данных
backup:
	docker-compose exec db pg_dump -U palitra_user palitra_db > backup_$(shell date +%Y%m%d_%H%M%S).sql
	@echo "✅ Бэкап создан"

# Синхронизация с 1С вручную
sync-1c:
	docker-compose exec web python manage.py shell -c "from apps.sms_notifications.tasks import sync_with_1c; sync_with_1c.delay()"
