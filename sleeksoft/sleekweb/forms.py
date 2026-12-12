from django import forms
from django.contrib.auth.forms import PasswordChangeForm

from .widgets import ImagePickerWidget
from .models import (Article, ContactMessage, Faq, Partner, Product, ProductFaq, ProductImage, Redirect, SeoPage,
                     SiteSetting, User)


class SiteSettingForm(forms.ModelForm):
    class Meta:
        model = SiteSetting
        exclude = ['updated_at']


class SeoPageForm(forms.ModelForm):
    class Meta:
        model = SeoPage
        fields = ['title', 'description']
        widgets = {'description': forms.Textarea(attrs={'rows': 3})}


T = forms.Textarea
IP = ImagePickerWidget



class ProductForm(forms.ModelForm):
    # Các nhóm trường hiển thị trong trang sửa (tiêu đề, icon, danh sách trường)
    FIELDSETS = [
        ('Thông tin chung & thẻ sản phẩm', 'products',
         ['name', 'slug', 'category', 'tag', 'price_label', 'order', 'short_description', 'image', 'image_alt', 'is_active']),
        ('Trang chi tiết sản phẩm', 'articles',
         ['contact_url', 'content', 'how_to_use', 'application', 'key_ingredient_title', 'ingredients',
          'before_image', 'after_image',          # 2 ảnh so sánh nằm cùng 1 hàng
          'howto_image', 'banner_image', 'box_image']),
        ('Khối nhu cầu ở Trang chủ & trang Sản phẩm', 'dashboard',
         ['show_on_home', 'story_title', 'story_text', 'story_image', 'tab_title', 'tab_text']),
        ('SEO', 'seo', ['seo_title', 'seo_description']),
    ]

    class Meta:
        model = Product
        fields = ['name', 'slug', 'category', 'tag', 'price_label', 'order', 'short_description', 'image', 'image_alt',
                  'is_active', 'contact_url', 'content', 'how_to_use', 'application', 'key_ingredient_title', 'ingredients',
                  'howto_image', 'before_image', 'after_image', 'banner_image', 'box_image',
                  'show_on_home', 'story_title', 'story_text', 'story_image', 'tab_title', 'tab_text',
                  'seo_title', 'seo_description']
        widgets = {'image': IP(), 'howto_image': IP(), 'before_image': IP(), 'after_image': IP(),
                   'banner_image': IP(), 'box_image': IP(), 'story_image': IP(),
                   'short_description': T(attrs={'rows': 3}), 'how_to_use': T(attrs={'rows': 4}),
                   'application': T(attrs={'rows': 3}), 'key_ingredient_title': T(attrs={'rows': 2}),
                   'ingredients': T(attrs={'rows': 4}), 'story_title': T(attrs={'rows': 2}),
                   'story_text': T(attrs={'rows': 3}), 'tab_text': T(attrs={'rows': 2}),
                   'seo_description': T(attrs={'rows': 2})}


class _SkipBlankForm(forms.ModelForm):
    """Dòng mới để trống ô chính (ảnh / câu hỏi) thì bỏ qua, dù đã gõ số thứ tự."""
    main_field = None

    def has_changed(self):
        if not self.instance.pk and not (self.data.get(self.add_prefix(self.main_field))
                                         or self.files.get(self.add_prefix(self.main_field))):
            return False
        return super().has_changed()


class ProductImageForm(_SkipBlankForm):
    main_field = 'image'

    class Meta:
        model = ProductImage
        fields = ['image', 'order']
        widgets = {'image': IP(compact=True)}


class ProductFaqForm(_SkipBlankForm):
    main_field = 'question'

    class Meta:
        model = ProductFaq
        fields = ['question', 'answer', 'order']
        widgets = {'answer': T(attrs={'rows': 2})}


def _clean_contact_url(self):
    v = (self.cleaned_data.get('contact_url') or '').strip()
    if v and not v.startswith(('http://', 'https://', '/', '#', 'tel:', 'mailto:')):
        if '.' in v and ' ' not in v:      # gõ thiếu https:// -> tự thêm
            v = 'https://' + v
        else:
            raise forms.ValidationError('Đường dẫn chưa hợp lệ. Ví dụ: https://zalo.me/0982762783 hoặc /contact')
    return v


ProductForm.clean_contact_url = _clean_contact_url


ProductImageFormSet = forms.inlineformset_factory(Product, ProductImage, form=ProductImageForm, extra=3, can_delete=True)
ProductFaqFormSet = forms.inlineformset_factory(Product, ProductFaq, form=ProductFaqForm, extra=2, can_delete=True)


class ArticleForm(forms.ModelForm):
    FIELDSETS = [
        ('Nội dung bài viết', 'articles', ['title', 'slug', 'category', 'label', 'excerpt', 'image', 'content']),
        ('Hiển thị', 'dashboard', ['is_published', 'is_featured', 'show_on_home', 'order']),
        ('SEO', 'seo', ['seo_title', 'seo_description']),
    ]

    class Meta:
        model = Article
        fields = ['title', 'slug', 'category', 'label', 'excerpt', 'image', 'content',
                  'is_featured', 'show_on_home', 'is_published', 'order', 'seo_title', 'seo_description']
        widgets = {'image': IP(), 'excerpt': T(attrs={'rows': 3}),
                   'seo_description': T(attrs={'rows': 2})}


class PartnerForm(forms.ModelForm):
    class Meta:
        model = Partner
        # thứ tự này khớp với bố cục .form-partners trong dm_admin/form.html (logo bên trái, thông tin bên phải)
        fields = ['logo', 'name', 'region', 'city', 'address', 'map_url', 'link_url', 'order', 'is_active']
        widgets = {'logo': IP()}


class RedirectForm(forms.ModelForm):
    class Meta:
        model = Redirect
        fields = ['old_path', 'new_path', 'note']


class FaqForm(forms.ModelForm):
    class Meta:
        model = Faq
        fields = ['question', 'answer', 'is_active', 'order']
        widgets = {'answer': forms.Textarea(attrs={'rows': 4})}


class ContactMessageForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ['is_read', 'note']
        widgets = {'note': forms.Textarea(attrs={'rows': 3})}


class AccountForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['full_name', 'email', 'phone']


class AccountPasswordForm(PasswordChangeForm):
    pass
