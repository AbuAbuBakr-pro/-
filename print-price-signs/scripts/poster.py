import argparse
from pathlib import Path

from PIL import Image
from reportlab.lib.colors import HexColor, black, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from labels import (
    FONT, PRICE_UNITS, discount_text, draw_discount, parse_price, parse_unit,
    register_font, width,
)


RED = HexColor("#CC160F")
YELLOW = HexColor("#FFEB3B")


def draw_text(pdf, value, size, x, y, align="left", color=black):
    pdf.setFillColor(color)
    pdf.setFont(FONT, size)
    draw = {"left": pdf.drawString, "center": pdf.drawCentredString,
            "right": pdf.drawRightString}[align]
    draw(x * mm, (297 - y) * mm, value)


def draw_amount(pdf, amount, right, baseline, size, available, unit="kg"):
    rubles, cents = format(amount, ".2f").split(".")
    natural_width = width(rubles, size)
    digits_width = min(available, natural_width)
    pdf.saveState()
    pdf.translate(right * mm, (297 - baseline) * mm)
    pdf.scale(digits_width / natural_width, 1)
    pdf.setFillColor(black)
    pdf.setFont(FONT, size)
    pdf.drawRightString(0, 0, rubles)
    pdf.restoreState()
    if size == 190:
        draw_text(pdf, cents, 49, right + 3, baseline - 26)
        draw_text(pdf, PRICE_UNITS[unit], 24, right + 4, baseline - 7)
    else:
        draw_text(pdf, cents, 23, right + 3, baseline - 10)
        draw_text(pdf, PRICE_UNITS[unit], 12, right + 3, baseline - 1)
    return digits_width


def load_photo(path):
    with Image.open(path) as source:
        if source.format != "PNG":
            raise ValueError("Для плаката нужен PNG с прозрачным фоном.")
        photo = source.convert("RGBA")
    alpha = photo.getchannel("A")
    w, h = photo.size
    if alpha.histogram()[0] < w * h * 0.05:
        raise ValueError("У фото нет прозрачного фона. Подготовьте вырезку товара на прозрачном PNG.")
    opaque = alpha.point(lambda value: 255 if value >= 128 else 0).getbbox()
    if opaque is None:
        raise ValueError("В PNG нет видимого товара.")
    left, top, right, bottom = opaque
    if left == 0 or top == 0 or right == w or bottom == h:
        raise ValueError("Товар касается края кадра. Нужна вырезка целиком с прозрачным отступом.")
    return ImageReader(photo)


def draw_title(pdf, name):
    size, available = 53, 183
    words = name.split()
    if width(name, size) <= available or len(words) == 1:
        draw_text(pdf, name, size * min(1, available / width(name, size)), 105, 60, "center")
        return 63

    breaks = [(" ".join(words[:i]), " ".join(words[i:])) for i in range(1, len(words))]
    lines = min(breaks, key=lambda pair: max(width(line, size) for line in pair))
    size *= min(1, available / max(width(line, size) for line in lines))
    for line, baseline in zip(lines, (52, 70)):
        draw_text(pdf, line, size, 105, baseline, "center")
    return 76


def generate(path, name, price, old_price, promo, photo_path, unit="kg"):
    register_font()
    promotion = promo or old_price is not None
    photo = load_photo(photo_path)
    pw, ph = photo.getSize()
    path.parent.mkdir(parents=True, exist_ok=True)
    pdf = Canvas(str(path), pagesize=A4)
    pdf.setTitle(name)
    pdf.setFillColor(YELLOW if promotion else white)
    pdf.rect(0, 0, *A4, fill=1, stroke=0)
    pdf.setStrokeColor(black)
    pdf.setLineWidth(0.65 * mm)
    pdf.rect(7 * mm, 7 * mm, 196 * mm, 283 * mm)
    draw_text(pdf, "АКЦИЯ" if promotion else "ЦЕНА", 40, 105, 33,
              "center", RED if promotion else black)
    photo_top = draw_title(pdf, name)
    photo_bottom = 189
    scale = min(191 * mm / pw, (photo_bottom - photo_top) * mm / ph)
    photo_center = (photo_top + photo_bottom) / 2
    pdf.drawImage(photo, (A4[0] - pw * scale) / 2,
                  (297 - photo_center) * mm - ph * scale / 2,
                  width=pw * scale, height=ph * scale, mask="auto")
    discount = discount_text(price, old_price)
    if discount:
        draw_discount(pdf, discount, 22, 297 - 207, 66, 16, 35)
    if old_price is not None:
        digits_width = draw_amount(pdf, old_price, 154, 205, 57, 56 if discount else 129, unit=unit)
        pdf.setStrokeColor(RED)
        pdf.setLineWidth(2.6 * mm)
        pdf.setLineCap(1)
        pdf.line(min(107, 151 - digits_width) * mm, 94 * mm, 178 * mm, 108 * mm)
    draw_amount(pdf, price, 155, 270, 190, 145, unit=unit)
    pdf.showPage()
    pdf.save()


def main():
    parser = argparse.ArgumentParser(description="Один плакат А4 с фото товара.")
    parser.add_argument("name")
    parser.add_argument("price", type=parse_price)
    parser.add_argument("--old-price", type=parse_price)
    parser.add_argument("--promo", action="store_true")
    parser.add_argument("--unit", type=parse_unit, default="kg", metavar="{kg,piece}")
    parser.add_argument("--photo", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    words = args.name.split()
    if not 1 <= len(words) <= 4:
        parser.error("Название должно содержать от одного до четырёх слов.")
    try:
        generate(args.output, " ".join(words), args.price, args.old_price, args.promo, args.photo, unit=args.unit)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
