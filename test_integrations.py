"""
tests/test_integrations.py
Тесты интеграций: SMS mock, ЮKassa mock, 1С mock, бонусная логика
"""
import pytest
from decimal import Decimal
from unittest.mock import patch, MagicMock
from tests.factories import (
    UserFactory, ProductFactory, OrderFactory,
    PromoCodeFactory, ShopSettingsFactory
)


# ─── SMS ─────────────────────────────────────────────────────────────────────────

class TestSMSService:

    @patch('apps.sms_notifications.service.requests.get')
    def test_send_sms_success(self, mock_get):
        mock_get.return_value.json.return_value = {'id': '12345'}
        from apps.sms_notifications.service import SMSService
        svc = SMSService()
        result = svc.send('+79001234567', 'Ваш заказ принят!')
        assert result is True
        assert mock_get.called

    @patch('apps.sms_notifications.service.requests.get')
    def test_send_sms_api_error(self, mock_get):
        mock_get.return_value.json.return_value = {'error_code': 1, 'error': 'Неверный логин'}
        from apps.sms_notifications.service import SMSService
        svc = SMSService()
        result = svc.send('+79001234567', 'Тест')
        assert result is False

    @patch('apps.sms_notifications.service.requests.get')
    def test_send_sms_network_error(self, mock_get):
        mock_get.side_effect = Exception('Connection refused')
        from apps.sms_notifications.service import SMSService
        svc = SMSService()
        result = svc.send('+79001234567', 'Тест')
        assert result is False

    @patch('apps.sms_notifications.service.requests.get')
    def test_phone_normalization(self, mock_get):
        """Телефон должен нормализоваться перед отправкой."""
        mock_get.return_value.json.return_value = {'id': '1'}
        from apps.sms_notifications.service import SMSService
        svc = SMSService()
        svc.send('8 (900) 123-45-67', 'Тест')
        call_params = mock_get.call_args[1]['params']
        assert '(' not in call_params['phones']
        assert ' ' not in call_params['phones']


# ─── ЮKASSA ──────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestYuKassaPayment:

    @patch('apps.orders.payment.requests.post')
    def test_create_payment_returns_url(self, mock_post):
        mock_post.return_value.raise_for_status = lambda: None
        mock_post.return_value.json.return_value = {
            'id': 'pay_12345',
            'confirmation': {'confirmation_url': 'https://yookassa.ru/pay/12345'},
        }
        from django.test import RequestFactory
        from apps.orders.payment import create_yukassa_payment
        order = OrderFactory(total=Decimal('1500.00'))
        request = RequestFactory().get('/')
        request.META['SERVER_NAME'] = 'localhost'
        request.META['SERVER_PORT'] = '80'
        url = create_yukassa_payment(order, request)
        assert url == 'https://yookassa.ru/pay/12345'

    @patch('apps.orders.payment.requests.post')
    def test_create_payment_saves_payment_id(self, mock_post):
        mock_post.return_value.raise_for_status = lambda: None
        mock_post.return_value.json.return_value = {
            'id': 'pay_SAVED_ID',
            'confirmation': {'confirmation_url': 'https://yookassa.ru/pay/x'},
        }
        from django.test import RequestFactory
        from apps.orders.payment import create_yukassa_payment
        order = OrderFactory(total=Decimal('500.00'))
        request = RequestFactory().get('/')
        request.META['SERVER_NAME'] = 'localhost'
        request.META['SERVER_PORT'] = '80'
        create_yukassa_payment(order, request)
        order.refresh_from_db()
        assert order.payment_id == 'pay_SAVED_ID'

    @pytest.mark.django_db
    def test_webhook_payment_succeeded(self):
        from apps.orders.payment import handle_yukassa_webhook
        order = OrderFactory(is_paid=False, status='new')
        payload = {
            'event': 'payment.succeeded',
            'object': {
                'id': 'pay_123',
                'metadata': {'order_id': order.pk},
            }
        }
        handle_yukassa_webhook(payload)
        order.refresh_from_db()
        assert order.is_paid is True
        assert order.status == 'confirmed'

    @pytest.mark.django_db
    def test_webhook_payment_cancelled(self):
        from apps.orders.payment import handle_yukassa_webhook
        order = OrderFactory(status='new')
        payload = {
            'event': 'payment.cancelled',
            'object': {'metadata': {'order_id': order.pk}},
        }
        handle_yukassa_webhook(payload)
        order.refresh_from_db()
        assert order.status == 'cancelled'


# ─── БОНУСНАЯ ЛОГИКА ─────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestBonusLogic:

    def test_bonus_earned_on_order(self):
        """При создании заказа пользователь получает бонусы."""
        from django.test import Client
        ShopSettingsFactory(bonus_percent=10)
        product = ProductFactory(price=Decimal('1000.00'), stock=5)
        user = UserFactory(bonus_points=0)
        c = Client()
        c.force_login(user)
        c.post(f'/cart/add/{product.pk}/', {})
        c.post('/checkout/', {
            'name':           'Тест Тестов',
            'phone':          user.phone,
            'delivery_type':  'pickup',
            'payment_method': 'cash',
            'agree':          'on',
        })
        user.refresh_from_db()
        # 10% от 1000 = 100 бонусов
        assert user.bonus_points == 100

    def test_bonus_cannot_overspend(self):
        """Нельзя потратить бонусов больше, чем есть."""
        user = UserFactory(bonus_points=50)
        result = user.spend_bonus(100)
        assert result is False
        user.refresh_from_db()
        assert user.bonus_points == 50

    def test_promo_discount_applied(self):
        """Промокод уменьшает итоговую сумму заказа."""
        from apps.orders.models import Order
        from django.test import Client
        ShopSettingsFactory()
        product = ProductFactory(price=Decimal('1000.00'), stock=5)
        promo = PromoCodeFactory(code='СКИДКА20', discount=20)
        c = Client()
        c.post(f'/cart/add/{product.pk}/', {})
        c.post('/checkout/', {
            'name':           'Покупатель',
            'phone':          '+79001111111',
            'delivery_type':  'pickup',
            'payment_method': 'cash',
            'promo_code':     'СКИДКА20',
            'agree':          'on',
        })
        order = Order.objects.order_by('-created_at').first()
        if order:
            # 20% от 1000 = 200 скидки → итого 800
            assert order.discount_amount == Decimal('200.00')
            assert order.total == Decimal('800.00')


# ─── 1С ИНТЕГРАЦИЯ ───────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestOneCIntegration:

    def _make_auth_headers(self):
        import base64
        from django.conf import settings
        credentials = base64.b64encode(
            f'{settings.ONEC_USERNAME}:{settings.ONEC_PASSWORD}'.encode()
        ).decode()
        return {'HTTP_AUTHORIZATION': f'Basic {credentials}'}

    def test_checkauth_endpoint(self, client):
        from django.test import Client
        c = Client()
        headers = self._make_auth_headers()
        resp = c.get('/api/1c/exchange/?type=catalog&mode=checkauth', **headers)
        assert resp.status_code == 200
        assert 'success' in resp.content.decode()

    def test_unauthorized_rejected(self):
        from django.test import Client
        c = Client()
        resp = c.get('/api/1c/exchange/?type=catalog&mode=checkauth')
        assert resp.status_code == 401

    def test_import_xml_creates_product(self):
        from django.test import Client
        from apps.catalog.models import Product
        c = Client()
        headers = self._make_auth_headers()
        xml_data = '''<?xml version="1.0" encoding="UTF-8"?>
<КоммерческаяИнформация>
  <Товар>
    <Ид>TEST-001</Ид>
    <Наименование>Тестовая кукла</Наименование>
    <ЦенаПродажи>999</ЦенаПродажи>
    <Количество>5</Количество>
    <Группа>Девочки</Группа>
  </Товар>
</КоммерческаяИнформация>'''
        count_before = Product.objects.count()
        resp = c.post(
            '/api/1c/import/',
            data=xml_data.encode('utf-8'),
            content_type='application/xml',
            **headers
        )
        assert resp.status_code == 200
        assert Product.objects.count() == count_before + 1
        product = Product.objects.get(onec_id='TEST-001')
        assert product.name == 'Тестовая кукла'
        assert product.price == Decimal('999')
        assert product.stock == 5

    def test_import_xml_updates_existing(self):
        from django.test import Client
        from apps.catalog.models import Product
        ProductFactory(onec_id='EXIST-001', price=Decimal('500.00'), stock=3)
        c = Client()
        headers = self._make_auth_headers()
        xml_data = '''<?xml version="1.0" encoding="UTF-8"?>
<КоммерческаяИнформация>
  <Товар>
    <Ид>EXIST-001</Ид>
    <Наименование>Обновлённый товар</Наименование>
    <ЦенаПродажи>750</ЦенаПродажи>
    <Количество>10</Количество>
    <Группа>Мальчики</Группа>
  </Товар>
</КоммерческаяИнформация>'''
        c.post('/api/1c/import/', data=xml_data.encode(), content_type='application/xml', **headers)
        product = Product.objects.get(onec_id='EXIST-001')
        assert product.price == Decimal('750')
        assert product.stock == 10
