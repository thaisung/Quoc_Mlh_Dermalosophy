from urllib.parse import urlencode

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.urls import NoReverseMatch, reverse
from django.utils.text import slugify

from ckeditor_uploader.fields import RichTextUploadingField


def vn_slugify(value):
    """slugify giữ được chữ đ/Đ của tiếng Việt (slugify mặc định bỏ mất: 'Đà Nẵng' -> 'a-nang')."""
    return slugify(str(value or '').replace('đ', 'd').replace('Đ', 'D'))


def unique_slug(instance, value, field='slug'):
    base = vn_slugify(value) or 'bai-viet'
    slug, n = base, 1
    model = type(instance)
    while model.objects.filter(**{field: slug}).exclude(pk=instance.pk).exists():
        slug = f'{base}-{n}'
        n += 1
    return slug


class User(AbstractUser):
    full_name = models.CharField('Họ và tên', max_length=255, blank=True)
    phone = models.CharField('Số điện thoại', max_length=50, blank=True)

    class Meta:
        verbose_name = 'Tài khoản'
        verbose_name_plural = 'Tài khoản'


class SiteSetting(models.Model):
    """Thông tin chung hiển thị ở header / footer của mọi trang (chỉ có 1 bản ghi)."""
    company_name = models.CharField('Tên công ty', max_length=255, default='CÔNG TY TNHH COSBEAUTY')
    address = models.CharField('Địa chỉ', max_length=500,
                               default='Số 9 đường Nội khu Mỹ Phước, Phường Tân Hưng, Thành phố Hồ Chí Minh, Việt Nam.')
    phone = models.CharField('Điện thoại', max_length=50, default='0982762783')
    email = models.EmailField('Email', default='cosbeautyvietnam@gmail.com')
    tax_code = models.CharField('Mã số thuế', max_length=50, default='0317577011')
    map_url = models.URLField('Link Google Maps', max_length=1000, blank=True,
                              default='https://www.google.com/maps/search/?api=1&query=S%E1%BB%91+9+%C4%91%C6%B0%E1%BB%9Dng+N%E1%BB%99i+khu+M%E1%BB%B9+Ph%C6%B0%E1%BB%9Bc%2C+T%C3%A2n+H%C6%B0ng%2C+H%E1%BB%93+Ch%C3%AD+Minh')
    facebook_url = models.URLField('Link Facebook', blank=True, default='https://www.facebook.com/dermalosophyvietnam')
    shop_url = models.URLField('Link Cosbeauty (icon tài khoản)', blank=True, default='https://cosbeauty.com.vn/')
    topbar_text = models.CharField('Dòng chữ thanh trên cùng', max_length=255,
                                   default='DERMALOSOPHY VIỆT NAM · KHÁM PHÁ THƯƠNG HIỆU')
    copyright_text = models.CharField('Dòng bản quyền', max_length=255,
                                      default='© 2026 Dermalosophy. All rights reserved.')
    contact_receiver = models.EmailField('Email nhận form liên hệ', blank=True,
                                         help_text='Để trống: gửi về email SMTP cấu hình trong .env')
    updated_at = models.DateTimeField('Cập nhật', auto_now=True)

    class Meta:
        verbose_name = 'Thông tin website'
        verbose_name_plural = 'Thông tin website'

    def __str__(self):
        return 'Thông tin website'

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class SeoPage(models.Model):
    PAGES = [
        ('dm_home', 'Trang chủ'),
        ('dm_san_pham', 'Sản phẩm'),
        ('dm_kien_thuc', 'Kiến thức làn da'),
        ('dm_ve_dermalosophy', 'Về Dermalosophy'),
        ('dm_doi_tac', 'Danh sách đối tác'),
        ('dm_lien_he', 'Liên hệ'),
        ('dm_phap_ly', 'Thông tin pháp lý'),
        ('dm_bao_mat', 'Chính sách bảo mật'),
    ]
    page = models.CharField('Trang', max_length=50, choices=PAGES, unique=True)
    title = models.CharField('Tiêu đề SEO (thẻ title)', max_length=255, blank=True)
    description = models.CharField('Mô tả SEO (meta description)', max_length=500, blank=True)
    updated_at = models.DateTimeField('Cập nhật', auto_now=True)

    class Meta:
        verbose_name = 'SEO trang'
        verbose_name_plural = 'SEO trang'
        ordering = ['id']

    def __str__(self):
        return self.get_page_display()

    def get_absolute_url(self):
        return reverse(self.page)


class Product(models.Model):
    """Sản phẩm. Mỗi sản phẩm có trang chi tiết /products/<slug> dựng theo thiết kế, nội dung lấy từ các trường dưới."""
    CATEGORIES = [('mun', 'Da dầu, dễ có mụn'), ('mau', 'Da không đều màu'), ('nang', 'Chống nắng'), ('khac', 'Khác')]

    # --- thông tin chung / thẻ sản phẩm
    name = models.CharField('Tên sản phẩm', max_length=255)
    slug = models.SlugField('Đường dẫn', max_length=280, unique=True, blank=True,
                            help_text='Để trống để tự tạo từ tên sản phẩm')
    category = models.CharField('Nhóm nhu cầu (bộ lọc)', max_length=10, choices=CATEGORIES, default='khac')
    tag = models.CharField('Nhãn nhu cầu', max_length=100, blank=True, help_text='VD: DA DẦU, DỄ CÓ MỤN')
    price_label = models.CharField('Giá', max_length=100, default='LIÊN HỆ')
    short_description = models.TextField('Mô tả ngắn', blank=True,
                                         help_text='Hiện trên thẻ sản phẩm, đầu trang chi tiết và banner cuối trang')
    image = models.ImageField('Ảnh thẻ sản phẩm', upload_to='product', blank=True)
    image_alt = models.CharField('Mô tả ảnh (alt)', max_length=255, blank=True)

    # --- trang chi tiết
    contact_url = models.CharField(
        'Đường dẫn nút "LIÊN HỆ NGAY"', max_length=500, blank=True,
        help_text='VD: https://zalo.me/0982762783 · https://shopee.vn/... · /contact · tel:0982762783. '
                  'Link ngoài tự mở tab mới. Để trống: cuộn xuống phần liên hệ cuối trang.')
    content = RichTextUploadingField('Mô tả sản phẩm', blank=True)
    how_to_use = models.TextField('Hướng dẫn sử dụng', blank=True, help_text='Mỗi dòng là một bước')
    application = models.TextField('Ứng dụng sản phẩm', blank=True)
    key_ingredient_title = models.TextField('Thành phần nổi bật (tiêu đề lớn)', blank=True,
                                            help_text='VD: ZINC ACETATE KẾT HỢP CÁC CHIẾT XUẤT THỰC VẬT. Xuống dòng để ngắt dòng')
    ingredients = models.TextField('Thành phần đầy đủ', blank=True)
    howto_image = models.ImageField('Ảnh minh hoạ cách dùng', upload_to='product', blank=True)
    before_image = models.ImageField('Ảnh BEFORE', upload_to='product', blank=True,
                                     help_text='Có đủ ảnh BEFORE và AFTER thì mục so sánh mới hiện')
    after_image = models.ImageField('Ảnh AFTER', upload_to='product', blank=True)
    banner_image = models.ImageField('Ảnh banner cuối trang', upload_to='product', blank=True)
    box_image = models.ImageField('Ảnh hộp sản phẩm trên banner', upload_to='product', blank=True)

    # --- khối "câu chuyện sản phẩm" ở Trang chủ & "Chọn theo nhu cầu" ở trang Sản phẩm
    story_title = models.TextField('Tiêu đề nhu cầu', blank=True, help_text='VD: CHĂM SÓC LÀN DA DỄ CÓ MỤN. Xuống dòng để ngắt dòng')
    story_text = models.TextField('Đoạn giới thiệu', blank=True)
    story_image = models.ImageField('Ảnh nền lớn', upload_to='product', blank=True)
    tab_title = models.CharField('Tiêu đề tab', max_length=255, blank=True)
    tab_text = models.TextField('Mô tả tab', blank=True)

    # --- hiển thị
    show_on_home = models.BooleanField('Hiện ở Trang chủ', default=True,
                                       help_text='Trang chủ hiển thị 3 sản phẩm đầu tiên (theo thứ tự) có đánh dấu mục này')
    is_active = models.BooleanField('Hiển thị', default=True)
    order = models.PositiveIntegerField('Thứ tự', default=0)
    seo_title = models.CharField('Tiêu đề SEO', max_length=255, blank=True)
    seo_description = models.CharField('Mô tả SEO', max_length=500, blank=True)
    created_at = models.DateTimeField('Ngày tạo', auto_now_add=True, null=True)
    updated_at = models.DateTimeField('Cập nhật', auto_now=True)

    class Meta:
        verbose_name = 'Sản phẩm'
        verbose_name_plural = 'Sản phẩm'
        ordering = ['order', 'id']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.slug = unique_slug(self, self.slug or self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('dm_product', args=[self.slug])

    @property
    def filter_tag(self):
        return self.category

    @property
    def contact_is_external(self):
        return self.contact_url.startswith(('http://', 'https://'))

    @property
    def display_tag(self):
        return self.tag or self.get_category_display().upper()

    def step_list(self):
        return [x.strip(' -•	') for x in self.how_to_use.splitlines() if x.strip()]

    def gallery(self):
        """Danh sách URL ảnh gallery; chưa có ảnh nào thì dùng ảnh thẻ sản phẩm."""
        urls = [i.image.url for i in self.images.all() if i.image]
        if not urls and self.image:
            urls = [self.image.url]
        return urls


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='images', verbose_name='Sản phẩm')
    image = models.ImageField('Ảnh', upload_to='product/gallery')
    order = models.PositiveIntegerField('Thứ tự', default=0)

    class Meta:
        verbose_name = 'Ảnh gallery'
        verbose_name_plural = 'Ảnh gallery'
        ordering = ['order', 'id']


class ProductFaq(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='faqs', verbose_name='Sản phẩm')
    question = models.CharField('Câu hỏi', max_length=500)
    answer = models.TextField('Trả lời')
    order = models.PositiveIntegerField('Thứ tự', default=0)

    class Meta:
        verbose_name = 'Câu hỏi về sản phẩm'
        verbose_name_plural = 'Câu hỏi về sản phẩm'
        ordering = ['order', 'id']


class Article(models.Model):
    CATEGORIES = [
        ('cn', 'Thành phần & công nghệ'),
        ('mun', 'Da có mụn'),
        ('mau', 'Da không đều màu'),
        ('nang', 'Chống nắng'),
    ]
    title = models.CharField('Tiêu đề', max_length=300)
    slug = models.SlugField('Đường dẫn', max_length=320, unique=True, blank=True,
                            help_text='Để trống để tự tạo từ tiêu đề')
    category = models.CharField('Chủ đề (bộ lọc)', max_length=10, choices=CATEGORIES, default='cn')
    label = models.CharField('Nhãn hiển thị', max_length=100, blank=True, help_text='VD: Công nghệ, Chống nắng…')
    excerpt = models.TextField('Mô tả ngắn', blank=True)
    image = models.ImageField('Ảnh đại diện', upload_to='article', blank=True)
    content = RichTextUploadingField('Nội dung', blank=True)
    is_featured = models.BooleanField('Bài nổi bật', default=False)
    show_on_home = models.BooleanField('Hiện ở trang chủ', default=True)
    is_published = models.BooleanField('Hiển thị', default=True)
    order = models.PositiveIntegerField('Thứ tự', default=0)
    seo_title = models.CharField('Tiêu đề SEO', max_length=255, blank=True)
    seo_description = models.CharField('Mô tả SEO', max_length=500, blank=True)
    created_at = models.DateTimeField('Ngày tạo', auto_now_add=True)
    updated_at = models.DateTimeField('Cập nhật', auto_now=True)

    class Meta:
        verbose_name = 'Bài viết kiến thức'
        verbose_name_plural = 'Bài viết kiến thức'
        ordering = ['order', '-created_at']

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        self.slug = unique_slug(self, self.slug or self.title)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('dm_article', args=[self.slug])

    @property
    def href(self):
        return self.get_absolute_url()

    @property
    def display_label(self):
        return self.label or self.get_category_display()


class Partner(models.Model):
    REGIONS = [('bac', 'Miền Bắc'), ('nam', 'Miền Nam')]
    region = models.CharField('Khu vực', max_length=10, choices=REGIONS)
    city = models.CharField('Tỉnh / Thành phố', max_length=100)
    name = models.CharField('Tên clinic', max_length=255)
    logo = models.ImageField('Ảnh đại diện (logo)', upload_to='partner', blank=True,
                             help_text='Nên dùng ảnh vuông. Để trống sẽ hiện chữ cái đầu của tên clinic.')
    address = models.CharField('Địa chỉ', max_length=500, blank=True)
    phone = models.CharField('Số điện thoại', max_length=50, blank=True)   # không còn hiển thị, giữ lại dữ liệu cũ
    map_url = models.URLField('Link bản đồ', max_length=1000, blank=True)
    link_url = models.URLField('Link nút "Xem thêm"', max_length=1000, blank=True,
                               help_text='Website hoặc Facebook của clinic. Để trống sẽ mở bản đồ.')
    is_active = models.BooleanField('Hiển thị', default=True)
    order = models.PositiveIntegerField('Thứ tự', default=0)
    created_at = models.DateTimeField('Ngày tạo', auto_now_add=True)

    class Meta:
        verbose_name = 'Đối tác'
        verbose_name_plural = 'Đối tác'
        ordering = ['region', 'order', 'name']

    def __str__(self):
        return self.name

    @property
    def more_url(self):
        """Đích của nút Xem thêm: link riêng -> link bản đồ -> tìm trên Google Maps."""
        return self.link_url or self.map_url or 'https://www.google.com/maps/search/?' + urlencode(
            {'api': 1, 'query': ', '.join(filter(None, [self.name, self.address, self.city]))})


class Faq(models.Model):
    question = models.CharField('Câu hỏi', max_length=500)
    answer = models.TextField('Trả lời')
    is_active = models.BooleanField('Hiển thị', default=True)
    order = models.PositiveIntegerField('Thứ tự', default=0)

    class Meta:
        verbose_name = 'Câu hỏi thường gặp'
        verbose_name_plural = 'Câu hỏi thường gặp (trang chủ)'
        ordering = ['order', 'id']

    def __str__(self):
        return self.question


class ContactMessage(models.Model):
    name = models.CharField('Họ và tên', max_length=255)
    org = models.CharField('Clinic / cơ sở', max_length=255)
    phone = models.CharField('Số điện thoại', max_length=50)
    email = models.EmailField('Email')
    topic = models.CharField('Quan tâm đến', max_length=255, blank=True)
    message = models.TextField('Nội dung')
    is_read = models.BooleanField('Đã xử lý', default=False)
    note = models.TextField('Ghi chú nội bộ', blank=True)
    created_at = models.DateTimeField('Ngày gửi', auto_now_add=True)

    class Meta:
        verbose_name = 'Liên hệ'
        verbose_name_plural = 'Liên hệ'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name} – {self.org}'


class Subscriber(models.Model):
    email = models.EmailField('Email', unique=True)
    created_at = models.DateTimeField('Ngày đăng ký', auto_now_add=True)

    class Meta:
        verbose_name = 'Email đăng ký'
        verbose_name_plural = 'Email đăng ký nhận tin'
        ordering = ['-created_at']

    def __str__(self):
        return self.email


# ---------------------------------------------------------------- tự động tối ưu ảnh tải lên
from django.db.models.signals import pre_save  # noqa: E402
from django.dispatch import receiver  # noqa: E402


@receiver(pre_save)
def _optimize_uploaded_images(sender, instance, **kwargs):
    """Mọi ảnh vừa tải lên trong app được chuyển sang WebP + thu nhỏ nếu quá khổ trước khi lưu."""
    if sender._meta.app_label != 'sleekweb':
        return
    from .images import optimize_instance_images
    optimize_instance_images(instance)
