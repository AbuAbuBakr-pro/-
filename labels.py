import argparse
import os
from decimal import Decimal, InvalidOperation
from pathlib import Path

from reportlab.lib.colors import HexColor, black
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas


FONT = "Verdana Bold"
WIDTH, HEIGHT = 74, 105
NAME_LEFT, NAME_WIDTH = 5, 65
NAME_SIZE, SMALL_SIZE = 24, 9


def width(text, size):
    return pdfmetrics.stringWidth(text, FONT, size) / mm


def wrap(text, size, line_limit):
    lines = []
    for _ in range(line_limit):
        if not text:
            break
        end = len(text)
        while end > 0 and width(text[:end], size) > NAME_WIDTH:
            end -= 1
        if end == 0:
            break
        if end < len(text) and text[end] != " ":
            space = text.rfind(" ", 0, end)
            if space > 0:
                end = space
        lines.append(text[:end])
        text = text[end:].lstrip()
    return lines, text


def layout_name(name):
    large, rest = wrap(name, NAME_SIZE, 2)
    size = SMALL_SIZE
    small, overflow = wrap(rest, size, 2)
    while overflow:
        size *= 0.95
        small, overflow = wrap(rest, size, 2)
    return large, small, size


def draw_text(pdf, text, size, x, y, align="left"):
    pdf.setFont(FONT, size)
    draw = {"left": pdf.drawString, "center": pdf.drawCentredString,
            "right": pdf.drawRightString}[align]
    draw(x * mm, (HEIGHT - y) * mm, text)


def draw_price(pdf, amount, right, baseline, size, cents_size, unit_size):
    rubles, cents = format(amount, ".2f").split(".")
    available = right - (1 if size == 72 else 2)
    scale = min(1, available / width(rubles, size))
    pdf.saveState()
    pdf.translate(right * mm, (HEIGHT - baseline) * mm)
    pdf.scale(scale, 1)
    pdf.setFont(FONT, size)
    pdf.drawRightString(0, 0, rubles)
    pdf.restoreState()
    draw_text(pdf, cents, cents_size, right + 1.4, baseline - size * 0.15)
    draw_text(pdf, "₽/кг", unit_size, right + 1.4, baseline - size * 0.047)


def draw_label(pdf, name_layout, price, old_price):
    promotion = old_price is not None
    if promotion:
        pdf.setFillColor(HexColor("#FFEB3B"))
        pdf.rect(0, 0, WIDTH * mm, HEIGHT * mm, fill=1, stroke=0)
    pdf.setFillColor(black)
    pdf.setStrokeColor(black)
    pdf.setLineWidth(0.34 * mm)
    pdf.rect(0.7 * mm, 0.7 * mm, 72.6 * mm, 103.6 * mm)

    draw_text(pdf, "АКЦИЯ" if promotion else "ЦЕНА", 15, WIDTH / 2, 10.1, "center")
    large, small, size = name_layout
    for line, y in zip(large, (24.1, 34.1)):
        draw_text(pdf, line, NAME_SIZE, NAME_LEFT, y)
    for line, y in zip(small, (43.1, 47.6)):
        draw_text(pdf, line, size, NAME_LEFT, y)

    if promotion:
        draw_price(pdf, old_price, 56.7, 61, 27, 11, 5.5)
        pdf.setStrokeColor(HexColor("#DB100B"))
        pdf.setLineWidth(1.35 * mm)
        pdf.setLineCap(1)
        left = 56.7 - min(54.7, width(str(int(old_price)), 27)) - 1
        pdf.line(left * mm, (HEIGHT - 58.1) * mm, 64.5 * mm, (HEIGHT - 53.1) * mm)
    draw_price(pdf, price, 57.9, 92, 72, 23, 10)


def generate(path, name, price, old_price):
    generate_sheet(path, [(name, price, old_price)], title=name)


def generate_sheet(path, products, title="Ценники"):
    products = list(products)
    if not products:
        raise ValueError("Укажите хотя бы один товар.")
    pdfmetrics.registerFont(TTFont(FONT, str(Path(os.environ["WINDIR"]) / "Fonts/verdanab.ttf")))
    path.parent.mkdir(parents=True, exist_ok=True)
    pdf = Canvas(str(path), pagesize=A4)
    pdf.setTitle(title)
    margin = (A4[1] / mm - 4 * WIDTH) / 2
    for start in range(0, len(products), 8):
        page = products[start:start + 8]
        for slot, (name, price, old_price) in enumerate(page):
            row, column = divmod(slot, 2)
            y = margin + (3 - row) * WIDTH
            pdf.saveState()
            pdf.translate((column + 1) * HEIGHT * mm, y * mm)
            pdf.rotate(90)
            draw_label(pdf, layout_name(name), price, old_price)
            pdf.restoreState()
            pdf.saveState()
            pdf.setStrokeColor(HexColor("#909090"))
            pdf.setLineWidth(0.15 * mm)
            pdf.setDash(1 * mm, 1 * mm)
            pdf.line(column * HEIGHT * mm, y * mm, (column + 1) * HEIGHT * mm, y * mm)
            if column == 0:
                pdf.line(HEIGHT * mm, y * mm, HEIGHT * mm, (y + WIDTH) * mm)
            pdf.restoreState()
        pdf.showPage()
    pdf.save()


def parse_price(value):
    try:
        amount = Decimal(value.replace(",", "."))
        if amount.is_finite() and amount >= 0 and amount == round(amount, 2):
            return abs(amount)
    except InvalidOperation:
        pass
    raise argparse.ArgumentTypeError("Укажите цену цифрами, с точностью до копеек.")


def main():
    parser = argparse.ArgumentParser(description="Один ценник А7 на книжном листе А4.")
    parser.add_argument("name")
    parser.add_argument("price", type=parse_price)
    parser.add_argument("--old-price", type=parse_price)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    name = " ".join(args.name.split())
    if not name:
        parser.error("Укажите название товара.")
    try:
        generate(args.output, name, args.price, args.old_price)
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
