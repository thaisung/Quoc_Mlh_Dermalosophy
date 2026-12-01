from django.conf import settings

from .models import SeoPage, SiteSetting


def site_base():
    """Địa chỉ gốc của tên miền chính (VD https://dermalosophy.com.vn), lấy từ DOMAIN trong .env."""
    d = (getattr(settings, 'DOMAIN', '') or '').rstrip('/')
    return d if d.startswith(('http://', 'https://')) else ''


def dm_site(request):
    """Đưa `site` (thông tin website) và `seo` (SEO của trang hiện tại) vào mọi template phía client."""
    if request.path.startswith(('/admin', '/ckeditor')):
        return {}
    match = getattr(request, 'resolver_match', None)
    name = match.url_name if match else None
    seo = SeoPage.objects.filter(page=name).first() if name else None
    base = site_base()
    return {'site': SiteSetting.load(), 'seo': seo,
            'canonical_url': (base + request.path) if base else request.build_absolute_uri(request.path)}
