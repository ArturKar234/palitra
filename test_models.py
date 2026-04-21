"""
tests/test_models.py
Тесты моделей: User, Product, Order, Cart, PromoCode
"""
import pytest
from decimal import Decimal
from django.test import RequestFactory
from tests.factories import (
    UserFactory, ProductFactory, CategoryFactory,
    OrderFactory, PromoCodeFactory, ShopSettingsFactory
)


@pytest.mark.django_db
class TestUserModel:
    """Тесты модели пользователя"""

    def test_create_user_with_phone(self):
        user = UserFactory(phone='+79001234567')
        assert user.phone == '+79001234567'
        assert user.pk is not None

    def test_add_bonus(self):
        user = UserFactory(bonus_points=0)
        user.add_bonus(100)
        user.refresh_from_db()
        assert user.bonus_points == 100

    def test_add_bonus_accumulates(self):
        user = UserFactory(bonus_points=50)
        user.add_bonus(100)
        user.refresh_from_db()
        assert user.bonus_points == 150

    def test_spend_bonus_success(self):
        user = UserFactory(bonus_points=200)
        result = user.spend_bonus(100)
        user.refresh_from_db()
        assert result is True
        assert user.bonus_points == 100

    def test_spend_bonus_insufficient(self):
        user = UserFactory(bonus_points=50)
        result = user.spend_bonus(100)
        user.refresh_from_db()
        assert result is False
        assert user.bonus_points == 50  # не изменились

    def test_spend_bonus_exact(self):
        user = UserFactory(bonus_points=100)
        result = user.spend_bonus(100)
        assert result is True
        user.refresh_from_db()
        assert user.bonus_points == 0

    def test_str_returns_phone_if_no_name(self):
        user = UserFactory(phone='+79001234567', first_name='', last_name='')
        assert str(user) == '+79001234567'

    def test_str_returns_full_name(self):
        user = UserFactory(first_name='Александра', last_name='Иванова')
        assert 'Александра' in str(user)


@pytest.mark.django_db
class TestProductModel:
    """Тесты модели товара"""

    def test_create_product(self):
        product = ProductFactory(name='Машина BMW X6', price=Decimal('555.00'))
        assert product.name == 'Машина BMW X6'
        assert product.price == Decimal('555.00')
        assert product.pk is not None

    def test_in_stock_true(self):
        product = ProductFactory(stock=5)
        assert product.in_stock is True

    def test_in_stock_false(self):
        product = ProductFactory(stock=0)
        assert product.in_stock is False

    def test_discount_percent(self):
        product = ProductFactory(price=Decimal('400.00'), old_price=Decimal('500.00'))
        assert product.discount_percent == 20

    def test_no_discount(self):
        product = ProductFactory(price=Decimal('500.00'), old_price=None)
        assert product.discount_percent == 0

    def test_get_absolute_url(self):
        product = ProductFactory(slug='mashina-bmw-x6')
        url = product.get_absolute_url()
        assert 'mashina-bmw-x6' in url

    def test_category_relation(self):
        category = CategoryFactory(name='Мальчики')
        product  = ProductFactory(category=category)
        assert product.category.name == 'Мальчики'


@pytest.mark.django_db
class TestOrderModel:
    """Тесты модели заказа"""

    def test_order_number_generated(self):
        order = OrderFactory()
        assert order.number.startswith('P-')
        assert len(order.number) > 5

    def test_order_number_unique(self):
        o1 = OrderFactory()
        o2 = OrderFactory()
        assert o1.number != o2.number

    def test_order_default_status(self):
        order = OrderFactory()
        assert order.status == 'new'

    def test_order_tracking_url(self):
        order = OrderFactory()
        url = order.get_tracking_url()
        assert str(order.uuid) in url

    def test_order_total(self):
        order = OrderFactory(subtotal=Decimal('1000.00'), total=Decimal('1000.00'))
        assert order.total == Decimal('1000.00')


@pytest.mark.django_db
class TestPromoCode:
    """Тесты промокодов"""

    def test_valid_promo(self):
        promo = PromoCodeFactory(is_active=True)
        assert promo.is_valid() is True

    def test_inactive_promo(self):
        promo = PromoCodeFactory(is_active=False)
        assert promo.is_valid() is False

    def test_expired_promo(self):
        from datetime import date, timedelta
        promo = PromoCodeFactory(
            is_active=True,
            valid_until=date.today() - timedelta(days=1)
        )
        assert promo.is_valid() is False

    def test_max_uses_reached(self):
        promo = PromoCodeFactory(is_active=True, max_uses=5, used_count=5)
        assert promo.is_valid() is False

    def test_max_uses_not_reached(self):
        promo = PromoCodeFactory(is_active=True, max_uses=5, used_count=3)
        assert promo.is_valid() is True

    def test_no_limit_on_uses(self):
        promo = PromoCodeFactory(is_active=True, max_uses=None, used_count=9999)
        assert promo.is_valid() is True


@pytest.mark.django_db
class TestShopSettings:
    """Тесты настроек магазина (singleton)"""

    def test_get_creates_singleton(self):
        from apps.catalog.models import ShopSettings
        s1 = ShopSettings.get()
        s2 = ShopSettings.get()
        assert s1.pk == s2.pk == 1

    def test_default_threshold(self):
        from apps.catalog.models import ShopSettings
        s = ShopSettings.get()
        assert s.free_delivery_threshold is not None
        assert s.free_delivery_threshold >= 0
