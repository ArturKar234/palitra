"""
tests/test_views.py
Тесты views: каталог, корзина, оформление заказа, аккаунты
"""
import pytest
from decimal import Decimal
from django.test import Client
from django.urls import reverse
from tests.factories import (
    UserFactory, ProductFactory, CategoryFactory,
    OrderFactory, PromoCodeFactory, ShopSettingsFactory
)


@pytest.fixture
def client():
    return Client()


@pytest.fixture
def auth_client():
    user = UserFactory()
    c = Client()
    c.force_login(user)
    c._user = user
    return c


@pytest.fixture
def shop():
    return ShopSettingsFactory()


# ─── КАТАЛОГ ────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestCatalogViews:

    def test_home_200(self, client, shop):
        url = reverse('catalog:home')
        resp = client.get(url)
        assert resp.status_code == 200

    def test_catalog_200(self, client, shop):
        resp = client.get(reverse('catalog:catalog'))
        assert resp.status_code == 200

    def test_catalog_shows_active_products(self, client, shop):
        p1 = ProductFactory(name='Кукла Маша', is_active=True)
        p2 = ProductFactory(name='Кукла Скрытая', is_active=False)
        resp = client.get(reverse('catalog:catalog'))
        assert 'Кукла Маша' in resp.content.decode()
        assert 'Кукла Скрытая' not in resp.content.decode()

    def test_category_page(self, client, shop):
        cat = CategoryFactory(name='Игрушки', slug='igrushki')
        url = reverse('catalog:category', kwargs={'slug': 'igrushki'})
        resp = client.get(url)
        assert resp.status_code == 200

    def test_product_detail(self, client, shop):
        p = ProductFactory(slug='test-product')
        url = reverse('catalog:product', kwargs={'slug': 'test-product'})
        resp = client.get(url)
        assert resp.status_code == 200
        assert p.name in resp.content.decode()

    def test_product_detail_404_inactive(self, client, shop):
        p = ProductFactory(slug='hidden-product', is_active=False)
        url = reverse('catalog:product', kwargs={'slug': 'hidden-product'})
        resp = client.get(url)
        assert resp.status_code == 404

    def test_search_htmx(self, client, shop):
        ProductFactory(name='Робот-конструктор')
        url = reverse('catalog:search') + '?q=Робот'
        resp = client.get(url, HTTP_HX_REQUEST='true')
        assert resp.status_code == 200
        assert 'Робот' in resp.content.decode()

    def test_catalog_price_filter(self, client, shop):
        ProductFactory(name='Дешёвый', price=Decimal('100.00'))
        ProductFactory(name='Дорогой', price=Decimal('9000.00'))
        resp = client.get(reverse('catalog:catalog') + '?price_max=500')
        content = resp.content.decode()
        assert 'Дешёвый' in content
        assert 'Дорогой' not in content

    def test_catalog_sort_price_asc(self, client, shop):
        ProductFactory(name='Средний', price=Decimal('500.00'))
        ProductFactory(name='Дешёвый', price=Decimal('100.00'))
        resp = client.get(reverse('catalog:catalog') + '?sort=price_asc')
        assert resp.status_code == 200


# ─── КОРЗИНА ────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestCartViews:

    def test_cart_empty(self, client, shop):
        resp = client.get(reverse('cart:cart'))
        assert resp.status_code == 200

    def test_add_to_cart(self, client, shop):
        product = ProductFactory(stock=5)
        resp = client.post(reverse('cart:add', kwargs={'product_id': product.pk}))
        assert resp.status_code in (200, 204, 302)
        # Проверяем корзину
        cart_resp = client.get(reverse('cart:cart'))
        assert product.name in cart_resp.content.decode()

    def test_add_to_cart_htmx(self, client, shop):
        product = ProductFactory(stock=5)
        resp = client.post(
            reverse('cart:add', kwargs={'product_id': product.pk}),
            HTTP_HX_REQUEST='true'
        )
        assert resp.status_code == 200

    def test_remove_from_cart(self, client, shop):
        product = ProductFactory(stock=5)
        client.post(reverse('cart:add', kwargs={'product_id': product.pk}))
        resp = client.post(reverse('cart:remove', kwargs={'product_id': product.pk}))
        assert resp.status_code in (200, 204)

    def test_cart_count_updates(self, client, shop):
        p1 = ProductFactory(stock=5)
        p2 = ProductFactory(stock=5)
        client.post(reverse('cart:add', kwargs={'product_id': p1.pk}))
        client.post(reverse('cart:add', kwargs={'product_id': p2.pk}))
        resp = client.get(reverse('cart:cart'))
        assert resp.status_code == 200


# ─── ОФОРМЛЕНИЕ ЗАКАЗА ───────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestCheckoutViews:

    def test_checkout_empty_cart_redirects(self, client, shop):
        resp = client.get(reverse('orders:checkout'))
        assert resp.status_code == 302  # redirects when cart empty

    def test_checkout_with_items(self, client, shop):
        product = ProductFactory(stock=5)
        client.post(reverse('cart:add', kwargs={'product_id': product.pk}))
        resp = client.get(reverse('orders:checkout'))
        assert resp.status_code == 200

    def test_checkout_submit_creates_order(self, client, shop):
        from apps.orders.models import Order
        product = ProductFactory(stock=5)
        client.post(reverse('cart:add', kwargs={'product_id': product.pk}))
        count_before = Order.objects.count()
        resp = client.post(reverse('orders:checkout'), {
            'name':            'Иванова Александра',
            'phone':           '+79001234567',
            'delivery_type':   'pickup',
            'payment_method':  'cash',
            'agree':           'on',
        })
        assert Order.objects.count() == count_before + 1

    def test_order_success_page(self, client, shop):
        order = OrderFactory()
        resp = client.get(reverse('orders:success', kwargs={'pk': order.pk}))
        assert resp.status_code == 200
        assert order.number in resp.content.decode()

    def test_order_track_page(self, client, shop):
        order = OrderFactory()
        resp = client.get(reverse('orders:track', kwargs={'uuid': order.uuid}))
        assert resp.status_code == 200
        assert order.number in resp.content.decode()

    def test_apply_promo_valid(self, client, shop):
        product = ProductFactory(stock=5)
        client.post(reverse('cart:add', kwargs={'product_id': product.pk}))
        PromoCodeFactory(code='СКИДКА10', discount=10)
        resp = client.post(
            reverse('orders:apply_promo'),
            {'promo_code': 'СКИДКА10'},
            HTTP_HX_REQUEST='true'
        )
        assert resp.status_code == 200
        assert 'СКИДКА10' in resp.content.decode()

    def test_apply_promo_invalid(self, client, shop):
        product = ProductFactory(stock=5)
        client.post(reverse('cart:add', kwargs={'product_id': product.pk}))
        resp = client.post(
            reverse('orders:apply_promo'),
            {'promo_code': 'НЕСУЩЕСТВУЕТ'},
            HTTP_HX_REQUEST='true'
        )
        assert resp.status_code == 200
        content = resp.content.decode()
        assert 'не найден' in content.lower() or 'error' in content.lower()


# ─── АККАУНТЫ ───────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestAccountViews:

    def test_login_page_200(self, client, shop):
        resp = client.get(reverse('accounts:login'))
        assert resp.status_code == 200

    def test_login_success(self, client, shop):
        user = UserFactory(phone='+79001234567')
        user.set_password('testpass123')
        user.save()
        resp = client.post(reverse('accounts:login'), {
            'phone': '+79001234567',
            'password': 'testpass123',
        })
        assert resp.status_code == 302

    def test_login_wrong_password(self, client, shop):
        user = UserFactory(phone='+79001234567')
        resp = client.post(reverse('accounts:login'), {
            'phone': '+79001234567',
            'password': 'wrongpass',
        })
        assert resp.status_code == 200  # остаётся на странице

    def test_register_page_200(self, client, shop):
        resp = client.get(reverse('accounts:register'))
        assert resp.status_code == 200

    def test_register_creates_user(self, client, shop):
        from apps.accounts.models import User
        count_before = User.objects.count()
        resp = client.post(reverse('accounts:register'), {
            'first_name': 'Александра',
            'last_name':  'Иванова',
            'phone':      '+79007654321',
            'password1':  'Str0ngPass!',
            'password2':  'Str0ngPass!',
            'agree':      'on',
        })
        assert User.objects.count() == count_before + 1

    def test_profile_requires_login(self, client, shop):
        resp = client.get(reverse('accounts:profile'))
        assert resp.status_code == 302
        assert 'login' in resp['Location']

    def test_profile_authenticated(self, auth_client, shop):
        resp = auth_client.get(reverse('accounts:profile'))
        assert resp.status_code == 200

    def test_my_orders_authenticated(self, auth_client, shop):
        resp = auth_client.get(reverse('accounts:my_orders'))
        assert resp.status_code == 200

    def test_wishlist_authenticated(self, auth_client, shop):
        resp = auth_client.get(reverse('accounts:wishlist'))
        assert resp.status_code == 200


# ─── АДМИН ПАНЕЛЬ ───────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestAdminPanelViews:

    def test_dashboard_requires_staff(self, client, shop):
        resp = client.get(reverse('admin_panel:dashboard'))
        assert resp.status_code == 302

    def test_dashboard_staff_200(self, shop):
        staff = UserFactory(is_staff=True)
        c = Client()
        c.force_login(staff)
        resp = c.get(reverse('admin_panel:dashboard'))
        assert resp.status_code == 200

    def test_orders_list_staff(self, shop):
        OrderFactory()
        staff = UserFactory(is_staff=True)
        c = Client()
        c.force_login(staff)
        resp = c.get(reverse('admin_panel:orders'))
        assert resp.status_code == 200

    def test_products_list_staff(self, shop):
        ProductFactory()
        staff = UserFactory(is_staff=True)
        c = Client()
        c.force_login(staff)
        resp = c.get(reverse('admin_panel:products'))
        assert resp.status_code == 200

    def test_settings_staff(self, shop):
        staff = UserFactory(is_staff=True)
        c = Client()
        c.force_login(staff)
        resp = c.get(reverse('admin_panel:settings'))
        assert resp.status_code == 200

    def test_order_status_change(self, shop):
        from apps.orders.models import Order
        order = OrderFactory(status='new')
        staff = UserFactory(is_staff=True)
        c = Client()
        c.force_login(staff)
        c.post(reverse('admin_panel:order_detail', kwargs={'pk': order.pk}), {
            'status':  'confirmed',
            'comment': 'Подтверждён менеджером',
        })
        order.refresh_from_db()
        assert order.status == 'confirmed'
