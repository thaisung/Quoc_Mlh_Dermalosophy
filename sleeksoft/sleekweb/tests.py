"""Bộ test toàn bộ website + trang quản trị Dermalosophy.

    python manage.py test sleekweb

Chạy trên database test riêng (tự tạo rồi xoá), ảnh ghi vào thư mục tạm -> không ảnh hưởng dữ liệu thật.
"""
import io
import json
import re
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.core import mail
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .images import optimize
from .models import (Article, ContactMessage, Faq, Partner, Product, ProductFaq, ProductImage, Redirect, SeoPage,
                     SiteSetting, Subscriber, vn_slugify)

TMP_MEDIA = tempfile.mkdtemp(prefix='dm-test-media-')
STATIC_PAGES = ['dm_home', 'dm_san_pham', 'dm_kien_thuc', 'dm_ve_dermalosophy', 'dm_doi_tac', 'dm_lien_he',
                'dm_phap_ly', 'dm_bao_mat']


def png_bytes(size=(3000, 2000), mode='RGB'):
    im = Image.new(mode, size, (200, 150, 120, 0) if mode == 'RGBA' else (200, 150, 120))  # RGBA: nền trong suốt
    for x in range(0, size[0], 50):
        for y in range(0, size[1], 50):
            im.putpixel((x, y), (10, 10, 10, 255) if mode == 'RGBA' else (10, 10, 10))
    b = io.BytesIO()
    im.save(b, 'PNG')
    return b.getvalue()


def formset_data(prefix, objs, extra_fields):
    d = {f'{prefix}-TOTAL_FORMS': len(objs), f'{prefix}-INITIAL_FORMS': len(objs),
         f'{prefix}-MIN_NUM_FORMS': 0, f'{prefix}-MAX_NUM_FORMS': 1000}
    for i, o in enumerate(objs):
        d[f'{prefix}-{i}-id'] = o.pk
        for f in extra_fields:
            d[f'{prefix}-{i}-{f}'] = getattr(o, f)
    return d


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_dermalosophy', stdout=io.StringIO())
        cls.admin = get_user_model().objects.create_superuser('admin_test', 'a@b.vn', 'MatKhau#2026')

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.c = self.client
        self.a = self.client_class()
        self.a.force_login(self.admin)

    def assert_page_ok(self, url, client=None):
        r = (client or self.c).get(url)
        self.assertEqual(r.status_code, 200, url)
        html = r.content.decode()
        self.assertNotRegex(html, r'\{\{|\{%', f'thẻ template chưa được xử lý ở {url}')
        missing = [s for s in set(re.findall(r'/static/([^"\')\s?]+)', html)) if not finders.find(s)]
        self.assertEqual(missing, [], f'thiếu file tĩnh ở {url}')
        return html


class WebsiteTests(Base):
    def test_all_static_pages(self):
        for name in STATIC_PAGES:
            self.assert_page_ok(reverse(name))

    def test_product_pages(self):
        for p in Product.objects.all():
            html = self.assert_page_ok(p.get_absolute_url())
            self.assertIn(p.name, html)
            self.assertEqual(html.count('class="g-th'), p.images.count())

    def test_article_pages(self):
        for a in Article.objects.all():
            html = self.assert_page_ok(a.get_absolute_url())
            self.assertIn(a.title, html)

    def test_home_uses_first_three_products(self):
        html = self.assert_page_ok('/')
        for p in Product.objects.filter(show_on_home=True)[:3]:
            self.assertIn(p.get_absolute_url(), html)
        self.assertIn('class="stick"', html)

    def test_home_with_fewer_than_three_products(self):
        Product.objects.order_by('-order').first().delete()
        html = self.assert_page_ok('/')
        self.assertNotIn('class="stick"', html)          # khối câu chuyện cần đủ 3 sản phẩm
        self.assertEqual(html.count('class="ov card-ov"'), 2)

    def test_minimal_product_page(self):
        p = Product.objects.create(name='Đơn giản')       # không ảnh, không nội dung
        self.assertEqual(p.slug, 'don-gian')
        html = self.assert_page_ok(p.get_absolute_url())
        self.assertNotIn('class="ba ', html)              # không có Before/After
        self.assertIn('library.webp', html)               # ảnh dự phòng

    def test_hidden_product_and_article_404(self):
        p = Product.objects.first()
        p.is_active = False
        p.save()
        self.assertEqual(self.c.get(p.get_absolute_url()).status_code, 404)
        a = Article.objects.first()
        a.is_published = False
        a.save()
        self.assertEqual(self.c.get(a.get_absolute_url()).status_code, 404)

    def test_site_settings_and_seo_applied(self):
        s = SiteSetting.load()
        s.phone = '0900 111 222'
        s.save()
        seo = SeoPage.objects.get(page='dm_home')
        seo.title = 'Tiêu đề SEO thử'
        seo.save()
        html = self.c.get('/').content.decode()
        self.assertIn('0900 111 222', html)
        self.assertIn('tel:0900111222', html)
        self.assertIn('<title>Tiêu đề SEO thử</title>', html)

    def test_partners_page(self):
        Partner.objects.create(region='bac', city='Hà Nội', name='Clinic ABC', address='1 Tràng Tiền', phone='024 999')
        html = self.assert_page_ok(reverse('dm_doi_tac'))
        self.assertIn('Clinic ABC', html)
        self.assertNotIn('024 999', html)                # không hiện số điện thoại đối tác
        self.assertIn('data-l="C"', html)               # chưa có logo -> chữ cái đầu
        self.assertIn('href="https://www.google.com/maps/search/?api=1', html)   # chưa có link -> tìm trên bản đồ
        Partner.objects.update(logo='partner/abc.webp', link_url='https://abc.vn/')
        self.assertContains(self.c.get(reverse('dm_doi_tac')), 'class="pt-more" href="https://abc.vn/"')
        self.assertIn('partner/abc.webp', self.c.get(reverse('dm_doi_tac')).content.decode())
        self.assertIn('đang được cập nhật', html)        # miền Nam chưa có đối tác

    def test_contact_cta_link(self):
        p = Product.objects.first()
        p.contact_url = 'https://zalo.me/0982762783'
        p.save()
        html = self.c.get(p.get_absolute_url()).content.decode()
        self.assertIn('href="https://zalo.me/0982762783" target="_blank"', html)

    def test_sitemap_robots_404(self):
        r = self.c.get('/sitemap.xml')
        self.assertEqual(r.status_code, 200)
        body = r.content.decode()
        for p in Product.objects.all():
            self.assertIn(p.get_absolute_url(), body)
        self.assertIn('Disallow: /admin/', self.c.get('/robots.txt').content.decode())
        r = self.c.get('/khong-ton-tai')
        self.assertEqual(r.status_code, 404)
        self.assertIn('Không tìm thấy trang', r.content.decode())


class FormApiTests(Base):
    def setUp(self):
        super().setUp()
        self.c = self.client_class(enforce_csrf_checks=True)
        html = self.c.get(reverse('dm_lien_he')).content.decode()
        self.token = re.search(r'TK="([^"]+)"', html).group(1)

    def post(self, name, data):
        return self.c.post(reverse(name), data, HTTP_X_CSRFTOKEN=self.token)

    def test_newsletter(self):
        self.assertEqual(self.post('dm_newsletter', {'email': 'sai'}).status_code, 400)
        r = self.post('dm_newsletter', {'email': 'Khach@Mail.vn'})
        self.assertTrue(r.json()['success'])
        self.assertTrue(self.post('dm_newsletter', {'email': 'khach@mail.vn'}).json()['success'])  # trùng: không lỗi
        self.assertEqual(Subscriber.objects.count(), 1)

    def test_contact(self):
        self.assertEqual(self.post('dm_contact', {'name': 'A'}).status_code, 400)
        r = self.post('dm_contact', {'name': 'An', 'org': 'Clinic', 'phone': '0900 000 000', 'email': 'an@x.vn',
                                     'topic': 'Khác', 'msg': 'Xin chào', 'agree': 'on'})
        self.assertTrue(r.json()['success'])
        self.assertEqual(ContactMessage.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_csrf_required(self):
        r = self.client_class(enforce_csrf_checks=True).post(reverse('dm_newsletter'), {'email': 'x@y.vn'})
        self.assertEqual(r.status_code, 403)


class AdminTests(Base):
    SECTIONS = ['site', 'seo', 'redirects', 'products', 'articles', 'partners', 'faqs', 'contacts', 'subscribers']

    def test_login_required_and_login(self):
        anon = self.client_class()
        r = anon.get('/admin/products/')
        self.assertEqual(r.status_code, 302)
        self.assertIn('/admin/login', r['Location'])
        bad = anon.post('/admin/login', {'username': 'admin_test', 'password': 'sai'})
        self.assertContains(bad, 'không đúng')
        ok = anon.post('/admin/login', {'username': 'admin_test', 'password': 'MatKhau#2026', 'remember': '1'})
        self.assertEqual(ok.status_code, 302)
        self.assertFalse(anon.session.get_expire_at_browser_close())
        anon2 = self.client_class()
        anon2.post('/admin/login', {'username': 'admin_test', 'password': 'MatKhau#2026'})
        self.assertTrue(anon2.session.get_expire_at_browser_close())

    def test_open_redirect_blocked(self):
        anon = self.client_class()
        r = anon.post('/admin/login?next=https://evil.com', {'username': 'admin_test', 'password': 'MatKhau#2026'})
        self.assertEqual(r['Location'], reverse('adm_dashboard'))

    def test_every_admin_page_opens(self):
        pages = ['/admin/', '/admin/account', '/admin/subscribers/export']
        for s in self.SECTIONS:
            pages.append(f'/admin/{s}/')
        for s in ['products', 'articles', 'partners', 'faqs']:
            pages.append(f'/admin/{s}/add')
        for model, s in [(Product, 'products'), (Article, 'articles'), (SeoPage, 'seo')]:
            pages.append(f'/admin/{s}/{model.objects.first().pk}/')
        for url in pages:
            r = self.a.get(url, follow=True)
            self.assertEqual(r.status_code, 200, url)

    def test_list_search_and_filter(self):
        r = self.a.get('/admin/articles/?q=chống nắng')
        self.assertContains(r, 'Thoa kem chống nắng')
        r = self.a.get('/admin/products/?f=mau')
        self.assertContains(r, 'PIGMENTO')
        self.assertNotContains(r, 'ACN BIO GEL')

    def test_crud_partner_and_faq(self):
        r = self.a.post('/admin/partners/add', {'region': 'nam', 'city': 'TP.HCM', 'name': 'Clinic Đông', 'is_active': 'on', 'order': 0})
        self.assertEqual(r.status_code, 302)
        p = Partner.objects.get(name='Clinic Đông')
        self.a.post(f'/admin/partners/{p.pk}/', {'region': 'nam', 'city': 'TP.HCM', 'name': 'Clinic Đông 2', 'order': 1})
        p.refresh_from_db()
        self.assertEqual(p.name, 'Clinic Đông 2')
        self.assertFalse(p.is_active)
        self.a.post(f'/admin/partners/{p.pk}/', {'region': 'nam', 'city': 'TP.HCM', 'name': 'Clinic Đông 2', 'order': 1,
                                                 'logo': SimpleUploadedFile('logo.png', png_bytes((400, 400)), 'image/png')})
        p.refresh_from_db()
        self.assertTrue(p.logo.name.startswith('partner/'))
        self.assertContains(self.a.get('/admin/partners/'), p.logo.url)
        self.a.post(f'/admin/partners/{p.pk}/delete')
        self.assertFalse(Partner.objects.filter(pk=p.pk).exists())
        n = Faq.objects.count()
        self.a.post('/admin/faqs/add', {'question': 'Hỏi?', 'answer': 'Đáp.', 'is_active': 'on', 'order': 9})
        self.assertEqual(Faq.objects.count(), n + 1)

    def test_delete_requires_post_and_singletons_protected(self):
        p = Product.objects.first()
        self.assertEqual(self.a.get(f'/admin/products/{p.pk}/delete').status_code, 405)
        self.assertEqual(self.a.post(f'/admin/site/{SiteSetting.load().pk}/delete').status_code, 404)
        self.assertEqual(self.a.get('/admin/seo/add').status_code, 404)
        self.assertEqual(self.a.get('/admin/khong-co/').status_code, 404)

    def product_post_data(self, p, **kw):
        fields = ['name', 'slug', 'category', 'tag', 'price_label', 'order', 'short_description', 'image_alt',
                  'contact_url', 'content', 'how_to_use', 'application', 'key_ingredient_title', 'ingredients',
                  'story_title', 'story_text', 'tab_title', 'tab_text', 'seo_title', 'seo_description']
        d = {f: getattr(p, f) for f in fields}
        d.update({'is_active': 'on', 'show_on_home': 'on'})
        d.update(formset_data('images', list(p.images.all()), ['order']))
        d.update(formset_data('faqs', list(p.faqs.all()), ['question', 'answer', 'order']))
        d.update(kw)
        return d

    def test_add_product_with_gallery_faq_and_webp(self):
        data = {'name': 'Serum Đặc Biệt', 'category': 'khac', 'price_label': '450.000đ', 'order': 9, 'is_active': 'on',
                'how_to_use': 'Bước 1\nBước 2',
                'image': SimpleUploadedFile('the.png', png_bytes(), 'image/png'),
                'images-TOTAL_FORMS': 3, 'images-INITIAL_FORMS': 0, 'images-MIN_NUM_FORMS': 0, 'images-MAX_NUM_FORMS': 1000,
                'images-0-image': SimpleUploadedFile('g1.png', png_bytes((1200, 900)), 'image/png'), 'images-0-order': 0,
                'images-1-order': 1, 'images-2-order': 2,      # dòng trống có số thứ tự -> phải được bỏ qua
                'faqs-TOTAL_FORMS': 2, 'faqs-INITIAL_FORMS': 0, 'faqs-MIN_NUM_FORMS': 0, 'faqs-MAX_NUM_FORMS': 1000,
                'faqs-0-question': 'Dùng thế nào?', 'faqs-0-answer': 'Như hướng dẫn.', 'faqs-0-order': 0, 'faqs-1-order': 1}
        r = self.a.post('/admin/products/add', data, follow=True)
        self.assertEqual(r.status_code, 200)
        p = Product.objects.get(name='Serum Đặc Biệt')
        self.assertEqual(p.slug, 'serum-dac-biet')
        self.assertTrue(p.image.name.endswith('.webp'))
        self.assertLessEqual(max(Image.open(p.image.path).size), 2560)
        self.assertEqual(p.images.count(), 1)
        self.assertEqual(p.faqs.count(), 1)
        self.assertContains(r, 'Đã tự động tối ưu')
        html = self.assert_page_ok(p.get_absolute_url())
        self.assertIn('Dùng thế nào?', html)
        self.assertEqual(html.count('<span class="num">'), 2)

    def test_edit_product_clear_image_and_delete_gallery(self):
        p = Product.objects.get(slug='acn-bio-gel')
        g = list(p.images.all())
        data = self.product_post_data(p, **{'banner_image-clear': 'on', 'images-0-DELETE': 'on', 'continue': '1'})
        r = self.a.post(f'/admin/products/{p.pk}/', data)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r['Location'], f'/admin/products/{p.pk}/')
        p.refresh_from_db()
        self.assertFalse(p.banner_image)
        self.assertEqual(p.images.count(), len(g) - 1)
        self.assert_page_ok(p.get_absolute_url())

    def test_ajax_save_returns_redirect(self):
        p = Product.objects.first()
        r = self.a.post(f'/admin/products/{p.pk}/', self.product_post_data(p), HTTP_X_DM_AJAX='1')
        self.assertEqual(json.loads(r.content)['redirect'], '/admin/products/')
        bad = self.a.post(f'/admin/products/{p.pk}/', self.product_post_data(p, name=''), HTTP_X_DM_AJAX='1')
        self.assertEqual(bad.status_code, 200)
        self.assertIn('text/html', bad['Content-Type'])

    def test_invalid_contact_url(self):
        p = Product.objects.first()
        r = self.a.post(f'/admin/products/{p.pk}/', self.product_post_data(p, contact_url='abc xyz'))
        self.assertContains(r, 'Đường dẫn chưa hợp lệ')
        self.a.post(f'/admin/products/{p.pk}/', self.product_post_data(p, contact_url='zalo.me/1'))
        p.refresh_from_db()
        self.assertEqual(p.contact_url, 'https://zalo.me/1')

    def test_contact_message_and_export(self):
        m = ContactMessage.objects.create(name='B', org='C', phone='0900000000', email='b@c.vn', message='Hi')
        self.assertContains(self.a.get('/admin/'), 'Liên hệ chưa xử lý')
        self.a.post(f'/admin/contacts/{m.pk}/', {'is_read': 'on', 'note': 'Đã gọi'})
        m.refresh_from_db()
        self.assertTrue(m.is_read)
        Subscriber.objects.create(email='x@y.vn')
        r = self.a.get('/admin/subscribers/export')
        self.assertIn('x@y.vn', r.content.decode('utf-8-sig'))

    def test_account_change_password(self):
        r = self.a.post('/admin/account', {'save_password': '1', 'old_password': 'MatKhau#2026',
                                             'new_password1': 'MoiMatKhau#99', 'new_password2': 'MoiMatKhau#99'})
        self.assertEqual(r.status_code, 302)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.check_password('MoiMatKhau#99'))


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class ImageAndUtilTests(TestCase):
    def test_vietnamese_slug(self):
        self.assertEqual(vn_slugify('Đối tác Đà Nẵng'), 'doi-tac-da-nang')

    def test_optimize_rules(self):
        new, before, after = optimize(ContentFile(png_bytes((4000, 3000))), name='lon.png')
        self.assertTrue(new.name.endswith('.webp'))
        self.assertLess(after, before)
        self.assertEqual(max(Image.open(new).size), 2560)
        logo = optimize(ContentFile(png_bytes((800, 400), 'RGBA')), name='logo.png')
        self.assertEqual(Image.open(logo[0]).mode, 'RGBA')            # giữ nền trong suốt
        small = io.BytesIO()
        Image.new('RGB', (500, 300), 'red').save(small, 'WEBP')
        self.assertIsNone(optimize(ContentFile(small.getvalue()), name='a.webp'))   # WebP vừa khổ: giữ nguyên
        self.assertIsNone(optimize(ContentFile(b'%PDF-1.4'), name='a.pdf'))        # không phải ảnh

    def test_ckeditor_storage_converts(self):
        from ckeditor_uploader.utils import storage
        name = storage.save('CKeditor/x.png', ContentFile(png_bytes((900, 600))))
        self.assertTrue(name.endswith('.webp'))



class ServiceEndTests(Base):
    """SERVICE_END trong .env: để trống = bình thường; có ngày = từ 00:00 ngày đó trả trang tạm ngưng."""

    def fresh(self):
        c = self.client_class()
        return c

    @override_settings(SERVICE_END='')
    def test_empty_means_open(self):
        self.assertEqual(self.fresh().get('/').status_code, 200)

    @override_settings(SERVICE_END='2099-12-31')
    def test_future_date_open(self):
        self.assertEqual(self.fresh().get('/').status_code, 200)

    @override_settings(SERVICE_END='2000-01-01', SERVICE_CONTACT='Zalo 0900')
    def test_past_date_paused(self):
        c = self.fresh()
        r = c.get('/')
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r['Retry-After'], '86400')
        self.assertContains(r, 'Tạm ngưng hoạt động', status_code=503)
        self.assertNotContains(r, 'thanh toán', status_code=503)      # người xem không thấy lý do
        for url in ['/products', '/api/newsletter', '/admin/login']:
            self.assertEqual(c.get(url).status_code, 503, url)
        r = c.get('/admin/')
        self.assertContains(r, 'chưa hoàn tất thanh toán', status_code=503)
        self.assertContains(r, 'Zalo 0900', status_code=503)
        self.assertEqual(c.get('/robots.txt').status_code, 200)

    def test_today_paused(self):
        from django.utils import timezone
        with self.settings(SERVICE_END=timezone.localdate().isoformat()):
            self.assertEqual(self.fresh().get('/').status_code, 503)

    @override_settings(SERVICE_END='ngay-sai')
    def test_invalid_value_ignored(self):
        self.assertEqual(self.fresh().get('/').status_code, 200)

    def test_nothing_visible_in_admin(self):
        html = self.a.get('/admin/').content.decode()
        for word in ('SERVICE_END', 'khoá', 'thanh toán'):
            self.assertNotIn(word, html)


class DomainTests(Base):
    @override_settings(DOMAIN='https://dermalosophy.com.vn')
    def test_canonical_and_robots_use_main_domain(self):
        p = Product.objects.first()
        for url in ['/', reverse('dm_san_pham'), p.get_absolute_url(), Article.objects.first().get_absolute_url()]:
            html = self.client.get(url, HTTP_HOST='dermalosophy.vn').content.decode()
            self.assertIn(f'<link rel="canonical" href="https://dermalosophy.com.vn{url}">', html)
        r = self.client.get('/robots.txt')
        self.assertIn('Sitemap: https://dermalosophy.com.vn/sitemap.xml', r.content.decode())

    def test_maintenance_and_410_pages_render(self):
        from django.template.loader import render_to_string
        self.assertIn('Website đang bảo trì', render_to_string('sleekweb/maintenance.html'))
        self.assertIn('Trang không còn tồn tại', render_to_string('sleekweb/410.html'))


class EnglishUrlTests(Base):
    def test_new_urls(self):
        for url in ['/products', '/knowledge', '/about', '/partners', '/contact', '/legal', '/privacy-policy']:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        p = Product.objects.first()
        self.assertTrue(p.get_absolute_url().startswith('/products/'))
        self.assertTrue(Article.objects.first().get_absolute_url().startswith('/knowledge/'))

    def test_old_vietnamese_urls_redirect_301(self):
        p = Product.objects.first()
        for old, new in [('/san-pham', '/products'), (f'/san-pham/{p.slug}', f'/products/{p.slug}'),
                         ('/kien-thuc', '/knowledge'), ('/ve-dermalosophy', '/about'), ('/doi-tac', '/partners'),
                         ('/lien-he', '/contact'), ('/thong-tin-phap-ly', '/legal'),
                         ('/chinh-sach-bao-mat', '/privacy-policy'), ('/san-pham?q=gel', '/products?q=gel')]:
            r = self.client.get(old)
            self.assertEqual(r.status_code, 301, old)
            self.assertEqual(r['Location'], new, old)


class BreadcrumbTests(Base):
    """Mọi trang (trừ trang chủ) có dòng "Trang chủ / ..." bấm được + 1 khối BreadcrumbList cho Google."""

    def crumbs(self, url):
        html = self.assert_page_ok(url)
        navs = re.findall(r'<nav class="crumb[^"]*" aria-label="Breadcrumb">(.*?)</nav>', html)
        lds = re.findall(r'<script type="application/ld\+json">(\{"@context": "https://schema.org", '
                         r'"@type": "BreadcrumbList".*?)</script>', html)
        return navs, lds

    def test_home_has_none(self):
        self.assertEqual(self.crumbs('/'), ([], []))

    def test_every_subpage(self):
        p, a = Product.objects.first(), Article.objects.first()
        cases = {'/products': ['/', '/products'], '/knowledge': ['/', '/knowledge'], '/about': ['/', '/about'],
                 '/partners': ['/', '/partners'], '/contact': ['/', '/contact'], '/legal': ['/', '/legal'],
                 '/privacy-policy': ['/', '/privacy-policy'],
                 p.get_absolute_url(): ['/', '/products', p.get_absolute_url()],
                 a.get_absolute_url(): ['/', '/knowledge', a.get_absolute_url()]}
        for url, chain in cases.items():
            navs, lds = self.crumbs(url)
            self.assertTrue(navs, url)
            self.assertEqual(len(lds), 1, f'{url}: phải có đúng 1 BreadcrumbList')
            self.assertEqual(re.findall(r'href="([^"]+)"', navs[0]), chain, url)   # mục nào cũng là link
            data = json.loads(lds[0])
            self.assertEqual([i['item'].split('://', 1)[1].split('/', 1)[1] for i in data['itemListElement']],
                             [c.lstrip('/') for c in chain], url)
            self.assertIn('aria-current="page"', navs[0])
        self.assertIn(a.title, self.crumbs(a.get_absolute_url())[0][0])
        self.assertIn(p.name, self.crumbs(p.get_absolute_url())[0][0])


from sleekweb.views.admin.dm_admin import LOGIN_MAX_FAILS  # noqa: E402


class LoginMessageTests(Base):
    """Đăng nhập admin báo rõ sai tên hay sai mật khẩu, và tạm khoá khi sai quá nhiều lần."""

    def setUp(self):
        super().setUp()
        from django.core.cache import caches
        self.guard = caches['login']
        self.guard.clear()
        self.addCleanup(self.guard.clear)

    def post(self, u, p, ip='1.2.3.4'):
        return self.client_class().post(reverse('adm_login'), {'username': u, 'password': p}, HTTP_X_REAL_IP=ip)

    def test_specific_messages(self):
        html = self.post('khong_co_ai', 'x').content.decode()
        self.assertIn('Tên đăng nhập không tồn tại.', html)
        self.assertIn(f'Còn {LOGIN_MAX_FAILS - 1} lần thử.', html)       # lần sai nào cũng báo số lần còn lại
        html = self.post('admin_test', 'sai').content.decode()
        self.assertIn('Mật khẩu không đúng.', html)
        self.assertIn('inp bad', html)
        self.assertEqual(self.post('admin_test', 'MatKhau#2026').status_code, 302)

    def test_inactive_and_non_staff(self):
        U = get_user_model()
        U.objects.create_user('nhanvien', password='MatKhau#2026')
        self.assertIn('không có quyền quản trị', self.post('nhanvien', 'MatKhau#2026').content.decode())
        U.objects.create_user('nghiviec', password='MatKhau#2026', is_staff=True, is_active=False)
        self.assertIn('đã bị vô hiệu hoá', self.post('nghiviec', 'MatKhau#2026').content.decode())

    def test_lockout_after_too_many_fails(self):
        for i in range(LOGIN_MAX_FAILS):
            html = self.post('admin_test', f'sai{i}').content.decode()
        self.assertIn('tạm khoá', html)
        r = self.post('admin_test', 'MatKhau#2026')          # đúng mật khẩu nhưng đang bị khoá
        self.assertEqual(r.status_code, 200)
        self.assertIn('Vui lòng thử lại sau', r.content.decode())
        self.assertEqual(self.post('admin_test', 'MatKhau#2026', ip='5.6.7.8').status_code, 302)  # IP khác không ảnh hưởng

    def test_success_resets_counter(self):
        for i in range(3):
            self.post('admin_test', 'sai')
        self.assertEqual(self.post('admin_test', 'MatKhau#2026').status_code, 302)
        self.assertIsNone(self.guard.get('fail:1.2.3.4'))

    def test_broken_counter_never_breaks_login(self):
        from unittest import mock
        with mock.patch.object(self.guard, 'get', side_effect=PermissionError), \
             mock.patch.object(self.guard, 'set', side_effect=PermissionError), \
             self.assertLogs('sleekweb.views.admin.dm_admin', 'ERROR'):
            self.assertIn('Mật khẩu không đúng.', self.post('admin_test', 'sai').content.decode())
            self.assertEqual(self.post('admin_test', 'MatKhau#2026').status_code, 302)


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class RedirectTests(Base):
    def test_manual_redirect_keeps_query_and_counts(self):
        Redirect.objects.create(old_path='https://dermalosophy.com.vn/knowledge/bai-cu/', new_path='/about')
        r = self.c.get('/knowledge/bai-cu?utm=fb')
        self.assertEqual(r.status_code, 301)
        self.assertEqual(r['Location'], '/about?utm=fb')
        self.assertEqual(Redirect.objects.get().hits, 1)

    def test_redirect_never_hides_existing_page(self):
        a = Article.objects.first()
        Redirect.objects.create(old_path=a.get_absolute_url(), new_path='/about')
        self.assertEqual(self.c.get(a.get_absolute_url()).status_code, 200)

    def test_slug_change_creates_redirect_and_flattens_chain(self):
        a = Article.objects.first()
        url1 = a.get_absolute_url()
        a.slug = 'ten-moi-1'; a.save()
        a.slug = 'ten-moi-2'; a.save()
        for old in (url1, '/knowledge/ten-moi-1'):
            r = self.c.get(old)
            self.assertEqual((r.status_code, r['Location']), (301, '/knowledge/ten-moi-2'))
        a.slug = url1.rsplit('/', 1)[1]; a.save()        # đổi về tên cũ: link cũ là trang thật, không chuyển hướng
        self.assertEqual(self.c.get(url1).status_code, 200)
        self.assertFalse(Redirect.objects.filter(old_path=url1).exists())

    def test_delete_redirects_to_listing(self):
        p = Product.objects.first()
        url = p.get_absolute_url()
        p.delete()
        r = self.c.get(url)
        self.assertEqual((r.status_code, r['Location']), (301, '/products'))

    def test_admin_crud(self):
        r = self.a.post('/admin/redirects/add', {'old_path': '/knowledge/a/', 'new_path': '/knowledge/a', 'note': ''})
        self.assertContains(r, 'phải khác')
        r = self.a.post('/admin/redirects/add', {'old_path': '/knowledge/a/', 'new_path': '/about', 'note': 'x'})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Redirect.objects.get().old_path, '/knowledge/a')
        self.assertContains(self.a.get('/admin/redirects/'), '/knowledge/a')

