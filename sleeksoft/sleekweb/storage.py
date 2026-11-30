import os

from django.core.files.storage import FileSystemStorage

from .images import optimize


class WebpCkeditorStorage(FileSystemStorage):
    """Bộ lưu cho ảnh chèn trong trình soạn thảo CKEditor: tự chuyển sang WebP + thu nhỏ ảnh quá khổ."""

    def save(self, name, content, max_length=None):
        res = optimize(content, name=name)
        if res:
            content = res[0]
            name = os.path.splitext(name)[0] + '.webp'
        return super().save(name, content, max_length=max_length)
