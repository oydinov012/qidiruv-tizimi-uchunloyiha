"""PDF yuklash formasi va fayllarni tekshirish."""
from django import forms
from django.conf import settings


class MultipleFileInput(forms.ClearableFileInput):
    """Bir vaqtning o'zida bir nechta fayl tanlash imkonini beruvchi input."""

    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    """Bir nechta faylni qabul qilib, har birini alohida tekshiradigan maydon."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"accept": "application/pdf,.pdf"}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_clean = super().clean
        if isinstance(data, (list, tuple)):
            return [single_clean(d, initial) for d in data]
        return [single_clean(data, initial)]


class UploadForm(forms.Form):
    files = MultipleFileField(label="PDF fayllar")

    def clean_files(self):
        files = self.cleaned_data["files"]
        max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
        for f in files:
            if not f.name.lower().endswith(".pdf"):
                raise forms.ValidationError(f"«{f.name}» PDF fayl emas.")
            if f.size > max_bytes:
                raise forms.ValidationError(
                    f"«{f.name}» juda katta (chegara {settings.MAX_UPLOAD_MB} MB)."
                )
            # Kengaytma aldamchi bo'lishi mumkin: haqiqiy PDF "%PDF" bilan boshlanadi.
            head = f.read(5)
            f.seek(0)
            if not head.startswith(b"%PDF"):
                raise forms.ValidationError(f"«{f.name}» buzilgan yoki PDF emas.")
        return files
