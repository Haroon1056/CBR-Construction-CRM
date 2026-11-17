
"""One-page, landscape-A3 branded roof inspection report (no database writes)."""
from __future__ import annotations

import io
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A3, A4, landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas
from django.conf import settings
from django.utils import timezone

NAVY = colors.HexColor("#102449")
BLUE = colors.HexColor("#116BE8")
RED = colors.HexColor("#C8102E")
MUTED = colors.HexColor("#607494")
LINE = colors.HexColor("#E1E9F3")
WHITE = colors.white
PAPER = colors.HexColor("#F5F8FD")
GREEN_BG = colors.HexColor("#E5F8EF")
AMBER_BG = colors.HexColor("#FFF5E6")
BLUE_BG = colors.HexColor("#ECF5FF")


def safe(value, fallback="—"):
    return (
        str(value)
        if value is not None and str(value).strip()
        else fallback
    )


def title(value):
    return safe(value).replace("_", " ").title()


def lines_for(text, font, size, limit):
    """Wrap text within a fixed width without interpreting markup."""
    out = []

    for paragraph in str(text or "").splitlines():
        words = paragraph.split()
        if not words:
            continue

        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()

            if current and stringWidth(
                candidate, font, size
            ) > limit:
                out.append(current)
                current = word
            else:
                current = candidate

            while (
                stringWidth(current, font, size) > limit
                and len(current) > 1
            ):
                cut = len(current) - 1

                while (
                    cut > 1
                    and stringWidth(
                        current[:cut], font, size
                    ) > limit
                ):
                    cut -= 1

                out.append(current[:cut])
                current = current[cut:]

        if current:
            out.append(current)

    return out


def put(
    canvas,
    x,
    y,
    value,
    size=9,
    color=NAVY,
    bold=False,
    max_width=None,
):
    font = "Helvetica-Bold" if bold else "Helvetica"
    text = safe(value)

    if max_width:
        while (
            text
            and stringWidth(text, font, size) > max_width
        ):
            text = text[:-2].rstrip() + "…"

    canvas.setFont(font, size)
    canvas.setFillColor(color)
    canvas.drawString(x, y, text)


def card(canvas, x, top, width, height, heading, bg=WHITE):
    y = top - height

    canvas.setFillColor(bg)
    canvas.setStrokeColor(LINE)
    canvas.roundRect(
        x, y, width, height, 9,
        fill=1,
        stroke=1,
    )

    put(
        canvas,
        x + 12,
        top - 20,
        heading,
        11,
        NAVY,
        True,
        width - 24,
    )

    canvas.setStrokeColor(LINE)
    canvas.line(
        x + 12,
        top - 28,
        x + width - 12,
        top - 28,
    )

    return top - 43


def kv(
    canvas,
    x,
    y,
    label,
    value,
    width,
    size=8.0,
    step=18,
):
    put(
        canvas,
        x,
        y,
        label,
        size,
        MUTED,
        max_width=width * 0.47,
    )

    txt = safe(value)
    font = "Helvetica-Bold"

    while (
        txt
        and stringWidth(txt, font, size) > width * 0.52
    ):
        txt = txt[:-2].rstrip() + "…"

    canvas.setFont(font, size)
    canvas.setFillColor(NAVY)
    canvas.drawRightString(x + width, y, txt)

    canvas.setStrokeColor(LINE)
    canvas.line(x, y - 6, x + width, y - 6)

    return y - step


def paragraphs(
    canvas,
    x,
    top,
    width,
    text,
    max_lines,
    size=8.4,
    leading=11,
    color=NAVY,
):
    rows = lines_for(
        text, "Helvetica", size, width
    )

    if not rows:
        rows = ["Not recorded"]

    truncated = len(rows) > max_lines
    rows = rows[:max_lines]

    if truncated:
        rows[-1] = (
            rows[-1][:max(0, len(rows[-1]) - 4)]
            + " …"
        )

    for index, row in enumerate(rows):
        put(
            canvas,
            x,
            top - index * leading,
            row,
            size,
            color,
            max_width=width,
        )

    return top - len(rows) * leading


def draw_photo(canvas, photo, x, top, width, height):
    canvas.setStrokeColor(LINE)
    canvas.setFillColor(PAPER)

    canvas.roundRect(
        x,
        top - height,
        width,
        height,
        5,
        fill=1,
        stroke=1,
    )

    try:
        with photo.file.open("rb") as fp:
            data = fp.read()

        image = ImageReader(io.BytesIO(data))
        image_width, image_height = image.getSize()

        available_height = height - 20

        scale = min(
            (width - 5) / image_width,
            (available_height - 5) / image_height,
        )

        new_width = image_width * scale
        new_height = image_height * scale

        canvas.drawImage(
            image,
            x + (width - new_width) / 2,
            top
            - 3
            - (available_height - new_height) / 2
            - new_height,
            new_width,
            new_height,
            mask="auto",
        )

    except Exception:
        put(
            canvas,
            x + 8,
            top - 25,
            "Photo unavailable",
            8,
            MUTED,
            max_width=width - 16,
        )

    put(
        canvas,
        x + 5,
        top - height + 7,
        safe(photo.caption, "Inspection photo"),
        7,
        MUTED,
        max_width=width - 10,
    )


def render_inspection_pdf(obj):
    """
    Produce a single landscape A3 page.

    Contains only report content:
      - Company branding
      - Customer, property and inspection information
      - Condition, measurements, roofing materials
      - Checklist, photos, findings and recommendations

    Does not include the application's report sidebar.

    Returns a BytesIO buffer.
    """
    out = io.BytesIO()

    # Standard A4 landscape PDF
    a4_width, a4_height = landscape(A4)

    # Preserve the existing A3 design coordinates
    width, height = landscape(A3)

    canvas = Canvas(
        out,
        pagesize=(a4_width, a4_height),
        pageCompression=1,
    )

    # Scale the entire report to fit A4
    scale_factor = min(
        a4_width / width,
        a4_height / height,
    )

    canvas.scale(scale_factor, scale_factor)

    canvas.setTitle(
        f"CBR Roof Inspection Report "
        f"{str(obj.id)[:8].upper()}"
    )

    margin = 28
    gap = 10
    usable = width - 2 * margin

    main_x = margin
    content_width = usable

    canvas.setFillColor(PAPER)
    canvas.rect(
        0, 0, width, height,
        fill=1,
        stroke=0,
    )

    # ------------------------------------------------
    # HEADER: Company logo + title + property
    # ------------------------------------------------

    canvas.setFillColor(WHITE)
    canvas.roundRect(
        margin,
        height - 112,
        usable,
        87,
        9,
        fill=1,
        stroke=0,
    )

    logo = (
        Path(settings.BASE_DIR).parent
        / "frontend"
        / "public"
        / "brand"
        / "cbr-logo.png"
    )

    if logo.is_file():
        try:
            canvas.drawImage(
                str(logo),
                margin + 13,
                height - 104,
                width=90,
                height=70,
                preserveAspectRatio=True,
                anchor="c",
                mask="auto",
            )
        except Exception:
            pass

    put(
        canvas,
        margin + 110,
        height - 65,
        "CBR CONSTRUCTION",
        13,
        NAVY,
        True,
    )

    put(
        canvas,
        margin + 110,
        height - 81,
        "& RESTORATION",
        10,
        RED,
        True,
    )

    put(
        canvas,
        margin + 365,
        height - 62,
        "ROOF INSPECTION REPORT",
        20,
        NAVY,
        True,
    )

    put(
        canvas,
        margin + 365,
        height - 83,
        (
            f"INS-{str(obj.id)[:6].upper()}"
            f"  |  {title(obj.status)}"
        ),
        9,
        MUTED,
    )

    address_obj = (
        obj.property.source_lead or obj.property
    )

    address = ", ".join(
        filter(
            None,
            [
                getattr(
                    address_obj,
                    "property_street",
                    None,
                )
                or getattr(
                    address_obj, "street", ""
                ),
                getattr(
                    address_obj,
                    "property_city",
                    None,
                )
                or getattr(
                    address_obj, "city", ""
                ),
                getattr(
                    address_obj,
                    "property_state",
                    None,
                )
                or getattr(
                    address_obj, "state", ""
                ),
            ],
        )
    )

    put(
        canvas,
        width - 275,
        height - 63,
        "PROPERTY",
        8,
        MUTED,
        True,
    )

    put(
        canvas,
        width - 275,
        height - 83,
        address,
        9,
        NAVY,
        True,
        230,
    )

    canvas.setFillColor(RED)
    canvas.rect(
        margin,
        height - 115,
        usable,
        4,
        fill=1,
        stroke=0,
    )

    # ------------------------------------------------
    # CUSTOMER / PROPERTY / INSPECTION DETAILS
    # ------------------------------------------------

    top = height - 126
    col_width = (content_width - gap * 2) / 3

    y = card(
        canvas,
        main_x,
        top,
        col_width,
        116,
        "CUSTOMER INFORMATION",
    )

    customer_obj = (
        obj.customer.lead or obj.customer
    )

    customer = (
        f"{customer_obj.first_name} "
        f"{customer_obj.last_name}"
    ).strip()

    put(
        canvas,
        main_x + 12,
        y,
        customer,
        10,
        NAVY,
        True,
        col_width - 24,
    )

    paragraphs(
        canvas,
        main_x + 12,
        y - 18,
        col_width - 24,
        address,
        4,
        8.2,
        12,
        MUTED,
    )

    property_x = main_x + col_width + gap

    y = card(
        canvas,
        property_x,
        top,
        col_width,
        116,
        "PROPERTY INFORMATION",
    )

    street = (
        getattr(
            address_obj, "property_street", None
        )
        or getattr(
            address_obj, "street", ""
        )
    )

    put(
        canvas,
        property_x + 12,
        y,
        safe(street),
        9,
        NAVY,
        True,
        col_width - 24,
    )

    paragraphs(
        canvas,
        property_x + 12,
        y - 17,
        col_width - 24,
        address,
        4,
        8,
        11,
        MUTED,
    )

    detail_x = main_x + 2 * (
        col_width + gap
    )

    y = card(
        canvas,
        detail_x,
        top,
        col_width,
        116,
        "INSPECTION DETAILS",
    )

    date_text = (
        timezone.localtime(
            obj.scheduled_at
        ).strftime(
            "%b %d, %Y  %I:%M %p"
        )
        if obj.scheduled_at
        else "Not scheduled"
    )

    inspector = (
        (
            obj.inspector.user.get_full_name()
            or obj.inspector.user.email
        )
        if obj.inspector_id
        else "Unassigned"
    )

    for label, value in [
        ("Date", date_text),
        ("Inspector", inspector),
        (
            "Type",
            title(obj.inspection_type),
        ),
        ("Weather", safe(obj.weather)),
    ]:
        y = kv(
            canvas,
            detail_x + 12,
            y,
            label,
            value,
            col_width - 24,
            7.5,
            18,
        )

    # ------------------------------------------------
    # CONDITION / MEASUREMENTS / MATERIALS / CHECKLIST
    # ------------------------------------------------

    top -= 126
    metric_width = (
        content_width - gap * 3
    ) / 4

    metric_x = [
        main_x + i * (metric_width + gap)
        for i in range(4)
    ]

    condition_colors = {
        "good": GREEN_BG,
        "excellent": GREEN_BG,
        "fair": AMBER_BG,
        "poor": colors.HexColor(
            "#FFE9EC"
        ),
        "needs_repair": colors.HexColor(
            "#FFE9EC"
        ),
    }

    card(
        canvas,
        metric_x[0],
        top,
        metric_width,
        223,
        "OVERALL CONDITION",
    )

    canvas.setFillColor(
        condition_colors.get(
            obj.condition, BLUE_BG
        )
    )

    canvas.roundRect(
        metric_x[0] + 10,
        top - 107,
        metric_width - 20,
        58,
        7,
        fill=1,
        stroke=0,
    )

    put(
        canvas,
        metric_x[0] + 20,
        top - 81,
        title(obj.condition),
        18,
        NAVY,
        True,
        metric_width - 40,
    )

    paragraphs(
        canvas,
        metric_x[0] + 12,
        top - 124,
        metric_width - 24,
        obj.summary,
        7,
        8.0,
        12,
    )

    y = card(
        canvas,
        metric_x[1],
        top,
        metric_width,
        223,
        "ROOF MEASUREMENTS",
    )

    measurements = [
        (
            "Area",
            f"{safe(obj.roof_area_sqft)} sq ft",
        ),
        (
            "Perimeter",
            f"{safe(obj.roof_perimeter_ft)} ft",
        ),
        (
            "Ridge",
            f"{safe(obj.ridge_length_ft)} ft",
        ),
        (
            "Eave",
            f"{safe(obj.eave_length_ft)} ft",
        ),
        (
            "Facets",
            safe(obj.roof_facets),
        ),
        (
            "Pitch",
            safe(obj.pitch),
        ),
    ]

    for label, value in measurements:
        y = kv(
            canvas,
            metric_x[1] + 12,
            y,
            label,
            value,
            metric_width - 24,
            7.5,
            27,
        )

    y = card(
        canvas,
        metric_x[2],
        top,
        metric_width,
        223,
        "ROOF MATERIALS",
    )

    materials = [
        (
            "Material",
            obj.roof_material,
        ),
        (
            "Brand",
            obj.roof_brand,
        ),
        (
            "Color",
            obj.roof_color,
        ),
        (
            "Age",
            f"{safe(obj.roof_age_years)} years",
        ),
    ]

    for label, value in materials:
        y = kv(
            canvas,
            metric_x[2] + 12,
            y,
            label,
            value,
            metric_width - 24,
            7.5,
            27,
        )

    y = card(
        canvas,
        metric_x[3],
        top,
        metric_width,
        223,
        "INSPECTION CHECKLIST",
    )

    checklist_items = (
        "shingles",
        "structure",
        "flashing",
        "chimney",
        "gutters",
        "ventilation",
        "skylights",
        "penetrations",
        "drip_edge",
        "other",
    )

    for name in checklist_items:
        value = (
            obj.checklist or {}
        ).get(name, "na")

        put(
            canvas,
            metric_x[3] + 12,
            y,
            title(name),
            7.5,
            MUTED,
            max_width=metric_width * 0.58,
        )

        if value in (
            "good", "excellent"
        ):
            color = colors.HexColor(
                "#167C52"
            )
        elif value == "fair":
            color = colors.HexColor(
                "#B57118"
            )
        elif value in (
            "poor", "needs_repair"
        ):
            color = RED
        else:
            color = MUTED

        canvas.setFillColor(color)
        canvas.setFont(
            "Helvetica-Bold", 7.5
        )

        canvas.drawRightString(
            metric_x[3] + metric_width - 12,
            y,
            "N/A"
            if value == "na"
            else title(value),
        )

        y -= 17

    # ------------------------------------------------
    # INSPECTION PHOTOS — UP TO SIX
    # ------------------------------------------------

    top -= 233
    photo_height = 124

    card(
        canvas,
        main_x,
        top,
        content_width,
        photo_height,
        "INSPECTION PHOTOS",
    )

    photos = list(
        obj.photos.all()[:6]
    )

    total_photos = obj.photos.count()
    photo_count = max(1, len(photos))

    photo_width = (
        content_width
        - 24
        - (photo_count - 1) * 7
    ) / photo_count

    for index, photo in enumerate(
        photos
    ):
        draw_photo(
            canvas,
            photo,
            main_x
            + 12
            + index * (photo_width + 7),
            top - 34,
            photo_width,
            78,
        )

    if not photos:
        put(
            canvas,
            main_x + 14,
            top - 80,
            "No photographs attached",
            8,
            MUTED,
        )

    if total_photos > 6:
        put(
            canvas,
            main_x + content_width - 110,
            top - 20,
            f"+{total_photos - 6} more attached",
            8,
            BLUE,
            True,
        )

    # ------------------------------------------------
    # FINDINGS / RECOMMENDATIONS / CONCLUSION
    # ------------------------------------------------

    top -= 134
    bottom_height = 171
    bottom_width = (
        content_width - 2 * gap
    ) / 3

    report_sections = [
        (
            "FINDINGS",
            AMBER_BG,
            "\n".join(
                "• " + str(finding)
                for finding in (
                    obj.findings or []
                )[:12]
            ),
        ),
        (
            "RECOMMENDATIONS",
            BLUE_BG,
            obj.recommendations,
        ),
        (
            "CONCLUSION",
            GREEN_BG,
            obj.summary,
        ),
    ]

    for index, (
        heading, background, body
    ) in enumerate(report_sections):
        x = (
            main_x
            + index * (bottom_width + gap)
        )

        y = card(
            canvas,
            x,
            top,
            bottom_width,
            bottom_height,
            heading,
            background,
        )

        paragraphs(
            canvas,
            x + 12,
            y,
            bottom_width - 24,
            body,
            10,
            8,
            11,
        )

    # ------------------------------------------------
    # FOOTER — NO CRM SIDEBAR CONTENT
    # ------------------------------------------------

    put(
        canvas,
        margin,
        19,
        (
            "CBR CONSTRUCTION & RESTORATION"
            " • CONFIDENTIAL"
            " • INSPECTION REPORT"
        ),
        7,
        MUTED,
    )

    put(
        canvas,
        width - 195,
        19,
        "ONE-PAGE INSPECTION REPORT",
        7,
        MUTED,
        True,
    )

    canvas.showPage()
    canvas.save()

    out.seek(0)
    return out
