import csv
import io
import json
import random
from datetime import date, timedelta

from django.conf import settings
from django.http import HttpResponse
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (HRFlowable, Image, Paragraph, SimpleDocTemplate,
                                  Spacer, Table, TableStyle)

NAVY   = colors.HexColor("#1F3864")
STEEL  = colors.HexColor("#2E5C8A")
LIGHT  = colors.HexColor("#EBF2FA")
GREEN  = colors.HexColor("#10b981")
AMBER  = colors.HexColor("#f59e0b")
GREY   = colors.HexColor("#64748b")
RED    = colors.HexColor("#ef4444")
WHITE  = colors.white
BLACK  = colors.black

STATUS_COLOR = {
    "IN_USE":       GREEN,
    "MAINTENANCE":  AMBER,
    "RETIRED":      GREY,
    "TRANSFERRED":  STEEL,
}

APP_NAME = "AssetTrack"
APP_TAGLINE = "Track Smart. Audit Fast."


def _logo_path():
    import os
    p = os.path.join(settings.BASE_DIR, "assets", "static", "assets", "img", "logo_icon.png")
    return p if os.path.exists(p) else None


def export_assets_pdf(queryset, response=None):
    if response is None:
        response = HttpResponse(content_type="application/pdf")
        response["Content-Disposition"] = 'attachment; filename="Asset_Register.pdf"'

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4),
                            leftMargin=15*mm, rightMargin=15*mm,
                            topMargin=15*mm, bottomMargin=15*mm)

    styles  = getSampleStyleSheet()
    story   = []

    # ── Header: app name + tagline only, logo in the top-right corner ──
    header_style = ParagraphStyle("header", fontSize=18, textColor=NAVY,
                                  fontName="Helvetica-Bold", alignment=0, spaceAfter=2)
    sub_style    = ParagraphStyle("sub",    fontSize=10, textColor=STEEL,
                                  fontName="Helvetica-Oblique", alignment=0, spaceAfter=0)

    logo_path = _logo_path()
    title_cell = [Paragraph(APP_NAME, header_style), Paragraph(APP_TAGLINE, sub_style)]
    if logo_path:
        logo_img = Image(logo_path, width=22*mm, height=22*mm)
        header_tbl = Table([[title_cell, logo_img]], colWidths=[227*mm, 40*mm])
        header_tbl.setStyle(TableStyle([
            ("VALIGN", (0,0),(-1,-1), "MIDDLE"),
            ("ALIGN",  (1,0),(1,0), "RIGHT"),
            ("BOTTOMPADDING", (0,0),(-1,-1), 6),
        ]))
    else:
        header_tbl = Table([title_cell], colWidths=[267*mm])
    story.append(header_tbl)
    story.append(HRFlowable(width="100%", thickness=1.2, color=STEEL))
    story.append(Spacer(1, 6*mm))

    # ── Title + date ──
    story.append(Paragraph("ASSET REGISTER REPORT",
        ParagraphStyle("title", fontSize=14, fontName="Helvetica-Bold",
                       textColor=NAVY, alignment=1, spaceAfter=2)))
    story.append(Paragraph(f"Generated on: {date.today().strftime('%d %B %Y')}  |  Total Assets: {queryset.count()}",
        ParagraphStyle("meta", fontSize=9, textColor=GREY, alignment=1, spaceAfter=4)))
    story.append(Spacer(1, 3*mm))

    # ── Summary row ──
    from assets.models import Asset
    counts = {s: queryset.filter(status=s).count() for s,_ in Asset.STATUS_CHOICES}
    sum_data = [["In Use","Under Maintenance","Retired","Transferred"],
                [str(counts["IN_USE"]), str(counts["MAINTENANCE"]),
                 str(counts["RETIRED"]),str(counts["TRANSFERRED"])]]
    sum_tbl = Table(sum_data, colWidths=[66.75*mm]*4)
    sum_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0,0),(0,0), GREEN),
        ("BACKGROUND", (1,0),(1,0), AMBER),
        ("BACKGROUND", (2,0),(2,0), GREY),
        ("BACKGROUND", (3,0),(3,0), STEEL),
        ("TEXTCOLOR",  (0,0),(-1,0), WHITE),
        ("FONTNAME",   (0,0),(-1,0), "Helvetica-Bold"),
        ("FONTSIZE",   (0,0),(-1,0), 9),
        ("FONTNAME",   (0,1),(-1,1), "Helvetica-Bold"),
        ("FONTSIZE",   (0,1),(-1,1), 18),
        ("ALIGN",      (0,0),(-1,-1), "CENTER"),
        ("VALIGN",     (0,0),(-1,-1), "MIDDLE"),
        ("TOPPADDING", (0,0),(-1,-1), 6),
        ("BOTTOMPADDING",(0,0),(-1,-1), 6),
        ("BACKGROUND", (0,1),(0,1), colors.HexColor("#d1fae5")),
        ("BACKGROUND", (1,1),(1,1), colors.HexColor("#fef3c7")),
        ("BACKGROUND", (2,1),(2,1), colors.HexColor("#f1f5f9")),
        ("BACKGROUND", (3,1),(3,1), colors.HexColor("#dbeafe")),
        ("TEXTCOLOR",  (0,1),(0,1), GREEN),
        ("TEXTCOLOR",  (1,1),(1,1), AMBER),
        ("TEXTCOLOR",  (2,1),(2,1), GREY),
        ("TEXTCOLOR",  (3,1),(3,1), STEEL),
    ]))
    story.append(sum_tbl)
    story.append(Spacer(1, 6*mm))

    # ── Asset table ──
    col_w  = [26*mm, 44*mm, 24*mm, 34*mm, 32*mm, 26*mm, 24*mm, 24*mm, 26*mm]
    headers = ["Asset ID","Name","Category","Department","Location","Status","Purchase Date","Warranty To","Current Value"]
    rows    = [headers]

    ps = ParagraphStyle("cell", fontSize=7, fontName="Helvetica", leading=9)
    for a in queryset.select_related("department"):
        rows.append([
            Paragraph(a.asset_id, ps),
            Paragraph(a.name, ps),
            Paragraph(a.get_category_display(), ps),
            Paragraph(str(a.department) if a.department else "—", ps),
            Paragraph(a.location or "—", ps),
            Paragraph(a.get_status_display(), ps),
            Paragraph(a.purchase_date.strftime("%d %b %Y") if a.purchase_date else "—", ps),
            Paragraph(a.warranty_expiry_date.strftime("%d %b %Y") if a.warranty_expiry_date else "—", ps),
            Paragraph(f"₹{a.depreciated_value:,.0f}" if a.depreciated_value is not None else "—", ps),
        ])

    tbl = Table(rows, colWidths=col_w, repeatRows=1)
    style = [
        ("BACKGROUND",   (0,0),(-1,0), NAVY),
        ("TEXTCOLOR",    (0,0),(-1,0), WHITE),
        ("FONTNAME",     (0,0),(-1,0), "Helvetica-Bold"),
        ("FONTSIZE",     (0,0),(-1,0), 8),
        ("ALIGN",        (0,0),(-1,0), "CENTER"),
        ("ROWBACKGROUNDS",(0,1),(-1,-1), [WHITE, colors.HexColor("#f8fafc")]),
        ("GRID",         (0,0),(-1,-1), 0.4, colors.HexColor("#cbd5e1")),
        ("TOPPADDING",   (0,0),(-1,-1), 5),
        ("BOTTOMPADDING",(0,0),(-1,-1), 5),
        ("LEFTPADDING",  (0,0),(-1,-1), 4),
        ("RIGHTPADDING", (0,0),(-1,-1), 4),
        ("VALIGN",       (0,0),(-1,-1), "MIDDLE"),
    ]
    for i, a in enumerate(queryset, start=1):
        c = STATUS_COLOR.get(a.status, BLACK)
        style.append(("TEXTCOLOR", (5,i),(5,i), c))
        style.append(("FONTNAME",  (5,i),(5,i), "Helvetica-Bold"))
    tbl.setStyle(TableStyle(style))
    story.append(tbl)

    # ── Footer ──
    story.append(Spacer(1, 6*mm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=GREY))
    story.append(Paragraph(
        f"{APP_NAME} &nbsp;\u00b7&nbsp; {APP_TAGLINE}",
        ParagraphStyle("footer", fontSize=7, textColor=GREY, alignment=1, spaceBefore=4),
    ))

    doc.build(story)
    response.write(buf.getvalue())
    return response


def export_assets_csv(queryset, response=None):
    if response is None:
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="Assets_Export.csv"'
    writer = csv.writer(response)
    writer.writerow(["Asset ID","Name","Category","Department","Location",
                     "Status","Purchase Date","Purchase Cost","Current Value","Warranty Expiry",
                     "Next Maintenance","Maintenance Notes","Created At"])
    for a in queryset.select_related("department"):
        writer.writerow([
            a.asset_id, a.name, a.get_category_display(),
            str(a.department) if a.department else "",
            a.location, a.get_status_display(),
            a.purchase_date or "", a.purchase_cost or "", a.depreciated_value or "",
            a.warranty_expiry_date or "", a.next_maintenance_date or "",
            a.maintenance_notes, a.created_at.strftime("%Y-%m-%d %H:%M"),
        ])
    return response


# ───────────────────────── Dashboard chart helpers ─────────────────────────

def maintenance_accuracy_series(months=6):
    """% of assets whose maintenance is on-time vs overdue, for each of the last N months,
    approximated from current next_maintenance_date / status data (no historical snapshot store)."""
    from assets.models import Asset
    from django.utils import timezone as tz
    today = tz.now().date()
    labels, on_time_pct = [], []
    for i in range(months - 1, -1, -1):
        ref_month = (today.month - i - 1) % 12 + 1
        ref_year  = today.year + ((today.month - i - 1) // 12)
        label = date(ref_year, ref_month, 1).strftime("%b")
        labels.append(label)
        cutoff = date(ref_year, ref_month, 28)
        total = Asset.objects.filter(created_at__date__lte=cutoff).exclude(status="RETIRED").count()
        overdue = Asset.objects.filter(created_at__date__lte=cutoff,
                                        next_maintenance_date__lt=cutoff).exclude(status="RETIRED").count()
        pct = round(((total - overdue) / total) * 100, 1) if total else 100
        on_time_pct.append(pct)
    return {"labels": labels, "data": on_time_pct}


def asset_health_breakdown():
    """Classifies each non-retired asset into Healthy / At Risk / Critical based on maintenance status."""
    from assets.models import Asset
    qs = Asset.objects.exclude(status="RETIRED")
    critical = qs.filter(next_maintenance_date__lt=date.today()).count()
    at_risk  = qs.filter(next_maintenance_date__gte=date.today(),
                          next_maintenance_date__lte=date.today() + timedelta(days=7)).count()
    healthy  = qs.count() - critical - at_risk
    return {"labels": ["Healthy","At Risk","Critical"], "data": [max(healthy,0), at_risk, critical],
            "colors": ["#00c97a","#f5a623","#ff4560"]}


def fail_to_maintain_trend(months=6):
    """Month-by-month count of assets that were overdue on maintenance at the end of each month,
    approximated from currently-stored dates (a proper time-series would need periodic snapshots)."""
    from assets.models import Asset
    today = date.today()
    labels, counts = [], []
    for i in range(months - 1, -1, -1):
        ref_month = (today.month - i - 1) % 12 + 1
        ref_year  = today.year + ((today.month - i - 1) // 12)
        cutoff = date(ref_year, ref_month, 28)
        labels.append(date(ref_year, ref_month, 1).strftime("%b"))
        counts.append(Asset.objects.filter(next_maintenance_date__lt=cutoff,
                                            created_at__date__lte=cutoff).exclude(status="RETIRED").count())
    return {"labels": labels, "data": counts}


# ───────────────────────── Demo data generation ─────────────────────────

ASSET_NAMES = {
    "MACHINERY": ["Hydraulic Press","CNC Lathe","Overhead Crane Unit","Rolling Mill Motor","Conveyor Drive Unit","Industrial Compressor","Blast Furnace Sensor Rig","Welding Robot Arm"],
    "IT_EQUIPMENT": ["Dell Latitude Laptop","HP ProDesk Workstation","Cisco Network Switch","Server Rack Unit","UPS Backup Unit","Barcode Scanner","Laser Printer","Video Conference Kit"],
    "TOOL": ["Torque Wrench Set","Digital Multimeter","Angle Grinder","Hydraulic Jack","Pipe Wrench Set","Cordless Drill","Pressure Gauge Kit"],
    "FURNITURE": ["Office Workstation Desk","Ergonomic Chair","Filing Cabinet","Conference Table","Storage Locker"],
    "OTHER": ["Fire Extinguisher Unit","Safety Helmet Rack","First-Aid Station","Portable Generator"],
}
LOCATIONS = ["Block A, Ground Floor","Block B, 1st Floor","Shop Floor 2","Store Room 4","IT Block, Room 204",
             "Maintenance Bay 1","Control Room","Warehouse 3","Admin Block","Rolling Mill Section"]


def generate_sample_assets(count, department_ids=None):
    """Build unsaved Asset instances with realistic sample values for a new installation.

    The caller bulk-creates them and then generates QR codes (bulk_create skips save())."""
    from assets.models import Asset, Department
    import uuid as _uuid
    depts = list(Department.objects.filter(id__in=department_ids)) if department_ids else list(Department.objects.all())
    if not depts:
        depts = [None]
    today = date.today()
    out = []
    for _ in range(count):
        cat = random.choice(list(ASSET_NAMES.keys()))
        name = random.choice(ASSET_NAMES[cat])
        purchase_date = today - timedelta(days=random.randint(30, 365 * 6))
        status = random.choices(
            ["IN_USE","MAINTENANCE","RETIRED","TRANSFERRED"], weights=[70, 15, 8, 7])[0]
        next_maint = today + timedelta(days=random.randint(-30, 120))
        cost = round(random.uniform(8000, 350000), 2)
        life = random.choice([3,4,5,6,8,10])
        warranty = purchase_date + timedelta(days=random.choice([365, 730, 1095, 1460]))
        out.append(Asset(
            asset_id=f"RSP-{_uuid.uuid4().hex[:8].upper()}",
            name=f"{name} #{random.randint(100,999)}",
            category=cat,
            department=random.choice(depts),
            purchase_date=purchase_date,
            status=status,
            location=random.choice(LOCATIONS),
            next_maintenance_date=next_maint,
            purchase_cost=cost,
            useful_life_years=life,
            salvage_value_pct=random.choice([5,10,15,20]),
            warranty_expiry_date=warranty,
        ))
    return out


# ───────────────────────── Bulk CSV/XLSX import ─────────────────────────

REQUIRED_COLUMNS = ["name"]
OPTIONAL_COLUMNS = ["category","department","location","purchase_date","purchase_cost",
                    "useful_life_years","salvage_value_pct","warranty_expiry_date",
                    "next_maintenance_date","status","maintenance_notes"]


def parse_bulk_upload(uploaded_file, max_rows=5000, default_department=None):
    """Parses a CSV or XLSX upload into a list of row-dicts, enforcing max_rows.
    Returns (rows, errors). Does not touch the database."""
    import os
    name = uploaded_file.name.lower()
    rows = []
    errors = []

    if name.endswith(".csv"):
        decoded = uploaded_file.read().decode("utf-8-sig", errors="replace").splitlines()
        reader = csv.DictReader(decoded)
        for i, row in enumerate(reader, start=2):
            rows.append({k.strip().lower(): (v or "").strip() for k, v in row.items() if k})
    else:
        import openpyxl
        wb = openpyxl.load_workbook(uploaded_file, read_only=True, data_only=True)
        ws = wb.active
        header = None
        for i, row in enumerate(ws.iter_rows(values_only=True)):
            if i == 0:
                header = [str(c).strip().lower() if c else "" for c in row]
                continue
            row_dict = {header[j]: (str(row[j]).strip() if row[j] is not None else "")
                        for j in range(min(len(header), len(row)))}
            if any(row_dict.values()):
                rows.append(row_dict)

    if len(rows) > max_rows:
        errors.append(f"Upload contains {len(rows)} rows, which exceeds the {max_rows}-row limit per upload. "
                       f"Please split the file into smaller batches.")
        return [], errors

    for col in REQUIRED_COLUMNS:
        missing = [i for i, r in enumerate(rows, start=2) if not r.get(col)]
        if missing:
            errors.append(f"Column '{col}' is required and is missing/empty on {len(missing)} row(s).")

    return rows, errors


def build_assets_from_rows(rows, default_department=None):
    """Converts parsed row-dicts into unsaved Asset instances, looking up/creating departments by name."""
    from assets.models import Asset, Department
    import uuid as _uuid
    from datetime import datetime

    def parse_date(v):
        if not v:
            return None
        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d %b %Y", "%m/%d/%Y"):
            try:
                return datetime.strptime(v, fmt).date()
            except ValueError:
                continue
        return None

    dept_cache = {}
    def get_department(name):
        if not name:
            return default_department
        key = name.strip().lower()
        if key in dept_cache:
            return dept_cache[key]
        dept, _ = Department.objects.get_or_create(name__iexact=name.strip(), defaults={"name": name.strip()})
        dept_cache[key] = dept
        return dept

    valid_categories = {c[0] for c in Asset.CATEGORY_CHOICES}
    valid_statuses   = {c[0] for c in Asset.STATUS_CHOICES}

    assets = []
    for r in rows:
        category = (r.get("category") or "OTHER").strip().upper().replace(" ", "_")
        if category not in valid_categories:
            category = "OTHER"
        status = (r.get("status") or "IN_USE").strip().upper().replace(" ", "_")
        if status not in valid_statuses:
            status = "IN_USE"
        assets.append(Asset(
            asset_id=f"RSP-{_uuid.uuid4().hex[:8].upper()}",
            name=r.get("name") or "Unnamed Asset",
            category=category,
            department=get_department(r.get("department")),
            location=r.get("location") or "",
            purchase_date=parse_date(r.get("purchase_date")),
            purchase_cost=float(r["purchase_cost"]) if r.get("purchase_cost") else None,
            useful_life_years=int(r["useful_life_years"]) if r.get("useful_life_years") else 5,
            salvage_value_pct=int(r["salvage_value_pct"]) if r.get("salvage_value_pct") else 10,
            warranty_expiry_date=parse_date(r.get("warranty_expiry_date")),
            next_maintenance_date=parse_date(r.get("next_maintenance_date")),
            status=status,
            maintenance_notes=r.get("maintenance_notes") or "",
        ))
    return assets


# ───────────────────────── Excel (.xlsx) export ─────────────────────────

def export_assets_xlsx(queryset, response=None):
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter

    if response is None:
        response = HttpResponse(content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        response["Content-Disposition"] = 'attachment; filename="Assets_Export.xlsx"'

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Assets"

    headers = ["Asset ID","Name","Category","Department","Location","Status","Purchase Date",
               "Purchase Cost","Current Value","Warranty Expiry","Next Maintenance",
               "Maintenance Notes","Created At"]
    ws.append(headers)
    header_fill = PatternFill("solid", fgColor="1F3864")
    for col_idx, _ in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col_idx)
        cell.font = Font(color="FFFFFF", bold=True)
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")

    for a in queryset.select_related("department"):
        ws.append([
            a.asset_id, a.name, a.get_category_display(),
            str(a.department) if a.department else "", a.location, a.get_status_display(),
            a.purchase_date.strftime("%Y-%m-%d") if a.purchase_date else "",
            float(a.purchase_cost) if a.purchase_cost else "",
            a.depreciated_value or "",
            a.warranty_expiry_date.strftime("%Y-%m-%d") if a.warranty_expiry_date else "",
            a.next_maintenance_date.strftime("%Y-%m-%d") if a.next_maintenance_date else "",
            a.maintenance_notes, a.created_at.strftime("%Y-%m-%d %H:%M"),
        ])

    widths = [16, 28, 14, 18, 20, 14, 14, 13, 13, 14, 15, 30, 17]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"

    wb.save(response)
    return response


# ───────────────────────── In-app notification queue ─────────────────────────

def generate_system_notifications():
    """Creates persisted Notification rows for overdue maintenance, warranties expiring within
    30 days, and low-stock consumables — the in-app equivalent of an email/SMS alert, without
    needing a real SMTP/SMS gateway. De-duplicated per day so re-running this doesn't spam
    the same alert; safe to call on every dashboard load."""
    from assets.models import Asset, Consumable, Notification
    today = date.today()
    day_key = today.isoformat()
    created = 0

    for a in Asset.objects.filter(next_maintenance_date__lt=today).exclude(status="RETIRED"):
        key = f"MAINT-{a.asset_id}-{day_key}"
        if not Notification.objects.filter(dedupe_key=key).exists():
            Notification.objects.create(
                category="MAINTENANCE_OVERDUE", title="Maintenance overdue",
                message=f"{a.name} ({a.asset_id}) is overdue for maintenance since {a.next_maintenance_date:%d %b %Y}.",
                asset=a, dedupe_key=key,
            )
            created += 1

    for a in Asset.objects.filter(warranty_expiry_date__gte=today,
                                    warranty_expiry_date__lte=today + timedelta(days=30)).exclude(status="RETIRED"):
        key = f"WARR-{a.asset_id}-{day_key}"
        if not Notification.objects.filter(dedupe_key=key).exists():
            Notification.objects.create(
                category="WARRANTY_EXPIRING", title="Warranty expiring soon",
                message=f"Warranty for {a.name} ({a.asset_id}) expires {a.warranty_expiry_date:%d %b %Y}.",
                asset=a, dedupe_key=key,
            )
            created += 1

    for c in Consumable.objects.filter(quantity_on_hand__lte=models_F_reorder()):
        key = f"STOCK-{c.pk}-{day_key}"
        if not Notification.objects.filter(dedupe_key=key).exists():
            Notification.objects.create(
                category="LOW_STOCK", title="Low stock",
                message=f"{c.name} is low ({c.quantity_on_hand} {c.get_unit_display()} remaining, "
                        f"reorder threshold {c.reorder_threshold}).",
                consumable=c, dedupe_key=key,
            )
            created += 1

    return created


def models_F_reorder():
    """Small helper so the low-stock query reads quantity_on_hand <= reorder_threshold
    using an F-expression without importing django.db.models at module top-level twice."""
    from django.db.models import F
    return F("reorder_threshold")


# ───────────────────────── Email OTP (two-factor login) ─────────────────────────

def send_login_otp(user):
    """Generates a 6-digit OTP, stores its SHA-256 hash with a 5-minute expiry, and emails it
    via the configured EMAIL_BACKEND (console backend in development — the code will appear
    in the server log/terminal rather than a real inbox until SMTP is configured)."""

    import hashlib
    import secrets as _secrets
    from django.core.mail import send_mail
    from django.core.cache import cache
    from assets.models import LoginOTP

    # Rate limiting: allow max 3 OTP requests per hour per user
    cache_key = f"otp_requests_{user.id}"
    request_count = cache.get(cache_key, 0)
    if request_count >= 3:
        raise Exception("Too many OTP requests. Please wait an hour before trying again.")

    code = f"{_secrets.randbelow(1000000):06d}"
    code_hash = hashlib.sha256(code.encode()).hexdigest()
    LoginOTP.objects.create(
        user=user, code_hash=code_hash,
        expires_at=timezone_now() + timedelta(minutes=5),
    )
    cache.set(cache_key, request_count + 1, 3600)  # track within 1-hour window

    send_mail(
        subject="Your AssetTrack sign-in code",
        message=f"Your one-time sign-in code is {code}. It expires in 5 minutes.\n\n"
                f"If you didn't request this, you can ignore this email.",
        from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None),
        recipient_list=[user.email] if user.email else [],
        fail_silently=False,
    )
    return code  # displayed on screen only when DEMO_OTP_DISPLAY is enabled for console email


def timezone_now():
    from django.utils import timezone as _tz
    return _tz.now()


def verify_login_otp(user, submitted_code):
    import hashlib
    from assets.models import LoginOTP
    code_hash = hashlib.sha256(submitted_code.encode()).hexdigest()
    otp = LoginOTP.objects.filter(user=user, is_used=False).order_by("-created_at").first()
    if not otp:
        return False, "No pending code. Please sign in again."
    if otp.is_expired:
        return False, "This code has expired. Please sign in again to get a new one."
    otp.attempts += 1
    otp.save(update_fields=["attempts"])
    if otp.attempts > 5:
        return False, "Too many attempts. Please sign in again to get a new code."
    if code_hash != otp.code_hash:
        return False, "Incorrect code. Please try again."
    otp.is_used = True
    otp.save(update_fields=["is_used"])
    return True, None


# ───────────────────────── Budget / cost-centre report ─────────────────────────

def budget_by_department_quarter(quarters=4):
    """Aggregates purchase spend by department for the last N quarters (based on purchase_date),
    plus each department's current (depreciated) fleet value, for a cost-centre / budget view."""
    from assets.models import Asset, Department
    today = date.today()

    def quarter_of(d):
        return (d.year, (d.month - 1) // 3 + 1)

    q_list = []
    y, q = quarter_of(today)
    for _ in range(quarters):
        q_list.append((y, q))
        q -= 1
        if q == 0:
            q, y = 4, y - 1
    q_list.reverse()
    labels = [f"Q{q} {y}" for y, q in q_list]

    dept_rows = []
    for dept in Department.objects.all():
        spend_per_q = []
        for (y, q) in q_list:
            start_month = (q - 1) * 3 + 1
            end_month = start_month + 2
            spend = Asset.objects.filter(
                department=dept, purchase_date__year=y,
                purchase_date__month__gte=start_month, purchase_date__month__lte=end_month,
            ).aggregate(total=models_Sum("purchase_cost"))["total"] or 0
            spend_per_q.append(float(spend))
        current_value = sum(a.depreciated_value or 0 for a in Asset.objects.filter(department=dept).exclude(status="RETIRED"))
        dept_rows.append({"department": dept, "spend_per_quarter": spend_per_q,
                           "total_spend": sum(spend_per_q), "current_value": round(current_value, 2)})
    dept_rows.sort(key=lambda r: r["total_spend"], reverse=True)
    return {"labels": labels, "rows": dept_rows}


def models_Sum(field):
    from django.db.models import Sum as _Sum
    return _Sum(field)


# ───────────────────────── Asset utilization heatmap ─────────────────────────

def utilization_by_location():
    """Groups assets by physical location, returning active/idle/maintenance/retired counts
    and a 0-100 'idle score' used to colour the heatmap grid (higher = more idle/retired
    stock sitting at that location relative to its total fleet)."""
    from assets.models import Asset
    locations = {}
    for a in Asset.objects.exclude(location="").select_related("department"):
        loc = a.location
        locations.setdefault(loc, {"total": 0, "in_use": 0, "maintenance": 0, "retired": 0, "transferred": 0})
        locations[loc]["total"] += 1
        key = {"IN_USE": "in_use", "MAINTENANCE": "maintenance", "RETIRED": "retired", "TRANSFERRED": "transferred"}[a.status]
        locations[loc][key] += 1

    rows = []
    for loc, c in locations.items():
        idle_score = round(((c["retired"] + c["maintenance"]) / c["total"]) * 100, 1) if c["total"] else 0
        rows.append({"location": loc, **c, "idle_score": idle_score})
    rows.sort(key=lambda r: r["idle_score"], reverse=True)
    return rows
