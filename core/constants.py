"""Fixed choice constants shared across apps.

Centralizing these avoids free-text strings (e.g. ActivityLog.action) that
could drift or contain typos. Other apps import these constants rather than
hardcoding string literals.
"""

# --- ActivityLog actions -----------------------------------------------
ACTION_CREATE = "create"
ACTION_UPDATE = "update"
ACTION_DELETE = "delete"
ACTION_VERIFY = "verify"
ACTION_REJECT = "reject"
ACTION_LOGIN = "login"
ACTION_LOGOUT = "logout"
ACTION_EXPORT = "export"

ACTION_CHOICES = [
    (ACTION_CREATE, "Create"),
    (ACTION_UPDATE, "Update"),
    (ACTION_DELETE, "Delete"),
    (ACTION_VERIFY, "Verify"),
    (ACTION_REJECT, "Reject"),
    (ACTION_LOGIN, "Login"),
    (ACTION_LOGOUT, "Logout"),
    (ACTION_EXPORT, "Export"),
]

# --- Notification types --------------------------------------------------
NOTIF_VERIFIED = "verified"
NOTIF_REJECTED = "rejected"
NOTIF_GENERAL = "general"

NOTIFICATION_TYPE_CHOICES = [
    (NOTIF_VERIFIED, "Verified"),
    (NOTIF_REJECTED, "Rejected"),
    (NOTIF_GENERAL, "General"),
]

# --- Achievement status --------------------------------------------------
STATUS_PENDING = "menunggu"
STATUS_VERIFIED = "terverifikasi"
STATUS_REJECTED = "ditolak"

ACHIEVEMENT_STATUS_CHOICES = [
    (STATUS_PENDING, "Menunggu"),
    (STATUS_VERIFIED, "Terverifikasi"),
    (STATUS_REJECTED, "Ditolak"),
]

# --- Achievement category -------------------------------------------------
CATEGORY_AKADEMIK = "akademik"
CATEGORY_NONAKADEMIK = "nonakademik"
CATEGORY_PENELITIAN = "penelitian"
CATEGORY_KOMPETISI = "kompetisi"
CATEGORY_ORGANISASI = "organisasi"
CATEGORY_PELATIHAN = "pelatihan"
CATEGORY_PENGABDIAN = "pengabdian"

ACHIEVEMENT_CATEGORY_CHOICES = [
    (CATEGORY_AKADEMIK, "Akademik"),
    (CATEGORY_NONAKADEMIK, "Non-Akademik"),
    (CATEGORY_PENELITIAN, "Penelitian"),
    (CATEGORY_KOMPETISI, "Kompetisi"),
    (CATEGORY_ORGANISASI, "Organisasi"),
    (CATEGORY_PELATIHAN, "Pelatihan"),
    (CATEGORY_PENGABDIAN, "Pengabdian Masyarakat"),
]

# --- Achievement level -----------------------------------------------------
LEVEL_KAMPUS = "kampus"
LEVEL_KOTA = "kota"
LEVEL_PROVINSI = "provinsi"
LEVEL_NASIONAL = "nasional"
LEVEL_INTERNASIONAL = "internasional"

ACHIEVEMENT_LEVEL_CHOICES = [
    (LEVEL_KAMPUS, "Kampus"),
    (LEVEL_KOTA, "Kota"),
    (LEVEL_PROVINSI, "Provinsi"),
    (LEVEL_NASIONAL, "Nasional"),
    (LEVEL_INTERNASIONAL, "Internasional"),
]

# --- Program studi (FST) ---------------------------------------------------
PRODI_CHOICES = [
    ("teknik_informatika", "Teknik Informatika"),
    ("sistem_informasi", "Sistem Informasi"),
    ("matematika", "Matematika"),
    ("fisika", "Fisika"),
    ("kimia", "Kimia"),
    ("biologi", "Biologi"),
    ("agribisnis", "Agribisnis"),
    ("teknik_pertambangan", "Teknik Pertambangan"),
]

# --- Training type ----------------------------------------------------------
TRAINING_PELATIHAN = "pelatihan"
TRAINING_SEMINAR = "seminar"

TRAINING_TYPE_CHOICES = [
    (TRAINING_PELATIHAN, "Pelatihan"),
    (TRAINING_SEMINAR, "Seminar"),
]

# --- Languages ---------------------------------------------------------
LANGUAGE_ID = "id"
LANGUAGE_EN = "en"
SUPPORTED_LANGUAGES = [LANGUAGE_ID, LANGUAGE_EN]
