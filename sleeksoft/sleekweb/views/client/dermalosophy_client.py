"""Các trang client của website Dermalosophy Việt Nam."""
import logging
import re

from django.conf import settings
from django.core.mail import send_mail
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.templatetags.static import static
from django.views.decorators.http import require_GET, require_POST

from ...models import Article, ContactMessage, Faq, Partner, Product, SiteSetting, Subscriber

logger = logging.getLogger(__name__)

TEMPLATE_DIR = 'sleekweb/dermalosophy/'
EMAIL_RE = re.compile(r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
PHONE_RE = re.compile(r'^[0-9 +().-]{8,}$')

# vị trí (px, theo thiết kế 1920px) của 3 thẻ "Thư viện kiến thức" trên trang chủ desktop
HOME_LIB_SLOTS = [
    {'img': 143, 'w': 525, 'txt': 143, 'p': 142, 'arrow': 230.15},
    {'img': 697, 'w': 526, 'txt': 698, 'p': 697, 'arrow': 785.15},
    {'img': 1252, 'w': 525, 'txt': 1253, 'p': 1252, 'arrow': 1340.15},
]


def _active_products():
    return Product.objects.filter(is_active=True)


def _home_products():
    """3 sản phẩm cho các ô cố định ở Trang chủ (thiết kế desktop có đúng 3 ô)."""
    items = list(_active_products().filter(show_on_home=True)[:3])
    return {'p1': items[0] if len(items) > 0 else None,
            'p2': items[1] if len(items) > 1 else None,
            'p3': items[2] if len(items) > 2 else None,
            'home_products': items}


def _published():
    return Article.objects.filter(is_published=True)


def _page(template, extra=None):
    @require_GET
    def view(request):
        ctx = {'domain': settings.DOMAIN}
        if extra:
            ctx.update(extra())
        return render(request, TEMPLATE_DIR + template, ctx)
    view.__name__ = 'dm_' + template.replace('-', '_').replace('.html', '')
    return view


def _home_ctx():
    arts = list(_published().filter(show_on_home=True)[:3])
    return {
        **_home_products(),
        'faqs': Faq.objects.filter(is_active=True),
        'home_articles': [dict(a=a, **HOME_LIB_SLOTS[i]) for i, a in enumerate(arts)],
    }


def _san_pham_ctx():
    products = _active_products()
    return {'products': products, 'has_other': any(p.category == 'khac' for p in products)}


def _kien_thuc_ctx():
    qs = _published()
    featured = qs.filter(is_featured=True).first()
    return {'featured': featured, 'articles': qs.exclude(pk=featured.pk) if featured else qs}


def _doi_tac_ctx():
    qs = Partner.objects.filter(is_active=True)
    return {'regions': [
        {'key': key, 'label': label, 'items': [p for p in qs if p.region == key]}
        for key, label in Partner.REGIONS
    ]}


dm_home = _page('index.html', _home_ctx)
dm_san_pham = _page('san-pham.html', _san_pham_ctx)
dm_kien_thuc = _page('kien-thuc.html', _kien_thuc_ctx)
dm_ve_dermalosophy = _page('ve-dermalosophy.html', _san_pham_ctx)
dm_doi_tac = _page('doi-tac.html', _doi_tac_ctx)
dm_lien_he = _page('lien-he.html')
dm_phap_ly = _page('phap-ly.html')
dm_bao_mat = _page('bao-mat.html')


@require_GET
def dm_product(request, slug):
    product = get_object_or_404(_active_products().prefetch_related('images', 'faqs'), slug=slug)
    # 2 sản phẩm liên quan (thiết kế có 2 ô): ưu tiên cùng nhóm nhu cầu
    others = _active_products().exclude(pk=product.pk)
    related = list(others.filter(category=product.category)[:2])
    related += list(others.exclude(pk__in=[p.pk for p in related])[:2 - len(related)])
    fallback = static('dermalosophy/assets/library.webp')
    gallery = product.gallery() or [fallback]
    url = lambda f: f.url if f else ''
    return render(request, TEMPLATE_DIR + 'product.html', {
        'product': product, 'gallery': gallery, 'steps': product.step_list(),
        'banner_url': url(product.banner_image) or url(product.story_image) or gallery[0],
        'box_url': url(product.box_image) or url(product.image),
        'faqs': list(product.faqs.all()) or list(Faq.objects.filter(is_active=True)[:5]),
        'r1': related[0] if related else None, 'r2': related[1] if len(related) > 1 else None,
        'related': related,
    })


@require_GET
def dm_article(request, slug):
    article = get_object_or_404(_published(), slug=slug)
    related = _published().filter(category=article.category).exclude(pk=article.pk)[:3]
    if len(related) < 3:
        related = _published().exclude(pk=article.pk)[:3]
    return render(request, TEMPLATE_DIR + 'article.html', {'article': article, 'related': related})


@require_POST
def dm_newsletter(request):
    email = (request.POST.get('email') or '').strip().lower()
    if not EMAIL_RE.match(email) or len(email) > 254:
        return JsonResponse({'success': False, 'message': 'Vui lòng nhập email hợp lệ.'}, status=400)
    _, created = Subscriber.objects.get_or_create(email=email)
    if not created:
        return JsonResponse({'success': True, 'message': 'Email này đã đăng ký nhận bản tin. Cảm ơn bạn!'})
    return JsonResponse({'success': True, 'message': 'Cảm ơn bạn đã đăng ký nhận bản tin!'})


@require_POST
def dm_contact(request):
    data = {k: (request.POST.get(k) or '').strip() for k in ('name', 'org', 'phone', 'email', 'topic', 'msg')}
    errors = [k for k in ('name', 'org', 'phone', 'email', 'msg') if not data[k]]
    if data['email'] and not EMAIL_RE.match(data['email']):
        errors.append('email')
    if data['phone'] and not PHONE_RE.match(data['phone']):
        errors.append('phone')
    if not request.POST.get('agree'):
        errors.append('agree')
    if errors:
        return JsonResponse({'success': False, 'message': 'Vui lòng kiểm tra lại các thông tin bắt buộc.', 'errors': errors}, status=400)

    msg = ContactMessage.objects.create(
        name=data['name'][:255], org=data['org'][:255], phone=data['phone'][:50],
        email=data['email'], topic=data['topic'][:255], message=data['msg'],
    )

    site = SiteSetting.load()
    recipient = site.contact_receiver or settings.EMAIL_HOST_USER
    try:
        send_mail(
            subject=f'[Dermalosophy] Liên hệ mới từ {msg.name}',
            message=(f'Họ và tên: {msg.name}\nClinic / cơ sở: {msg.org}\nSố điện thoại: {msg.phone}\n'
                     f'Email: {msg.email}\nQuan tâm đến: {msg.topic}\n\nNội dung:\n{msg.message}\n'),
            from_email=settings.EMAIL_HOST_USER,
            recipient_list=[recipient],
        )
    except Exception:
        # thông tin đã lưu trong trang quản trị, lỗi gửi mail không làm hỏng trải nghiệm người dùng
        logger.exception('Không gửi được email thông báo liên hệ #%s', msg.pk)
    return JsonResponse({'success': True, 'message': 'Cảm ơn bạn! Cosbeauty sẽ liên hệ lại trong thời gian sớm nhất.'})
