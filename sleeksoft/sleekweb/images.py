"""Tự động tối ưu ảnh tải lên: chuyển sang WebP + thu nhỏ ảnh quá khổ.

Gắn vào pre_save của mọi model trong app (xem cuối models.py), nên áp dụng cho mọi ô ảnh
(sản phẩm, gallery, bài viết...) mà không cần người dùng tự chuyển đổi.
"""
import io
import logging
import os

from django.core.files.base import ContentFile
from django.db.models import ImageField
from PIL import Image, ImageOps, UnidentifiedImageError

logger = logging.getLogger(__name__)

MAX_SIDE = 2560          # cạnh dài tối đa (px); ảnh lớn hơn sẽ được thu nhỏ đều
QUALITY = 86             # chất lượng WebP cho ảnh chụp (0-100): 86 gần như không phân biệt được với ảnh gốc
ALPHA_QUALITY = 100      # chất lượng kênh trong suốt (viền logo / ảnh tách nền luôn sắc)
LOSSLESS_RATIO = 1.35    # đồ hoạ: chọn nén KHÔNG MẤT CHI TIẾT nếu chỉ nặng hơn bản nén thường <= 35%
SKIP_EXT = {'.svg', '.gif', '.ico'}   # vector / ảnh động: giữ nguyên


def human(n):
    return f'{n / 1024 / 1024:.1f} MB' if n >= 1024 * 1024 else f'{max(1, round(n / 1024))} KB'


def _encode(img, **kw):
    buf = io.BytesIO()
    img.save(buf, 'WEBP', method=6, **kw)
    return buf.getvalue()


def optimize(upload, name=None):
    """Trả về (ContentFile .webp, size_trước, size_sau) hoặc None nếu nên giữ nguyên ảnh gốc."""
    name = os.path.basename(name or getattr(upload, 'name', None) or 'anh')
    base, ext = os.path.splitext(name)
    ext = ext.lower()
    if ext in SKIP_EXT:
        return None
    try:
        upload.seek(0)
        raw = upload.read()
        upload.seek(0)       # trả con trỏ về đầu: nếu giữ nguyên tệp gốc thì vẫn lưu đủ nội dung
        before = len(raw)
        with Image.open(io.BytesIO(raw)) as src:
            if getattr(src, 'is_animated', False):
                return None
            fmt = (src.format or '').upper()
            icc = src.info.get('icc_profile')          # giữ hồ sơ màu để ảnh không lệch màu
            img = ImageOps.exif_transpose(src)
            resized = max(img.size) > MAX_SIDE
            if fmt == 'WEBP' and not resized:
                return None          # đã là WebP vừa khổ: không nén lại (tránh giảm chất lượng)
            if img.mode in ('P', 'LA', 'PA'):
                img = img.convert('RGBA')
            elif img.mode not in ('RGB', 'RGBA'):
                img = img.convert('RGB')
            if resized:
                img.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
            extra = {'icc_profile': icc} if icc else {}
            data = _encode(img, quality=QUALITY, alpha_quality=ALPHA_QUALITY, **extra)
            if img.mode == 'RGBA' or fmt in ('PNG', 'BMP', 'TIFF'):
                # logo / đồ hoạ / ảnh chữ / nền trong suốt: nén không mất chi tiết để chữ & viền không nhoè,
                # trừ khi nó nặng hơn quá nhiều (khi đó ảnh thực chất là ảnh chụp -> dùng nén thường chất lượng cao)
                lossless = _encode(img, lossless=True, quality=100, **extra)
                if len(lossless) <= len(data) * LOSSLESS_RATIO:
                    data = lossless
    except UnidentifiedImageError:  # không phải ảnh (PDF, tài liệu...): giữ nguyên
        return None
    except Exception:  # ảnh lỗi / định dạng lạ: giữ nguyên, không chặn việc lưu
        logger.warning('Không tối ưu được ảnh %s', name, exc_info=True)
        return None
    if len(data) >= before and not resized:
        return None              # ảnh gốc vốn đã nhẹ hơn -> giữ nguyên
    return ContentFile(data, name=base + '.webp'), before, len(data)


def optimize_instance_images(instance):
    """Tối ưu các ảnh vừa được tải lên (chưa lưu) của instance; ghi lại thống kê vào instance._dm_optimized."""
    stats = []
    for field in instance._meta.get_fields():
        if not isinstance(field, ImageField):
            continue
        f = getattr(instance, field.attname)
        if not f or getattr(f, '_committed', True):
            continue
        res = optimize(f.file if hasattr(f, 'file') else f, name=f.name)
        if res:
            new, before, after = res
            setattr(instance, field.attname, new)
            stats.append((os.path.basename(f.name), before, after))
    instance._dm_optimized = stats
    return stats
