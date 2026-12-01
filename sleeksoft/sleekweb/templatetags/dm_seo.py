"""Breadcrumb (đường dẫn "Trang chủ / ...") cho các trang phía client, kèm dữ liệu cấu trúc BreadcrumbList cho Google.

Cách dùng trong template:
    {% load dm_seo %}
    {% dm_crumbs "Sản phẩm" %}                                  -> Trang chủ / Sản phẩm
    {% dm_crumbs "Kiến thức làn da" "dm_kien_thuc" article.title %}  -> Trang chủ / Kiến thức làn da / <bài viết>
Thêm ld=False ở bản thứ hai trên cùng trang để không lặp dữ liệu cho Google.
Các tham số đi theo cặp (tên, tên url hoặc đường dẫn); mục cuối cùng là trang hiện tại (chỉ cần tên).
"""
import json

from django import template
from django.urls import NoReverseMatch, reverse
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe

from ..context_processors import site_base

register = template.Library()


def _path(target):
    if not target:
        return ''
    if target.startswith('/'):
        return target
    try:
        return reverse(target)
    except NoReverseMatch:
        return ''


@register.simple_tag(takes_context=True)
def dm_crumbs(context, *args, css='crumb', ld=True):
    request = context.get('request')
    current = request.path if request else ''
    items = [('Trang chủ', reverse('dm_home'))]
    args = [str(a) for a in args if a not in (None, '')]
    *pairs, last = args or ['']
    for i in range(0, len(pairs) - 1, 2):
        items.append((pairs[i], _path(pairs[i + 1])))
    items.append((last, current))

    base = site_base() or (request.build_absolute_uri('/').rstrip('/') if request else '')
    data = {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': n, 'name': name, 'item': base + url}
        for n, (name, url) in enumerate(items, 1)]}
    data_json = json.dumps(data, ensure_ascii=False).replace('<', '\\u003c')

    links = format_html_join(
        mark_safe('<span class="crumb-sep" aria-hidden="true"> / </span>'), '<a href="{}"{}>{}</a>',
        ((url, mark_safe(' aria-current="page"') if n == len(items) else '', name)
         for n, (name, url) in enumerate(items, 1)))
    html = format_html('<nav class="{}" aria-label="Breadcrumb">{}</nav>', css, links)
    if ld:   # trang có 2 bản (máy tính + điện thoại) chỉ cần in dữ liệu cho Google 1 lần
        html += format_html('<script type="application/ld+json">{}</script>', mark_safe(data_json))
    return html
