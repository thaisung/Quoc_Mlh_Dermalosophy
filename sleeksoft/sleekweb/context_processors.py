from .models import SeoPage, SiteSetting


def dm_site(request):
    """Đưa `site` (thông tin website) và `seo` (SEO của trang hiện tại) vào mọi template phía client."""
    if request.path.startswith(('/admin', '/ckeditor')):
        return {}
    match = getattr(request, 'resolver_match', None)
    name = match.url_name if match else None
    seo = SeoPage.objects.filter(page=name).first() if name else None
    return {'site': SiteSetting.load(), 'seo': seo}
