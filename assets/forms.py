from django import forms
from django.contrib.auth.models import User
from .models import Asset, AssetLog, Consumable, Department, EmployeeProfile, TransferRequest


class EmployeeLoginForm(forms.Form):
    employee_id = forms.CharField(
        widget=forms.TextInput(attrs={
            "class": "form-control dark-input", "placeholder": "e.g. RSP-EMP-001",
            "autofocus": True, "autocomplete": "username", "list": "employee-suggestions",
        }),
        label="Employee ID",
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={"class": "form-control dark-input", "placeholder": "your.email@example.com", "autocomplete": "email"}),
        label="Email Address",
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={"class": "form-control dark-input", "placeholder": "••••••••", "autocomplete": "current-password"}),
        label="Password",
    )
    remember_me = forms.BooleanField(
        required=False,
        label="Keep me signed in on this device",
        help_text="Stay signed in for up to 100 days. Leave unchecked on shared computers.",
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )


class EmployeeRegistrationForm(forms.Form):
    """Create a new employee account. The person signs in themselves once it's saved."""
    first_name = forms.CharField(max_length=150, widget=forms.TextInput(attrs={"class": "form-control dark-input", "placeholder": "First name"}))
    last_name  = forms.CharField(max_length=150, required=False, widget=forms.TextInput(attrs={"class": "form-control dark-input", "placeholder": "Last name"}))
    employee_id = forms.CharField(max_length=20, widget=forms.TextInput(attrs={"class": "form-control dark-input", "placeholder": "e.g. RSP-EMP-045"}))
    email      = forms.EmailField(widget=forms.EmailInput(attrs={"class": "form-control dark-input", "placeholder": "your.email@example.com"}))
    department = forms.ModelChoiceField(queryset=Department.objects.all(), required=False,
        widget=forms.Select(attrs={"class": "form-select dark-input"}))
    phone      = forms.CharField(max_length=15, required=False, widget=forms.TextInput(attrs={"class": "form-control dark-input", "placeholder": "+91-XXXXXXXXXX"}))
    profile_photo = forms.ImageField(required=False, widget=forms.ClearableFileInput(attrs={"class": "form-control dark-input"}))
    password1  = forms.CharField(widget=forms.PasswordInput(attrs={"class": "form-control dark-input", "placeholder": "Create password"}), label="Password")
    password2  = forms.CharField(widget=forms.PasswordInput(attrs={"class": "form-control dark-input", "placeholder": "Confirm password"}), label="Confirm Password")

    def clean_employee_id(self):
        eid = self.cleaned_data["employee_id"].strip()
        if EmployeeProfile.objects.filter(employee_id__iexact=eid).exists():
            raise forms.ValidationError("That Employee ID is already in use. Check your ID or ask your coordinator.")
        return eid

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("There's already an account with this email. Try signing in instead.")
        return email

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Those passwords don't match. Please enter the same password in both boxes.")
        if p1 and len(p1) < 8:
            self.add_error("password1", "Choose a password with at least 8 characters.")
        return cleaned


class BulkAssetUploadForm(forms.Form):
    """CSV or XLSX upload for registering many assets at once (hard ceiling enforced in the view)."""
    file = forms.FileField(
        widget=forms.ClearableFileInput(attrs={"class": "form-control", "accept": ".csv,.xlsx,.xls"}),
        help_text="Choose a CSV or Excel (.xlsx) file with columns: name, category, department, location, "
                   "purchase_date, purchase_cost, useful_life_years, warranty_expiry_date, status. Up to 5,000 rows at a time.",
    )
    default_department = forms.ModelChoiceField(
        queryset=Department.objects.all(), required=False,
        help_text="Used for any row that doesn't specify a department.",
        widget=forms.Select(attrs={"class": "form-select"}),
    )


class ManualScanForm(forms.Form):
    """Fallback for the QR scanner page when the camera is unavailable or a code won't scan."""
    asset_id = forms.CharField(
        max_length=20,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Type Asset ID, e.g. RSP-2C32A0F1", "autofocus": True}),
        label="Asset ID",
    )


class AssetForm(forms.ModelForm):
    class Meta:
        model  = Asset
        fields = ["name","category","department","purchase_date","location","status",
                  "purchase_cost","useful_life_years","salvage_value_pct","warranty_expiry_date",
                  "next_maintenance_date","maintenance_notes"]
        widgets = {
            "name":                 forms.TextInput(attrs={"class":"form-control","placeholder":"e.g. Dell Latitude Laptop"}),
            "category":             forms.Select(attrs={"class":"form-select"}),
            "department":           forms.Select(attrs={"class":"form-select"}),
            "purchase_date":        forms.DateInput(attrs={"class":"form-control","type":"date"}),
            "location":             forms.TextInput(attrs={"class":"form-control","placeholder":"e.g. Room 204, IT Block"}),
            "status":               forms.Select(attrs={"class":"form-select"}),
            "purchase_cost":        forms.NumberInput(attrs={"class":"form-control","placeholder":"e.g. 45000.00","step":"0.01"}),
            "useful_life_years":    forms.NumberInput(attrs={"class":"form-control","placeholder":"e.g. 5"}),
            "salvage_value_pct":    forms.NumberInput(attrs={"class":"form-control","placeholder":"e.g. 10"}),
            "warranty_expiry_date": forms.DateInput(attrs={"class":"form-control","type":"date"}),
            "next_maintenance_date":forms.DateInput(attrs={"class":"form-control","type":"date"}),
            "maintenance_notes":    forms.Textarea(attrs={"class":"form-control","rows":2,"placeholder":"Anything the next person should know? (optional)"}),
        }

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        qs = Asset.objects.filter(name__iexact=name)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("An active asset with this name already exists. Add a distinguishing detail (e.g. room or serial).")
        return name


class AssetStatusUpdateForm(forms.ModelForm):
    remarks = forms.CharField(
        required=False,
        label="Note for the history log",
        widget=forms.TextInput(attrs={"class":"form-control","placeholder":"e.g. Serviced by the IT team (optional)"}),
    )
    class Meta:
        model  = Asset
        fields = ["status","location","department","next_maintenance_date","warranty_expiry_date",
                  "purchase_cost","useful_life_years","salvage_value_pct","maintenance_notes","remarks"]
        widgets = {
            "status":               forms.Select(attrs={"class":"form-select"}),
            "location":             forms.TextInput(attrs={"class":"form-control"}),
            "department":           forms.Select(attrs={"class":"form-select"}),
            "next_maintenance_date":forms.DateInput(attrs={"class":"form-control","type":"date"}),
            "warranty_expiry_date": forms.DateInput(attrs={"class":"form-control","type":"date"}),
            "purchase_cost":        forms.NumberInput(attrs={"class":"form-control","step":"0.01"}),
            "useful_life_years":    forms.NumberInput(attrs={"class":"form-control"}),
            "salvage_value_pct":    forms.NumberInput(attrs={"class":"form-control"}),
            "maintenance_notes":    forms.Textarea(attrs={"class":"form-control","rows":2}),
        }


class TransferRequestForm(forms.ModelForm):
    class Meta:
        model  = TransferRequest
        fields = ["to_department","reason"]
        widgets = {
            "to_department": forms.Select(attrs={"class":"form-select"}),
            "reason":        forms.Textarea(attrs={"class":"form-control","rows":3,"placeholder":"Why is this item moving? (helps the receiving team)"}),
        }


class EmployeeProfileForm(forms.ModelForm):
    first_name = forms.CharField(widget=forms.TextInput(attrs={"class":"form-control"}), required=False)
    last_name  = forms.CharField(widget=forms.TextInput(attrs={"class":"form-control"}), required=False)
    email      = forms.EmailField(widget=forms.EmailInput(attrs={"class":"form-control"}))
    class Meta:
        model  = EmployeeProfile
        fields = ["phone","department","profile_photo"]
        widgets = {
            "phone":         forms.TextInput(attrs={"class":"form-control","placeholder":"+91-XXXXXXXXXX"}),
            "department":    forms.Select(attrs={"class":"form-select"}),
            "profile_photo": forms.ClearableFileInput(attrs={"class":"form-control"}),
        }


class ConsumableForm(forms.ModelForm):
    class Meta:
        model  = Consumable
        fields = ["name","department","location","unit","quantity_on_hand","reorder_threshold","unit_cost","notes"]
        widgets = {
            "name":              forms.TextInput(attrs={"class":"form-control","placeholder":"e.g. Welding Rods (4mm)"}),
            "department":        forms.Select(attrs={"class":"form-select"}),
            "location":          forms.TextInput(attrs={"class":"form-control","placeholder":"e.g. Store Room 4"}),
            "unit":              forms.Select(attrs={"class":"form-select"}),
            "quantity_on_hand":  forms.NumberInput(attrs={"class":"form-control","step":"0.01"}),
            "reorder_threshold": forms.NumberInput(attrs={"class":"form-control","step":"0.01"}),
            "unit_cost":         forms.NumberInput(attrs={"class":"form-control","step":"0.01"}),
            "notes":             forms.TextInput(attrs={"class":"form-control","placeholder":"Optional"}),
        }


class OTPVerifyForm(forms.Form):
    code = forms.CharField(
        max_length=6, min_length=6,
        widget=forms.TextInput(attrs={
            "class":"dark-input otp-input", "placeholder":"••••••", "autocomplete":"one-time-code",
            "inputmode":"numeric", "pattern":"[0-9]*", "autofocus": True,
        }),
        label="6-digit code",
    )
