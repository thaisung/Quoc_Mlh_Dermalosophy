"""Trang quản trị Dermalosophy."""
import csv
import logging
from functools import wraps

from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout, update_session_auth_hash
from django.core.cache import caches
from django.core.paginator import Paginator
from django.db.models import Q
from django.db.models.fields.files import FieldFile
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from ...images import human
from ...forms import (AccountForm, AccountPasswordForm, ArticleForm, ContactMessageForm, FaqForm,
                      PartnerForm, RedirectForm, ProductFaqFormSet, ProductForm, ProductImageFormSet, SeoPageForm,
                      SiteSettingForm)
from ...models import Article, ContactMessage, Faq, Partner, Product, Redirect, SeoPage, SiteSetting, Subscriber

TPL = 'sleekweb/dm_admin/'
REMEMBER_SECONDS = 30 * 24 * 3600  # "Ghi nhớ đăng nhập" giữ phiên 30 ngày


# ---------------------------------------------------------------- cấu hình các mục
SECTIONS = {
    'site': dict(title='Thông tin website', model=SiteSetting, form=SiteSettingForm, singleton=True,
                 hint='Thông tin công ty, liên kết mạng xã hội và các dòng chữ chung ở header / footer của mọi trang.'),
    'seo': dict(title='SEO trang', model=SeoPage, form=SeoPageForm, add=False, delete=False,
                columns=[('Trang', 'get_page_display'), ('Tiêu đề SEO', 'title'), ('Mô tả', 'description')],
                search=['title', 'description'], view_on_site=True,
                hint='Thẻ title và meta description của từng trang. Để trống sẽ dùng nội dung mặc định của thiết kế.'),
    'products': dict(title='Sản phẩm', model=Product, form=ProductForm,
                     columns=[('Ảnh', 'image'), ('Tên sản phẩm', 'name'), ('Nhóm', 'get_category_display'), ('Giá', 'price_label'),
                              ('Trang chủ', 'show_on_home'), ('Hiển thị', 'is_active'), ('Thứ tự', 'order')],
                     search=['name', 'tag', 'short_description'], view_on_site=True,
                     filters=('category', Product.CATEGORIES),
                     inlines=[('images', 'Ảnh gallery (trang chi tiết)', 'image', ProductImageFormSet),
                              ('faqs', 'Câu hỏi thường gặp của sản phẩm', 'faqs', ProductFaqFormSet)],
                     hint='Mỗi sản phẩm có trang chi tiết riêng theo thiết kế, tự xuất hiện ở trang Sản phẩm. '
                          'Trang chủ hiển thị 3 sản phẩm đầu tiên có đánh dấu "Hiện ở Trang chủ".'),
    'articles': dict(title='Bài viết kiến thức', model=Article, form=ArticleForm, view_on_site=True,
                     columns=[('Ảnh', 'image'), ('Tiêu đề', 'title'), ('Nhãn', 'display_label'),
                              ('Nổi bật', 'is_featured'), ('Trang chủ', 'show_on_home'), ('Hiển thị', 'is_published'), ('Thứ tự', 'order')],
                     search=['title', 'excerpt', 'label'],
                     filters=('category', Article.CATEGORIES),
                     hint='Bài viết ở trang Kiến thức làn da. 3 bài đầu (có "Hiện ở trang chủ") hiển thị ở mục Thư viện kiến thức trên Trang chủ.'),
    'partners': dict(title='Đối tác', model=Partner, form=PartnerForm,
                     columns=[('Logo', 'logo'), ('Tên clinic', 'name'), ('Khu vực', 'get_region_display'), ('Tỉnh / TP', 'city'),
                              ('Hiển thị', 'is_active'), ('Thứ tự', 'order')],
                     search=['name', 'city', 'address'],
                     filters=('region', Partner.REGIONS),
                     hint='Danh sách clinic phân phối, hiển thị ở trang Danh sách đối tác.'),
    'redirects': dict(title='Chuyển hướng 301', model=Redirect, form=RedirectForm,
                      columns=[('Đường dẫn cũ', 'old_path'), ('Chuyển đến', 'new_path'), ('Ghi chú', 'note'),
                               ('Lượt chuyển', 'hits'), ('Ngày tạo', 'created_at')],
                      search=['old_path', 'new_path', 'note'],
                      hint='Giữ thứ hạng Google cho link cũ: ai mở link cũ sẽ được chuyển sang trang mới. '
                           'Tự tạo khi đổi đường dẫn hoặc xoá bài viết / sản phẩm; chỉ áp dụng khi link cũ không còn trang nào.'),
    'faqs': dict(title='Câu hỏi thường gặp', model=Faq, form=FaqForm,
                 columns=[('Câu hỏi', 'question'), ('Hiển thị', 'is_active'), ('Thứ tự', 'order')],
                 search=['question', 'answer'],
                 hint='Mục FAQ ở cuối Trang chủ.'),
    'contacts': dict(title='Liên hệ', model=ContactMessage, form=ContactMessageForm, add=False,
                     columns=[('Ngày gửi', 'created_at'), ('Họ tên', 'name'), ('Clinic', 'org'), ('Điện thoại', 'phone'),
                              ('Quan tâm', 'topic'), ('Đã xử lý', 'is_read')],
                     search=['name', 'org', 'phone', 'email', 'message'],
                     filters=('is_read', [('0', 'Chưa xử lý'), ('1', 'Đã xử lý')]),
                     hint='Thông tin gửi từ form ở trang Liên hệ.'),
    'subscribers': dict(title='Email đăng ký', model=Subscriber, form=None, add=False, edit=False,
                        columns=[('Email', 'email'), ('Ngày đăng ký', 'created_at')],
                        search=['email'], export=True,
                        hint='Email đăng ký nhận bản tin ở footer.'),
}
MENU = ['site', 'seo', 'redirects', 'products', 'articles', 'partners', 'faqs', 'contacts', 'subscribers']

# Màu nhận diện riêng cho từng mục (dùng ở menu, tiêu đề, nút, thẻ thống kê). Icon cùng tên khoá (xem templatetags/dm_icons.py)
COLORS = {
    'dashboard': '#334155',
    'site': '#4f46e5',
    'seo': '#0d9488',
    'redirects': '#0891b2',
    'products': '#d97706',
    'articles': '#7c3aed',
    'partners': '#059669',
    'faqs': '#0284c7',
    'contacts': '#e11d48',
    'subscribers': '#ea580c',
    'account': '#475569',
}
for _k, _cfg in SECTIONS.items():
    _cfg['color'] = COLORS[_k]
    _cfg['icon'] = _k


def _section(key):
    cfg = SECTIONS.get(key)
    if not cfg:
        raise Http404
    cfg = dict(cfg, key=key)
    cfg.setdefault('add', True)
    cfg.setdefault('edit', True)
    cfg.setdefault('delete', True)
    return cfg


def staff_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not (request.user.is_authenticated and request.user.is_staff):
            return redirect(f"{reverse('adm_login')}?next={request.path}")
        return view(request, *args, **kwargs)
    return wrapper


def _ctx(request, **kw):
    kw['menu'] = [{'key': k, 'title': SECTIONS[k]['title'], 'color': COLORS[k]} for k in MENU]
    kw['unread'] = ContactMessage.objects.filter(is_read=False).count()
    kw['theme'] = COLORS.get(kw.get('active'), COLORS['dashboard'])
    return kw


def _cell(obj, attr):
    val = getattr(obj, attr)
    if callable(val):
        val = val()
    if isinstance(val, FieldFile):
        return {'type': 'img', 'value': val.url if val else ''}
    if isinstance(val, bool):
        return {'type': 'bool', 'value': val}
    if hasattr(val, 'strftime'):
        return {'type': 'text', 'value': val.strftime('%d/%m/%Y %H:%M')}
    return {'type': 'text', 'value': '' if val is None else str(val)}


# ---------------------------------------------------------------- đăng nhập
LOGIN_MAX_FAILS = 10           # sai liên tiếp quá số lần này thì tạm khoá đăng nhập (theo địa chỉ IP)
LOGIN_LOCK_SECONDS = 15 * 60


class _Guard:
    """Bộ đếm số lần đăng nhập sai. Nếu bộ nhớ đếm lỗi (VD sai quyền thư mục) thì bỏ qua, không làm hỏng đăng nhập."""

    def __init__(self, ip):
        self.key = f'fail:{ip}'

    def _do(self, fn, *a, default=None):
        try:
            return fn(*a)
        except Exception:                      # noqa: BLE001
            logging.getLogger(__name__).exception('Bộ đếm đăng nhập sai bị lỗi')
            return default

    def get(self):
        return self._do(caches['login'].get, self.key, 0, default=0) or 0

    def set(self, n):
        self._do(caches['login'].set, self.key, n, LOGIN_LOCK_SECONDS)

    def clear(self):
        self._do(caches['login'].delete, self.key)


def _client_ip(request):
    # nginx gửi IP thật qua X-Real-IP (Django chỉ nhận kết nối từ nginx qua socket nội bộ)
    return (request.META.get('HTTP_X_REAL_IP') or request.META.get('REMOTE_ADDR') or '?').strip()


def adm_login(request):
    nxt = request.GET.get('next') or request.POST.get('next') or ''
    if not url_has_allowed_host_and_scheme(nxt, {request.get_host()}):
        nxt = ''
    if request.user.is_authenticated and request.user.is_staff:
        return redirect(nxt or 'adm_dashboard')
    error, error_field = '', ''
    guard = _Guard(_client_ip(request))
    if request.method == 'POST':
        fails = guard.get()
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        if fails >= LOGIN_MAX_FAILS:
            error = f'Bạn đã nhập sai quá {LOGIN_MAX_FAILS} lần. Vui lòng thử lại sau {LOGIN_LOCK_SECONDS // 60} phút.'
        else:
            user = authenticate(request, username=username, password=password)
            if user is None:
                found = get_user_model().objects.filter(username__iexact=username).first() if username else None
                if found is None:
                    error, error_field = 'Tên đăng nhập không tồn tại.', 'username'
                elif not found.is_active and found.check_password(password):
                    error, error_field = 'Tài khoản này đã bị vô hiệu hoá.', 'username'
                else:
                    error, error_field = 'Mật khẩu không đúng.', 'password'
                fails += 1
                guard.set(fails)
                left = LOGIN_MAX_FAILS - fails
                if left <= 0:
                    error += f' Đăng nhập tạm khoá {LOGIN_LOCK_SECONDS // 60} phút.'
                else:
                    error += f' Còn {left} lần thử.'
            elif not user.is_staff:
                error, error_field = 'Tài khoản này không có quyền quản trị.', 'username'
            else:
                guard.clear()
                login(request, user)
                # Ghi nhớ đăng nhập: giữ phiên 30 ngày; không tick thì hết phiên khi đóng trình duyệt
                request.session.set_expiry(REMEMBER_SECONDS if request.POST.get('remember') else 0)
                return redirect(nxt or 'adm_dashboard')
    return render(request, TPL + 'login.html', {
        'error': error, 'error_field': error_field, 'next': nxt,
        'username': request.POST.get('username', ''),
        'remember': request.method != 'POST' or bool(request.POST.get('remember')),
    })


def adm_logout(request):
    logout(request)
    return redirect('adm_login')


# ---------------------------------------------------------------- dashboard
@staff_required
def adm_dashboard(request):
    stats = [
        {'key': k, 'label': label, 'n': n, 'color': COLORS[k]} for k, label, n in [
            ('articles', 'Bài viết đang hiển thị', Article.objects.filter(is_published=True).count()),
            ('partners', 'Đối tác', Partner.objects.filter(is_active=True).count()),
            ('contacts', 'Liên hệ chưa xử lý', ContactMessage.objects.filter(is_read=False).count()),
            ('subscribers', 'Email đăng ký', Subscriber.objects.count()),
        ]
    ]
    shortcuts = [{'key': k, 'title': SECTIONS[k]['title'], 'hint': SECTIONS[k].get('hint', ''), 'color': COLORS[k]}
                 for k in ('site', 'seo', 'products', 'articles', 'partners', 'faqs')]
    return render(request, TPL + 'dashboard.html', _ctx(
        request, stats=stats, shortcuts=shortcuts, active='dashboard',
        contacts=ContactMessage.objects.all()[:6],
        subscribers=Subscriber.objects.all()[:6],
    ))


# ---------------------------------------------------------------- CRUD chung
@staff_required
def adm_list(request, section):
    cfg = _section(section)
    if cfg.get('singleton'):
        return redirect('adm_edit', section=section, pk=cfg['model'].load().pk)
    qs = cfg['model'].objects.all()
    q = request.GET.get('q', '').strip()
    if q and cfg.get('search'):
        cond = Q()
        for f in cfg['search']:
            cond |= Q(**{f + '__icontains': q})
        qs = qs.filter(cond)
    flt, fval = cfg.get('filters'), request.GET.get('f', '')
    if flt and fval:
        field = flt[0]
        qs = qs.filter(**{field: (fval == '1') if field == 'is_read' else fval})
    page = Paginator(qs, 25).get_page(request.GET.get('page'))
    can_delete = cfg.get('can_delete', lambda o: True)
    rows = [{'obj': o, 'cells': [_cell(o, a) for _, a in cfg['columns']], 'deletable': cfg['delete'] and can_delete(o)}
            for o in page]
    return render(request, TPL + 'list.html', _ctx(
        request, cfg=cfg, page=page, rows=rows, q=q, fval=fval, active=section))


@staff_required
def adm_add(request, section):
    cfg = _section(section)
    if not cfg['add']:
        raise Http404
    return _form_view(request, cfg, None)


@staff_required
def adm_edit(request, section, pk):
    cfg = _section(section)
    if not cfg['edit']:
        raise Http404
    obj = cfg['model'].load() if cfg.get('singleton') else get_object_or_404(cfg['model'], pk=pk)
    return _form_view(request, cfg, obj)


def _form_view(request, cfg, obj):
    data, files = (request.POST, request.FILES) if request.method == 'POST' else (None, None)
    form = cfg['form'](data, files, instance=obj)
    inlines = [dict(prefix=prefix, title=title, icon=icon, fs=FS(data, files, instance=obj or cfg['model'](), prefix=prefix))
               for prefix, title, icon, FS in cfg.get('inlines', [])]
    if request.method == 'POST' and form.is_valid() and all(i['fs'].is_valid() for i in inlines):
        obj = form.save()
        stats = list(getattr(obj, '_dm_optimized', []))
        for i in inlines:
            i['fs'].instance = obj
            for saved in i['fs'].save():
                stats += getattr(saved, '_dm_optimized', [])
        messages.success(request, 'Đã lưu thay đổi.')
        if stats:
            before, after = sum(b for _, b, _ in stats), sum(a for _, _, a in stats)
            messages.info(request, f'Đã tự động tối ưu {len(stats)} ảnh sang WebP: {human(before)} → {human(after)} '
                                   f'(nhẹ hơn {max(0, round(100 - after * 100 / before))}%).')
        if cfg.get('singleton') or 'continue' in request.POST:
            target = reverse('adm_edit', kwargs={'section': cfg['key'], 'pk': obj.pk})
        else:
            target = reverse('adm_list', kwargs={'section': cfg['key']})
        if request.headers.get('X-DM-Ajax'):   # lưu qua màn hình chờ (có tải ảnh): trả về trang tiếp theo
            return JsonResponse({'ok': True, 'redirect': target})
        return redirect(target)
    deletable = bool(obj) and cfg['delete'] and not cfg.get('singleton') and cfg.get('can_delete', lambda o: True)(obj)
    fieldsets = [dict(title=t, icon=ic, fields=[form[f] for f in names if f in form.fields])
                 for t, ic, names in getattr(form, 'FIELDSETS', [])] or [dict(title='', icon='', fields=list(form))]
    return render(request, TPL + 'form.html', _ctx(request, cfg=cfg, form=form, obj=obj, deletable=deletable,
                                                  fieldsets=fieldsets, inlines=inlines, active=cfg['key']))


@staff_required
@require_POST
def adm_delete(request, section, pk):
    cfg = _section(section)
    if not cfg['delete'] or cfg.get('singleton'):
        raise Http404
    obj = get_object_or_404(cfg['model'], pk=pk)
    if not cfg.get('can_delete', lambda o: True)(obj):
        messages.error(request, 'Mục này không thể xoá.')
        return redirect('adm_list', section=section)
    obj.delete()
    messages.success(request, 'Đã xoá.')
    return redirect('adm_list', section=section)


@staff_required
def adm_export_subscribers(request):
    resp = HttpResponse(content_type='text/csv; charset=utf-8')
    resp['Content-Disposition'] = 'attachment; filename="email-dang-ky.csv"'
    resp.write('﻿')
    w = csv.writer(resp)
    w.writerow(['Email', 'Ngày đăng ký'])
    for s in Subscriber.objects.all():
        w.writerow([s.email, s.created_at.strftime('%d/%m/%Y %H:%M')])
    return resp


# ---------------------------------------------------------------- tài khoản
@staff_required
def adm_account(request):
    info = AccountForm(request.POST if 'save_info' in request.POST else None, instance=request.user)
    pwd = AccountPasswordForm(request.user, request.POST if 'save_password' in request.POST else None)
    if request.method == 'POST':
        if 'save_info' in request.POST and info.is_valid():
            info.save()
            messages.success(request, 'Đã cập nhật thông tin tài khoản.')
            return redirect('adm_account')
        if 'save_password' in request.POST and pwd.is_valid():
            user = pwd.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Đã đổi mật khẩu.')
            return redirect('adm_account')
    return render(request, TPL + 'account.html', _ctx(request, info=info, pwd=pwd, active='account'))
