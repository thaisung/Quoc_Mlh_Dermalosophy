from django.http import HttpResponse
from django.template.loader import render_to_string

# myapp/middleware.py

from django.shortcuts import redirect
import datetime
from django.http import HttpResponse

from django.http import HttpResponse, HttpResponsePermanentRedirect

class BlockAfterDateMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        # Thiết lập ngày hết hạn
        self.expiry_date = datetime.datetime(2025, 5, 5)

    def __call__(self, request):
        current_time = datetime.datetime.now()

        if current_time > self.expiry_date:
            return HttpResponse(
                "<h1>Website đã hết hạn truy cập do chưa hoàn tất thanh toán.</h1><p>Vui lòng liên hệ người đã tạo ra mã nguồn.</p>",
                content_type="text/html; charset=utf-8", 
                status=403
            )

        response = self.get_response(request)
        return response

# Mapping URL cũ → URL mới (chỉ phần path, không có domain)
REDIRECT_MAP = {
    # '/duong-dan-cu': '/duong-dan-moi',
}

REDIRECT_MAP_410 = []
    

def _db_redirect(request):
    try:
        from django.db.models import F
        from .models import Redirect, clean_path
        r = Redirect.objects.filter(old_path=clean_path(request.path)).first()
        if not r or r.new_path == clean_path(request.path):
            return None
        Redirect.objects.filter(pk=r.pk).update(hits=F('hits') + 1)
        qs = request.META.get('QUERY_STRING', '')
        return r.new_path + ('?' + qs if qs and '?' not in r.new_path else '')
    except Exception:   # lỗi CSDL không được làm hỏng trang 404
        return None


class Redirect404ToHomeMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        if response.status_code == 404:
            path = request.path

            # 1. Kiểm tra mapping cố định trước
            if path in REDIRECT_MAP:
                return HttpResponsePermanentRedirect(REDIRECT_MAP[path])

            # 2. Chuyển hướng 301 quản lý trong admin (link bài viết / sản phẩm cũ)
            target = _db_redirect(request)
            if target:
                return HttpResponsePermanentRedirect(target)


            if path in REDIRECT_MAP_410:
                html = render_to_string('sleekweb/410.html')
                return HttpResponse(html, status=410)

            # 3. Render trang 404 tuỳ chỉnh
            html = render_to_string('sleekweb/404.html')
            return HttpResponse(html, status=404)

        return response


class MaintenanceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Cho phép truy cập nếu là trang login
        if request.path.startswith('/admin/login'):
            return self.get_response(request)

        # Cho phép nếu user đã đăng nhập và username là "bdmin"
        if request.user.is_authenticated and request.user.username == 'bdmin':
            return self.get_response(request)

        # Còn lại trả về trang bảo trì
        html = render_to_string('sleekweb/maintenance.html')
        return HttpResponse(html, status=503)
