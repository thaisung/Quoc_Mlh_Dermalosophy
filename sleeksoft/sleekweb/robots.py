from django.http import HttpResponse


def robots_txt(request):
    sitemap_url = request.build_absolute_uri('/sitemap.xml')
    return HttpResponse(
        "User-agent: *\n"
        "Disallow: /admin/\n"
        "Allow: /\n\n"
        f"Sitemap: {sitemap_url}",
        content_type="text/plain"
    )
