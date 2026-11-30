"""Nạp dữ liệu ban đầu cho website Dermalosophy (lấy từ nội dung thiết kế).

    python manage.py seed_dermalosophy          # thêm / cập nhật dữ liệu mẫu, không ghi đè nội dung đã sửa
    python manage.py seed_dermalosophy --reset  # xoá nội dung (sản phẩm, bài viết, FAQ, SEO, đối tác) rồi nạp lại
"""
import json
from pathlib import Path

from django.core.files import File
from django.core.management.base import BaseCommand
from django.db import transaction
from django.urls import reverse

from sleekweb.models import Article, Faq, Partner, Product, ProductFaq, ProductImage, SeoPage, SiteSetting

ASSETS = Path(__file__).resolve().parents[2] / 'static' / 'dermalosophy' / 'assets'

SEO = {
    'dm_home': ('Dermalosophy Việt Nam', 'Dermalosophy Việt Nam: mỹ phẩm da liễu chuyên sâu đến từ Israel.'),
    'dm_san_pham': ('Sản phẩm | Dermalosophy Việt Nam', 'Danh mục sản phẩm Dermalosophy tại Việt Nam: ACN Bio Gel, Pigmento New Skin Cream và Demi Makeup SPF 50.'),
    'dm_kien_thuc': ('Kiến thức làn da | Dermalosophy Việt Nam', 'Thư viện kiến thức chăm sóc da: thành phần, công nghệ TTDS, chăm sóc da có mụn, da không đều màu và chống nắng.'),
    'dm_ve_dermalosophy': ('Về Dermalosophy | Dermalosophy Việt Nam', 'Dermalosophy Việt Nam: kết nối triết lý mỹ phẩm da liễu chuyên sâu từ Israel với chăm sóc da chuyên nghiệp tại Việt Nam.'),
    'dm_doi_tac': ('Danh sách đối tác | Dermalosophy Việt Nam', 'Danh sách clinic và cơ sở chăm sóc da phân phối sản phẩm Dermalosophy tại Miền Bắc và Miền Nam.'),
    'dm_lien_he': ('Liên hệ | Dermalosophy Việt Nam', 'Liên hệ Dermalosophy Việt Nam (Công ty TNHH Cosbeauty): câu hỏi về sản phẩm và thông tin hợp tác dành cho clinic.'),
    'dm_phap_ly': ('Thông tin pháp lý | Dermalosophy Việt Nam', 'Thông tin pháp lý của website Dermalosophy Việt Nam, vận hành bởi Công ty TNHH Cosbeauty.'),
    'dm_bao_mat': ('Chính sách bảo mật | Dermalosophy Việt Nam', 'Chính sách bảo mật thông tin cá nhân của website Dermalosophy Việt Nam.'),
}

PRODUCTS = json.loads((Path(__file__).resolve().parent / 'seed_data' / 'products.json').read_text(encoding='utf-8'))

FAQS = [
    ('Dermalosophy là thương hiệu gì?', 'Dermalosophy là thương hiệu mỹ phẩm chuyên nghiệp đến từ Israel, với định hướng chăm sóc da chuyên sâu.'),
    ('Website Việt Nam hiện giới thiệu những sản phẩm nào?', 'Website tập trung vào ba sản phẩm: ACN BIO GEL, DEMI MAKEUP MOISTURIZING AND PROTECTION SPF 50 và PIGMENTO NEW SKIN CREAM.'),
    ('Sản phẩm Dermalosophy được phân phối qua kênh nào?', 'Sản phẩm được phân phối cho các clinic. Clinic cần tìm hiểu thông tin hợp tác có thể liên hệ Cosbeauty qua trang Liên hệ.'),
    ('Làm thế nào để tìm hiểu sản phẩm phù hợp với nhu cầu chăm sóc da?', 'Bạn có thể xem trang thông tin của từng sản phẩm để tìm hiểu công thức, hướng dẫn sử dụng và lưu ý. Nếu cần tư vấn lựa chọn, hãy trao đổi với chuyên viên tại clinic.'),
    ('Tôi tìm hướng dẫn sử dụng sản phẩm ở đâu?', 'Hướng dẫn và lưu ý sử dụng được trình bày tại trang thông tin sản phẩm. Vui lòng đọc nhãn sản phẩm và làm theo hướng dẫn đi kèm.'),
    ('Các sản phẩm có thể dùng chung trong một routine không?', 'Việc kết hợp sản phẩm phụ thuộc vào công thức và routine hiện tại. Hãy tham khảo thông tin từng sản phẩm và hỏi chuyên viên tại clinic nếu chưa chắc cách kết hợp.'),
    ('Tôi có thể liên hệ Dermalosophy Việt Nam bằng cách nào?', 'Truy cập mục Liên hệ để gửi câu hỏi về sản phẩm hoặc thông tin dành cho clinic.'),
]


TTDS_HTML = (
    '<h2>Targeted Transcutaneous Delivery System</h2>'
    '<p>Một trong những nền tảng công nghệ được Dermalosophy giới thiệu là TTDS, viết tắt của Targeted Transcutaneous Delivery System.</p>'
    '<p>Theo tài liệu thương hiệu, TTDS là hệ thống dẫn truyền hoạt chất qua da được thiết kế nhằm hỗ trợ quá trình phân phối các thành phần '
    'trong công thức đến những vùng da mục tiêu.</p>'
    '<p>Trong mỹ phẩm, hiệu quả của một thành phần không chỉ phụ thuộc vào bản thân hoạt chất mà còn liên quan đến nồng độ, độ ổn định, '
    'nền công thức và khả năng tương tác với da. Vì vậy, công nghệ dẫn truyền là một khía cạnh quan trọng trong quá trình phát triển công thức chăm sóc da.</p>')
TP_HTML = (
    '<h2>Dermalosophy chú trọng lựa chọn các thành phần có nhiều đặc tính sinh học liên quan đến chăm sóc da</h2>'
    '<p>Những thành phần như Sebacic Acid, Adipic Acid và các dẫn xuất vitamin A xuất hiện trong danh mục công thức của thương hiệu, '
    'hướng đến các nhu cầu như chăm sóc da dầu, bề mặt da kém mịn và các dấu hiệu tuổi tác.</p>'
    '<p>Thay vì chỉ nhìn vào một hoạt chất riêng lẻ, Dermalosophy tiếp cận việc phát triển sản phẩm thông qua sự phối hợp giữa nhiều thành phần trong cùng công thức.</p>')


def product_html(slug, faq_only=False):
    """Nội dung bài viết lấy từ thông tin sản phẩm (mô tả, ứng dụng, cách dùng, FAQ)."""
    d = next(x for x in PRODUCTS if x['slug'] == slug)
    url = reverse('dm_product', args=[slug])
    parts = []
    if not faq_only:
        parts += [d['content'], '<h2>Ứng dụng</h2><p>%s</p>' % d['application'],
                  '<h2>Cách sử dụng</h2><ol>%s</ol>' % ''.join('<li>%s</li>' % x for x in d['how_to_use'].splitlines() if x.strip())]
    parts.append('<h2>Câu hỏi thường gặp</h2>' + ''.join('<h3>%s</h3><p>%s</p>' % (q, a) for q, a in d['faqs']))
    parts.append('<p>Xem thông tin đầy đủ tại trang <a href="%s">%s</a>.</p>' % (url, d['name']))
    return ''.join(parts)


def articles():
    return [
        dict(slug='cong-nghe-dan-truyen-ttds', title='Công nghệ dẫn truyền là một khía cạnh quan trọng trong phát triển công thức chăm sóc da',
             category='cn', label='Công nghệ', image='pg/kt-feat.webp', is_featured=True, show_on_home=False, order=0, content=TTDS_HTML,
             excerpt='TTDS (Targeted Transcutaneous Delivery System) là hệ thống dẫn truyền hoạt chất qua da, được thiết kế nhằm hỗ trợ quá trình phân phối các thành phần trong công thức đến những vùng da mục tiêu.'),
        dict(slug='ttds-he-thong-dan-truyen-hoat-chat-qua-da', title='TTDS: hệ thống dẫn truyền hoạt chất qua da', category='cn', label='Công nghệ',
             image='pg/kt-a1.webp', order=1, content=TTDS_HTML,
             excerpt='Vì sao hiệu quả của một thành phần còn phụ thuộc vào nồng độ, độ ổn định, nền công thức và khả năng tương tác với da.'),
        dict(slug='triet-ly-thanh-phan-da-chuc-nang', title='Triết lý thành phần đa chức năng', category='cn', label='Thành phần',
             image='pg/kt-a2.webp', order=2, content=TP_HTML,
             excerpt='Sebacic Acid, Adipic Acid và các dẫn xuất vitamin A trong danh mục công thức của Dermalosophy.'),
        dict(slug='da-dau-de-xuat-hien-mun-va-bit-tac', title='Da dầu, dễ xuất hiện mụn và bít tắc', category='mun', label='Chăm sóc da có mụn',
             image='pg/kt-a3.webp', order=3, content=product_html('acn-bio-gel'),
             excerpt='Zinc acetate kết hợp các chiết xuất thực vật trong ACN BIO GEL, và cách cân nhắc đưa vào routine.'),
        dict(slug='vet-tham-khong-deu-mau-va-tang-sac-to', title='Vết thâm, không đều màu và tăng sắc tố', category='mau', label='Da không đều màu',
             image='pg/kt-a4.webp', order=4, content=product_html('pigmento-new-skin-cream'),
             excerpt='Tranexamic acid kết hợp acetyl glucosamine và các chất chống oxy hóa trong PIGMENTO NEW SKIN CREAM.'),
        dict(slug='thoa-kem-chong-nang-the-nao-cho-du', title='Thoa kem chống nắng thế nào cho đủ?', category='nang', label='Chống nắng',
             image='pg/kt-a5.webp', order=5, content=product_html('demi-makeup-spf-50'),
             excerpt='Thoa một lượng vừa đủ lên vùng da tiếp xúc với ánh nắng, thoa lại mỗi 2 giờ và sau khi đổ mồ hôi hoặc bơi lội.'),
        dict(slug='kem-chong-nang-co-mau-khac-gi-kem-khong-mau', title='Kem chống nắng có màu khác gì kem không màu?', category='nang', label='Chống nắng',
             image='pg/kt-a6.webp', order=6, content=product_html('demi-makeup-spf-50', faq_only=True),
             excerpt='Câu hỏi thường gặp về sắc màu, chỉ số SPF 50 và vị trí của DEMI MAKEUP SPF 50 trong routine buổi sáng.'),
    ]


def attach(obj, field, asset):
    f = getattr(obj, field)
    if f:
        return
    src = ASSETS / asset
    with open(src, 'rb') as fh:
        f.save(src.name, File(fh), save=False)


class Command(BaseCommand):
    help = 'Nạp dữ liệu ban đầu cho website Dermalosophy'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='Xoá nội dung cũ trước khi nạp')

    @transaction.atomic
    def handle(self, *args, reset=False, **opts):
        if reset:
            for m in (Product, Article, Faq, SeoPage, Partner):
                m.objects.all().delete()
            SiteSetting.objects.all().delete()

        SiteSetting.load()

        for page, (title, desc) in SEO.items():
            SeoPage.objects.get_or_create(page=page, defaults={'title': title, 'description': desc})

        IMG_FIELDS = ['image', 'howto_image', 'before_image', 'after_image', 'banner_image', 'box_image', 'story_image']
        for data in PRODUCTS:
            data = dict(data)
            imgs = {f: data.pop(f) for f in IMG_FIELDS if f in data}
            gallery, faqs = data.pop('gallery', []), data.pop('faqs', [])
            obj, created = Product.objects.get_or_create(slug=data['slug'], defaults=data)
            if not created:  # chỉ điền vào các ô còn trống, không ghi đè nội dung đã sửa
                for k, v in data.items():
                    if getattr(obj, k) in ('', None):
                        setattr(obj, k, v)
            for f, asset in imgs.items():
                attach(obj, f, asset)
            obj.save()
            if not obj.images.exists():
                for i, asset in enumerate(gallery):
                    pi = ProductImage(product=obj, order=i)
                    attach(pi, 'image', asset)
                    pi.save()
            if not obj.faqs.exists():
                for i, (q, a) in enumerate(faqs):
                    ProductFaq.objects.create(product=obj, question=q, answer=a, order=i)

        for data in articles():
            data = dict(data)
            image = data.pop('image')
            obj, created = Article.objects.get_or_create(slug=data['slug'], defaults=data)
            if not created and not obj.content:
                obj.content = data['content']
            attach(obj, 'image', image)
            obj.save()

        if not Faq.objects.exists():
            for i, (q, a) in enumerate(FAQS, 1):
                Faq.objects.create(question=q, answer=a, order=i)

        self.stdout.write(self.style.SUCCESS(
            f'Xong: {SeoPage.objects.count()} trang SEO, {Product.objects.count()} sản phẩm, '
            f'{Article.objects.count()} bài viết, {Faq.objects.count()} FAQ, {Partner.objects.count()} đối tác.'))
