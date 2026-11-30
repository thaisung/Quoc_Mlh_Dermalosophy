from django.contrib.sitemaps.views import sitemap
from django.templatetags.static import static
from django.urls import include, path
from django.views.generic import RedirectView

from .robots import robots_txt
from .sitemaps import ArticleSitemap, ProductSitemap, StaticViewSitemap
from .views.admin.dm_admin import (adm_account, adm_add, adm_dashboard, adm_delete, adm_edit,
                                   adm_export_subscribers, adm_list, adm_login, adm_logout)
from .views.client.dermalosophy_client import *

sitemaps_dict = {
    'static': StaticViewSitemap,
    'products': ProductSitemap,
    'articles': ArticleSitemap,
}

urlpatterns = [
    path('sitemap.xml', sitemap, {'sitemaps': sitemaps_dict}, name='sitemap'),
    path('robots.txt', robots_txt),
    path('favicon.ico', RedirectView.as_view(url=static('dermalosophy/favicon/favicon.ico'), permanent=True)),

    # ===== Website Dermalosophy =====
    path('', dm_home, name='dm_home'),
    path('san-pham', dm_san_pham, name='dm_san_pham'),
    path('san-pham/<slug:slug>', dm_product, name='dm_product'),
    path('kien-thuc', dm_kien_thuc, name='dm_kien_thuc'),
    path('kien-thuc/<slug:slug>', dm_article, name='dm_article'),
    path('ve-dermalosophy', dm_ve_dermalosophy, name='dm_ve_dermalosophy'),
    path('doi-tac', dm_doi_tac, name='dm_doi_tac'),
    path('lien-he', dm_lien_he, name='dm_lien_he'),
    path('thong-tin-phap-ly', dm_phap_ly, name='dm_phap_ly'),
    path('chinh-sach-bao-mat', dm_bao_mat, name='dm_bao_mat'),
    path('api/newsletter', dm_newsletter, name='dm_newsletter'),
    path('api/lien-he', dm_contact, name='dm_contact'),

    # ===== Quản trị =====
    path('admin/', adm_dashboard, name='adm_dashboard'),
    path('admin/login', adm_login, name='adm_login'),
    path('admin/logout', adm_logout, name='adm_logout'),
    path('admin/tai-khoan', adm_account, name='adm_account'),
    path('admin/subscribers/export', adm_export_subscribers, name='adm_export_subscribers'),
    path('admin/<str:section>/', adm_list, name='adm_list'),
    path('admin/<str:section>/them', adm_add, name='adm_add'),
    path('admin/<str:section>/<int:pk>/', adm_edit, name='adm_edit'),
    path('admin/<str:section>/<int:pk>/xoa', adm_delete, name='adm_delete'),

    path('ckeditor/', include('ckeditor_uploader.urls')),
]
