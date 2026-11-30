from django.contrib.sitemaps import Sitemap
from django.urls import reverse


class StaticViewSitemap(Sitemap):
    priority = 0.8
    changefreq = 'weekly'
    protocol = 'https'

    def items(self):
        return [
            'dm_home',
            'dm_san_pham',
            'dm_kien_thuc',
            'dm_ve_dermalosophy',
            'dm_doi_tac',
            'dm_lien_he',
            'dm_phap_ly',
            'dm_bao_mat',
        ]

    def location(self, item):
        return reverse(item)


class ProductSitemap(Sitemap):
    priority = 0.8
    changefreq = 'weekly'
    protocol = 'https'

    def items(self):
        from .models import Product
        return Product.objects.filter(is_active=True)

    def lastmod(self, obj):
        return obj.updated_at


class ArticleSitemap(Sitemap):
    priority = 0.6
    changefreq = 'weekly'
    protocol = 'https'

    def items(self):
        from .models import Article
        return Article.objects.filter(is_published=True)

    def lastmod(self, obj):
        return obj.updated_at
