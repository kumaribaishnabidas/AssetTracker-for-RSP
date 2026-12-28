import uuid
from io import BytesIO
import qrcode
from django.core.files import File
from django.db import models
from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone


class Department(models.Model):
    name = models.CharField(max_length=100, unique=True)
    class Meta:
        ordering = ["name"]
    def __str__(self):
        return self.name


class EmployeeProfile(models.Model):
    ROLE_CHOICES = [("ADMIN","Admin"),("STAFF","Staff"),("VIEWER","Viewer")]
    user       = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    employee_id= models.CharField(max_length=20, unique=True)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True)
    role       = models.CharField(max_length=10, choices=ROLE_CHOICES, default="STAFF")
    phone      = models.CharField(max_length=15, blank=True)
    profile_photo = models.ImageField(upload_to="profile_photos/", blank=True, null=True)

    # Fast sign-in: browser passkey (WebAuthn) credential reference
    webauthn_credential_id = models.CharField(max_length=255, blank=True, null=True, unique=True)
    webauthn_public_key     = models.TextField(blank=True, null=True)
    webauthn_sign_count     = models.PositiveIntegerField(default=0)

    # Fast sign-in: face-descriptor reference for camera face recognition
    face_descriptor = models.TextField(blank=True, null=True,
        help_text="JSON-encoded 128-point face descriptor captured client-side at enrolment.")

    def __str__(self):
        return f"{self.employee_id} – {self.user.get_full_name() or self.user.username}"

    @property
    def has_passkey(self):
        return bool(self.webauthn_credential_id)

    @property
    def has_face_login(self):
        return bool(self.face_descriptor)


class DailySeedLog(models.Model):
    """Tracks the automatic '+100 assets/day' demo-data seeding so it only runs once per day."""
    date_seeded = models.DateField(unique=True)
    count_added = models.PositiveIntegerField(default=0)
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date_seeded"]

    def __str__(self):
        return f"{self.date_seeded}: +{self.count_added} assets"


class ActiveAssetManager(models.Manager):
    """Default manager: hides soft-deleted assets everywhere except the Recycle Bin."""
    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class Asset(models.Model):
    STATUS_CHOICES   = [("IN_USE","In Use"),("MAINTENANCE","Under Maintenance"),("RETIRED","Retired"),("TRANSFERRED","Transferred")]
    CATEGORY_CHOICES = [("MACHINERY","Machinery"),("IT_EQUIPMENT","IT Equipment"),("TOOL","Tool"),("FURNITURE","Furniture"),("OTHER","Other")]

    asset_id             = models.CharField(max_length=20, unique=True, editable=False)
    name                 = models.CharField(max_length=150)
    category             = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="OTHER")
    department           = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, related_name="assets")
    purchase_date        = models.DateField(null=True, blank=True)
    status               = models.CharField(max_length=20, choices=STATUS_CHOICES, default="IN_USE")
    location             = models.CharField(max_length=150, blank=True)
    qr_code              = models.ImageField(upload_to="qr_codes/", blank=True, null=True)
    barcode              = models.ImageField(upload_to="barcodes/", blank=True, null=True)
    next_maintenance_date= models.DateField(null=True, blank=True)
    maintenance_notes    = models.TextField(blank=True)
    created_at           = models.DateTimeField(auto_now_add=True)
    updated_at           = models.DateTimeField(auto_now=True)

    # ── Soft delete (Recycle Bin) ──
    is_deleted           = models.BooleanField(default=False)
    deleted_at           = models.DateTimeField(null=True, blank=True)
    deleted_by           = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="deleted_assets")

    # ── Depreciation ──
    purchase_cost        = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True,
        help_text="Original purchase cost (₹). Used to auto-calculate straight-line depreciation.")
    useful_life_years    = models.PositiveIntegerField(null=True, blank=True, default=5,
        help_text="Expected useful life in years, for straight-line depreciation and the asset-age timeline.")
    salvage_value_pct    = models.PositiveIntegerField(null=True, blank=True, default=10,
        help_text="Residual/salvage value at end of useful life, as a percentage of purchase cost.")

    # ── Warranty ──
    warranty_expiry_date = models.DateField(null=True, blank=True)

    objects     = ActiveAssetManager()  # default: excludes soft-deleted assets
    all_objects = models.Manager()      # includes everything, for the Recycle Bin

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.asset_id} – {self.name}"

    def save(self, *args, **kwargs):
        is_new = self._state.adding
        if not self.asset_id:
            self.asset_id = f"RSP-{uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)
        if is_new or not self.qr_code:
            self.generate_qr_code()
        if is_new or not self.barcode:
            self.generate_barcode()

    def soft_delete(self, user=None):
        self.is_deleted = True
        self.deleted_at = timezone.now()
        self.deleted_by = user
        self.save(update_fields=["is_deleted", "deleted_at", "deleted_by"])

    def restore(self):
        self.is_deleted = False
        self.deleted_at = None
        self.deleted_by = None
        self.save(update_fields=["is_deleted", "deleted_at", "deleted_by"])

    def generate_qr_code(self):
        from django.conf import settings
        path = reverse("asset_detail", args=[self.asset_id])
        base = getattr(settings, "SITE_BASE_URL", "").rstrip("/")
        url  = f"{base}{path}" if base else path
        qr  = qrcode.QRCode(version=1, box_size=8, border=4)
        qr.add_data(url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buf = BytesIO()
        img.save(buf, format="PNG")
        self.qr_code.save(f"{self.asset_id}.png", File(buf), save=False)
        Asset.all_objects.filter(pk=self.pk).update(qr_code=self.qr_code.name)

    def generate_barcode(self):
        """Generates a Code-128 linear barcode as an alternative to the QR code, for sites
        using older label printers/scanners that only read 1D barcodes. Requires the
        `python-barcode` package (`pip install python-barcode`) — see README."""
        try:
            import barcode as barcode_lib
            from barcode.writer import ImageWriter
        except ImportError:
            return  # python-barcode not installed; QR code remains the primary identifier
        buf = BytesIO()
        code = barcode_lib.get("code128", self.asset_id, writer=ImageWriter())
        code.write(buf, options={"write_text": True, "module_height": 8.0, "font_size": 8, "quiet_zone": 2})
        self.barcode.save(f"{self.asset_id}_barcode.png", File(buf), save=False)
        Asset.all_objects.filter(pk=self.pk).update(barcode=self.barcode.name)

    def get_absolute_url(self):
        return reverse("asset_detail", args=[self.asset_id])

    @property
    def is_maintenance_overdue(self):
        return bool(self.next_maintenance_date and self.next_maintenance_date < timezone.now().date())

    @property
    def maintenance_due_soon(self):
        if self.next_maintenance_date:
            delta = (self.next_maintenance_date - timezone.now().date()).days
            return 0 <= delta <= 7
        return False

    # ── Warranty helpers ──
    @property
    def is_warranty_expired(self):
        return bool(self.warranty_expiry_date and self.warranty_expiry_date < timezone.now().date())

    @property
    def warranty_expiring_soon(self):
        if self.warranty_expiry_date:
            delta = (self.warranty_expiry_date - timezone.now().date()).days
            return 0 <= delta <= 30
        return False

    # ── Age & depreciation helpers ──
    @property
    def age_years_months(self):
        """Human-readable age, e.g. '3 yrs 2 mo'."""
        if not self.purchase_date:
            return "—"
        today = timezone.now().date()
        months = (today.year - self.purchase_date.year) * 12 + (today.month - self.purchase_date.month)
        if today.day < self.purchase_date.day:
            months -= 1
        months = max(months, 0)
        years, rem_months = divmod(months, 12)
        parts = []
        if years:
            parts.append(f"{years} yr{'s' if years != 1 else ''}")
        parts.append(f"{rem_months} mo")
        return " ".join(parts)

    @property
    def age_years_float(self):
        if not self.purchase_date:
            return 0
        days = (timezone.now().date() - self.purchase_date).days
        return max(days / 365.25, 0)

    @property
    def life_progress_pct(self):
        """% of useful life elapsed, capped at 100, for the visual timeline bar."""
        life = self.useful_life_years or 5
        if life <= 0:
            return 100
        pct = (self.age_years_float / life) * 100
        return int(min(max(pct, 0), 100))

    @property
    def depreciated_value(self):
        """Straight-line depreciation: cost declines linearly to salvage value over useful_life_years."""
        if not self.purchase_cost:
            return None
        life = self.useful_life_years or 5
        salvage_pct = self.salvage_value_pct if self.salvage_value_pct is not None else 10
        salvage = float(self.purchase_cost) * (salvage_pct / 100.0)
        depreciable = float(self.purchase_cost) - salvage
        elapsed_fraction = min(self.age_years_float / life, 1.0) if life > 0 else 1.0
        current = float(self.purchase_cost) - (depreciable * elapsed_fraction)
        return round(max(current, salvage), 2)

    @property
    def value_lost(self):
        if self.purchase_cost is None or self.depreciated_value is None:
            return None
        return round(float(self.purchase_cost) - self.depreciated_value, 2)


class ScanLog(models.Model):
    """Records QR/manual scan history so the scanner page can show 'last scanned' assets."""
    asset       = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="scan_logs")
    scanned_by  = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    method      = models.CharField(max_length=10, choices=[("QR","QR Scan"),("MANUAL","Manual Entry")], default="QR")
    timestamp   = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-timestamp"]

    def __str__(self):
        return f"{self.asset.asset_id} scanned ({self.method}) at {self.timestamp:%d %b %H:%M}"


class AssetLog(models.Model):
    ACTION_CHOICES = [
        ("CREATED","Created"),("STATUS_CHANGE","Status Changed"),
        ("LOCATION_CHANGE","Location Changed"),("DEPARTMENT_TRANSFER","Department Transfer"),
        ("MAINTENANCE_SCHEDULED","Maintenance Scheduled"),
    ]
    asset        = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="logs")
    action       = models.CharField(max_length=30, choices=ACTION_CHOICES)
    remarks      = models.CharField(max_length=255, blank=True)
    performed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    timestamp    = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-timestamp"]

    def __str__(self):
        return f"{self.asset.asset_id} – {self.action}"


class TransferRequest(models.Model):
    STATUS_CHOICES = [("PENDING","Pending"),("APPROVED","Approved"),("REJECTED","Rejected")]
    asset           = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="transfer_requests")
    from_department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, related_name="outgoing_transfers")
    to_department   = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, related_name="incoming_transfers")
    requested_by    = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="my_transfer_requests")
    reason          = models.TextField()
    status          = models.CharField(max_length=10, choices=STATUS_CHOICES, default="PENDING")
    requested_at    = models.DateTimeField(auto_now_add=True)
    resolved_at     = models.DateTimeField(null=True, blank=True)
    resolved_by     = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="resolved_transfers")
    rejection_reason= models.TextField(blank=True)

    class Meta:
        ordering = ["-requested_at"]

    def __str__(self):
        return f"{self.asset.asset_id} → {self.to_department} ({self.status})"


class Consumable(models.Model):
    """Low-stock / consumables tracker for tools, spares, and other non-fixed-asset stock,
    kept separate from the main Asset register since consumables are tracked by quantity
    rather than as individually-identified, depreciable items."""
    UNIT_CHOICES = [("PCS","Pieces"),("BOX","Box"),("SET","Set"),("L","Litre"),("KG","Kilogram"),("M","Metre"),("ROLL","Roll")]

    name              = models.CharField(max_length=150)
    department        = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True, related_name="consumables")
    location          = models.CharField(max_length=150, blank=True)
    unit              = models.CharField(max_length=6, choices=UNIT_CHOICES, default="PCS")
    quantity_on_hand  = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    reorder_threshold = models.DecimalField(max_digits=10, decimal_places=2, default=5,
        help_text="An alert is raised on the dashboard once quantity on hand falls to or below this level.")
    unit_cost         = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    notes             = models.CharField(max_length=255, blank=True)
    created_at        = models.DateTimeField(auto_now_add=True)
    updated_at        = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.quantity_on_hand} {self.get_unit_display()})"

    @property
    def is_low_stock(self):
        return self.quantity_on_hand <= self.reorder_threshold


class Notification(models.Model):
    """A persisted, in-app notification queue — the 'inbox' equivalent of an email/SMS alert,
    without needing a real SMTP/SMS gateway. Generated periodically (see
    utils.generate_system_notifications) for overdue maintenance, expiring warranties, and
    low-stock consumables, and readable from the Notification Center page."""
    CATEGORY_CHOICES = [
        ("MAINTENANCE_OVERDUE","Maintenance Overdue"),("WARRANTY_EXPIRING","Warranty Expiring"),
        ("LOW_STOCK","Low Stock"),("SYSTEM","System"),
    ]
    recipient   = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, related_name="notifications",
        help_text="Null = broadcast to all Admin/Staff users.")
    category    = models.CharField(max_length=24, choices=CATEGORY_CHOICES, default="SYSTEM")
    title       = models.CharField(max_length=150)
    message     = models.CharField(max_length=300)
    asset       = models.ForeignKey(Asset, on_delete=models.CASCADE, null=True, blank=True, related_name="notifications")
    consumable  = models.ForeignKey(Consumable, on_delete=models.CASCADE, null=True, blank=True, related_name="notifications")
    is_read     = models.BooleanField(default=False)
    created_at  = models.DateTimeField(auto_now_add=True)

    # De-duplication key so the same overdue asset doesn't spawn a fresh notification every
    # time the generator runs; unique per (category, dedupe_key, day).
    dedupe_key  = models.CharField(max_length=64, blank=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"[{self.get_category_display()}] {self.title}"


class LoginOTP(models.Model):
    """Email-based one-time-password for second-factor login verification. Deliberately kept
    lightweight (no third-party OTP library) — a fixed-length numeric code with a short expiry,
    hashed at rest, sent via Django's email backend (console backend in development)."""
    user        = models.ForeignKey(User, on_delete=models.CASCADE, related_name="login_otps")
    code_hash   = models.CharField(max_length=64)
    created_at  = models.DateTimeField(auto_now_add=True)
    expires_at  = models.DateTimeField()
    is_used     = models.BooleanField(default=False)
    attempts    = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]

    @property
    def is_expired(self):
        return timezone.now() > self.expires_at
