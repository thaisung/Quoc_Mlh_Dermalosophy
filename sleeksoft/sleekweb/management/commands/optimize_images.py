"""Chuyển các ảnh đã tải lên từ trước (PNG/JPG, ảnh quá khổ) sang WebP.

    python manage.py optimize_images --dry-run   # chỉ liệt kê, không đổi gì
    python manage.py optimize_images             # chuyển đổi, cập nhật database, xoá tệp cũ
"""
import os

from django.apps import apps
from django.core.management.base import BaseCommand
from django.db.models import ImageField

from sleekweb.images import human, optimize


class Command(BaseCommand):
    help = 'Chuyển ảnh đã tải lên sang WebP và thu nhỏ ảnh quá khổ'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Chỉ liệt kê, không thay đổi')

    def handle(self, *args, dry_run=False, **opts):
        total_before = total_after = count = 0
        for model in apps.get_app_config('sleekweb').get_models():
            fields = [f for f in model._meta.get_fields() if isinstance(f, ImageField)]
            if not fields:
                continue
            for obj in model.objects.all():
                for field in fields:
                    ff = getattr(obj, field.attname)
                    if not ff or not ff.storage.exists(ff.name):
                        continue
                    with ff.storage.open(ff.name, 'rb') as fh:
                        res = optimize(fh, name=ff.name)
                    if not res:
                        continue
                    new, before, after = res
                    count += 1
                    total_before += before
                    total_after += after
                    self.stdout.write(f'{model.__name__} #{obj.pk} {field.name}: {os.path.basename(ff.name)} '
                                      f'{human(before)} → {human(after)}')
                    if dry_run:
                        continue
                    old_name, storage = ff.name, ff.storage
                    ff.save(new.name, new, save=False)
                    type(obj).objects.filter(pk=obj.pk).update(**{field.attname: ff.name})
                    if storage.exists(old_name) and old_name != ff.name:
                        storage.delete(old_name)
        if not count:
            self.stdout.write(self.style.SUCCESS('Không có ảnh nào cần tối ưu.'))
        else:
            verb = 'Sẽ tối ưu' if dry_run else 'Đã tối ưu'
            self.stdout.write(self.style.SUCCESS(f'{verb} {count} ảnh: {human(total_before)} → {human(total_after)}'))
