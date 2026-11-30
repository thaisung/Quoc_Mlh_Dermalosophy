from django.http import HttpResponse

from .context_processors import site_base


def robots_txt(request):
    sitemap_url = (site_base() + '/sitemap.xml') if site_base() else request.build_absolute_uri('/sitemap.xml')
    return HttpResponse(
        "User-agent: *\n"
        "Disallow: /admin/\n"
        "Allow: /\n\n"
        f"Sitemap: {sitemap_url}",
        content_type="text/plain"
    )
