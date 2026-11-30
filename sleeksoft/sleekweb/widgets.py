from django import forms


class ImagePickerWidget(forms.ClearableFileInput):
    """Ô chọn ảnh có xem trước, nút Thay ảnh / Xoá ảnh / Hoàn tác, kéo thả (JS ở dm_admin/base.html)."""
    template_name = 'sleekweb/dm_admin/widgets/image_picker.html'

    def __init__(self, attrs=None, compact=False):
        attrs = {'accept': 'image/*', **(attrs or {})}
        super().__init__(attrs)
        self.compact = compact

    def get_context(self, name, value, attrs):
        ctx = super().get_context(name, value, attrs)
        ctx['widget']['compact'] = self.compact
        ctx['widget']['filename'] = value.name.rsplit('/', 1)[-1] if self.is_initial(value) else ''
        return ctx
