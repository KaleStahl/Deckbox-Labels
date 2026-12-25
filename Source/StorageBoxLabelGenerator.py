'''
StorageBoxLabelGenerator.py
Kale Stahl
Created: 12/22/2026
Last Updated: 12/22/2026
'''

import csv
import math
import os
from pathlib import Path
from types import SimpleNamespace

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from AutomaticLabelGenerator import (
    Container,
    franklin_path,
)


OUTPUT_PATH = "StorageBoxLabels.pdf"
CSV_PATH = "Label_Data.csv"
PROJECT_DIR = Path(__file__).resolve().parent.parent
PAGE_MARGIN = 0.5 * inch
LABEL_GAP = 0.125 * inch
TEXT_BORDER_PADDING = 0.0625 * inch
MAX_NAME_FONT_SIZE = 20

BOX_LABEL_HEIGHT = 3.25 * inch
BOX_LABEL_WIDTH = 12 * inch
NUM_PER_BOX = 21
NUM_COLS = 7

LABEL_WIDTH = BOX_LABEL_WIDTH / NUM_COLS
LABEL_HEIGHT = BOX_LABEL_HEIGHT / (NUM_PER_BOX / NUM_COLS)

IMAGE_ASPECT_RATIO = 7 / 5
LABEL_IMAGE_HEIGHT = LABEL_HEIGHT/2
LABEL_IMAGE_WIDTH = LABEL_IMAGE_HEIGHT * IMAGE_ASPECT_RATIO
TEXT_WIDTH = LABEL_WIDTH - LABEL_IMAGE_WIDTH

COLOR_MAP = {
    "1999 Base-Fossil": colors.HexColor("#3fc462"),
    "2004 Worlds": colors.HexColor("#c44c3f"),
    "2005 Worlds": colors.HexColor("#5891d6"),
    "2006 RS-PK": colors.HexColor("#d65882"),
    "2006 Worlds": colors.HexColor("#88469c"),
    "2007 Worlds": colors.HexColor("#abcfbe"),
    "2008 Worlds": colors.HexColor("#d3a0d9"),
    "2009 Worlds": colors.HexColor("#f78c34"),
    "2010 Worlds": colors.HexColor("#2b8f2e"),
    "2011 Worlds": colors.HexColor("#ebde6e"),
    "2012 Worlds": colors.HexColor("#41294d"),
    "2013 Worlds": colors.HexColor("#273382"),
    "2014 Worlds": colors.HexColor("#802248"),
    "2015 Worlds": colors.HexColor("#225180"),
    "2016 Worlds": colors.HexColor("#bec46a"),
    "2017 PRC-GRI": colors.HexColor("#c45a6e"),
    "2017 Worlds": colors.HexColor("#e376b4"),
    "2018 Worlds": colors.HexColor("#713fa1"),
    "2018 SUM-LOT": colors.HexColor("#f3f57d"),
    "2019 Worlds": colors.HexColor("#fc4842"),
    "2022 Worlds": colors.HexColor("#75d4e0"),
    "2023 Worlds": colors.HexColor("#e80e1c"),
    "2024 Worlds": colors.HexColor("#138f3a"),
    "2025 Worlds": colors.HexColor("#7a5f20"),
    "Expanded": colors.HexColor("#2c7ee8"),
}


def _wrap_text(text, width, font_name, font_size):
    lines = []
    current_line = ""

    for word in text.split():
        candidate = f"{current_line} {word}".strip()
        if stringWidth(candidate, font_name, font_size) <= width:
            current_line = candidate
            continue

        if current_line:
            lines.append(current_line)
            current_line = ""

        if stringWidth(word, font_name, font_size) > width:
            return None
        current_line = word

    if current_line:
        lines.append(current_line)

    return lines


def _fit_wrapped_text(
    text,
    width,
    height,
    font_name,
    max_font_size,
    padding=TEXT_BORDER_PADDING,
):
    usable_width = width - 2 * padding
    usable_height = height - 2 * padding
    if usable_width <= 0 or usable_height <= 0:
        raise ValueError("Text box is too small for the required border padding")

    def layout(font_size):
        lines = _wrap_text(text, usable_width, font_name, font_size)
        if lines is None:
            return None, 0
        if not lines:
            return lines, 0

        ascent, descent = pdfmetrics.getAscentDescent(font_name, font_size)
        line_height = max(font_size * 1.1, ascent - descent)
        total_height = ascent - descent + (len(lines) - 1) * line_height
        fits = (
            max(stringWidth(line, font_name, font_size) for line in lines)
            <= usable_width
            and total_height <= usable_height
        )
        return lines, line_height if fits else 0

    minimum_font_size = 0.25
    lines, line_height = layout(minimum_font_size)
    if not line_height and text.strip():
        raise ValueError(f"Text cannot fit in its box: {text!r}")

    low = minimum_font_size
    high = max_font_size
    for _ in range(24):
        midpoint = (low + high) / 2
        _, midpoint_line_height = layout(midpoint)
        if midpoint_line_height:
            low = midpoint
        else:
            high = midpoint

    lines, line_height = layout(low)
    return low, lines, line_height


def draw_fitted_name_text(container, text, x, y, width, height, background_color):
    font_name = "FranklinGothicHeavy"
    font_size, lines, line_height = _fit_wrapped_text(
        text,
        width,
        height,
        font_name,
        max_font_size=MAX_NAME_FONT_SIZE,
    )
    if not lines:
        return

    luminance = (
        0.299 * background_color.red
        + 0.587 * background_color.green
        + 0.114 * background_color.blue
    )
    container.canvas.setFillColor(
        colors.black if luminance > 0.5 else colors.white
    )
    container.canvas.setFont(font_name, font_size)

    ascent, descent = pdfmetrics.getAscentDescent(font_name, font_size)
    block_height = (
        ascent - descent + (len(lines) - 1) * line_height
    )
    first_baseline = (
        container.y
        + y
        + TEXT_BORDER_PADDING
        + (height - 2 * TEXT_BORDER_PADDING + block_height) / 2
        - ascent
    )
    x_center = container.x + x + width / 2

    for index, line in enumerate(lines):
        container.canvas.drawCentredString(
            x_center,
            first_baseline - index * line_height,
            line,
        )


def calculate_page_grid(printable_width, printable_height):
    page_cols = math.floor(
        (printable_width + LABEL_GAP) / (LABEL_WIDTH + LABEL_GAP)
    )
    page_rows = math.floor(
        (printable_height + LABEL_GAP) / (LABEL_HEIGHT + LABEL_GAP)
    )
    return page_cols, page_rows


def create_storage_box_label(c, xpos, ypos, decklist):
    container = Container(c, xpos, ypos)
    container.draw_rect(
        0,
        0,
        LABEL_WIDTH,
        LABEL_HEIGHT,
        decklist.background_color,
        fill=1,
        stroke=1,
    )

    image_x = LABEL_WIDTH - LABEL_IMAGE_WIDTH
    image_y = 0
    container.draw_image(
        decklist.bottom_image_path,
        image_x,
        image_y,
        LABEL_IMAGE_WIDTH,
        LABEL_IMAGE_HEIGHT,
    )
    container.draw_image(
        decklist.top_image_path,
        image_x,
        image_y + LABEL_IMAGE_HEIGHT,
        LABEL_IMAGE_WIDTH,
        LABEL_IMAGE_HEIGHT,
    )

    format_text_height = 0.125 * inch
    text_buffer = 0.125 * inch / 2

    container.draw_centered_textbox_fit_canvas(
        decklist.format,
        0,
        LABEL_HEIGHT - format_text_height - text_buffer,
        TEXT_WIDTH,
        format_text_height,
        decklist.background_color,
        font_name="FranklinGothicHeavy",
        max_font_size=10,
        min_font_size=4,
    )
    draw_fitted_name_text(
        container,
        decklist.name,
        0,
        0,
        TEXT_WIDTH,
        LABEL_HEIGHT - format_text_height - text_buffer,
        decklist.background_color,
    )
    return container


def read_storage_box_labels_from_csv(csv_path):
    required_columns = {
        "format",
        "name",
        "top_image_path",
        "bottom_image_path",
        "printed",
    }
    decklists = []

    with open(csv_path, newline="", encoding="utf-8") as csvfile:
        reader = csv.DictReader(csvfile)
        missing_columns = required_columns - set(reader.fieldnames or [])
        if missing_columns:
            missing = ", ".join(sorted(missing_columns))
            raise ValueError(f"CSV is missing required columns: {missing}")

        for line_number, row in enumerate(reader, start=2):
            if row["printed"].strip().lower() != "true":
                continue

            deck_format = row["format"].strip()
            if deck_format not in COLOR_MAP:
                raise ValueError(
                    f"Unknown format on CSV line {line_number}: "
                    f"{deck_format!r}"
                )

            decklists.append(
                SimpleNamespace(
                    name=row["name"].strip(),
                    format=deck_format,
                    background_color=COLOR_MAP[deck_format],
                    top_image_path=row["top_image_path"].strip(),
                    bottom_image_path=row["bottom_image_path"].strip(),
                )
            )

    return decklists


def create_pdf(output_path=OUTPUT_PATH, csv_path=CSV_PATH):
    output_file = Path(output_path)
    if not output_file.is_absolute():
        output_file = PROJECT_DIR / output_file

    csv_file = Path(csv_path)
    if not csv_file.is_absolute():
        csv_file = PROJECT_DIR / csv_file

    original_directory = Path.cwd()
    try:
        os.chdir(PROJECT_DIR)

        print("Reading decklists from CSV...", end=" ")
        decklists = read_storage_box_labels_from_csv(csv_file)
        print("Done.")

        if not decklists:
            raise RuntimeError(
                f"No printable decklists were found in {csv_file}"
            )

        c = canvas.Canvas(str(output_file), pagesize=letter)
        page_width, page_height = letter
        printable_width = page_width - 2 * PAGE_MARGIN
        printable_height = page_height - 2 * PAGE_MARGIN
        page_cols, page_rows = calculate_page_grid(
            printable_width, printable_height
        )
        labels_per_page = page_cols * page_rows
        grid_width = page_cols * LABEL_WIDTH + (page_cols - 1) * LABEL_GAP
        grid_height = page_rows * LABEL_HEIGHT + (page_rows - 1) * LABEL_GAP
        grid_x = PAGE_MARGIN + (printable_width - grid_width) / 2
        grid_y = PAGE_MARGIN + (printable_height - grid_height) / 2

        print("Generating labels...", end=" ")
        for index, decklist in enumerate(decklists):
            slot = index % labels_per_page
            row = slot // page_cols
            column = slot % page_cols

            create_storage_box_label(
                c,
                grid_x + column * (LABEL_WIDTH + LABEL_GAP),
                grid_y + row * (LABEL_HEIGHT + LABEL_GAP),
                decklist,
            )

            if (
                (index + 1) % labels_per_page == 0
                and index + 1 < len(decklists)
            ):
                c.showPage()

        c.save()
        print("Done.")
    finally:
        os.chdir(original_directory)

    num_pages = math.ceil(len(decklists) / labels_per_page)
    print(f"Generated {len(decklists)} labels across {num_pages} pages.")

    full_path = str(output_file.resolve())
    print("PDF saved to:", full_path)

    if output_file.exists():
        try:
            print("Now opening PDF.")
            os.startfile(full_path)
        except Exception as exc:
            print(f"Error opening PDF: {exc}")
    else:
        print("ERROR: file not found")


if __name__ == "__main__":
    print("\nCURRENT SETTINGS:")
    print("Storage Label Size: ", LABEL_WIDTH / inch, "x", LABEL_HEIGHT / inch, " inches")
    print(
        "Labels per page: ",
        math.prod(
            calculate_page_grid(
                letter[0] - 2 * PAGE_MARGIN,
                letter[1] - 2 * PAGE_MARGIN,
            )
        ),
    )
    print("Font: ", franklin_path)
    print("CSV: ", CSV_PATH)
    print("Output PDF: ", OUTPUT_PATH)
    print()

    create_pdf()
    input("\nPress Enter to exit.")
