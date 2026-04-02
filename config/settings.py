import os
from pathlib import Path
from datetime import timedelta
from dotenv import load_dotenv  # Add this import

# Load environment variables from .env file
load_dotenv()  # Add this line

BASE_DIR = Path(__file__).resolve().parent.parent

# ─── Django Core ──────────────────────────────────────
SECRET_KEY = os.getenv("SECRET_KEY")
DEBUG = os.getenv("DEBUG", "False") == "True"
ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "*").split(",")

DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "rest_framework_simplejwt",
    "corsheaders",
]

LOCAL_APPS = [
    "apps.authentication",
    "apps.organizations",
    "apps.items",
    "apps.audit_logs",
    "apps.chatbot",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# ─── Database ─────────────────────────────────────────
# DATABASES = {
#     "default": {
#         "ENGINE": "django.db.backends.postgresql",
#         "NAME":     os.getenv("POSTGRES_DB"),
#         "USER":     os.getenv("POSTGRES_USER"),
#         "PASSWORD": os.getenv("POSTGRES_PASSWORD"),
#         "HOST":     os.getenv("POSTGRES_HOST"),
#         "PORT":     os.getenv("POSTGRES_PORT", "5432"),
#     }
# }
DATABASES = {
    "default": {
        "ENGINE":           "django.db.backends.postgresql",
        "NAME":             os.getenv("POSTGRES_DB"),
        "USER":             os.getenv("POSTGRES_USER"),
        "PASSWORD":         os.getenv("POSTGRES_PASSWORD"),
        "HOST":             os.getenv("POSTGRES_HOST"),
        "PORT":             os.getenv("POSTGRES_PORT", "5432"),
        # ── Required Django internal keys ─────────────────────────────
        "ATOMIC_REQUESTS":  False,
        "AUTOCOMMIT":       True,
        "CONN_MAX_AGE":     0,
        "CONN_HEALTH_CHECKS": False,
        "OPTIONS":          {},
        "TIME_ZONE":        None,
        "TEST": {
            "CHARSET":      None,
            "COLLATION":    None,
            "MIGRATE":      True,
            "MIRROR":       None,
            "NAME":         None,
            "ATOMIC_REQUESTS": False,
        },
    }
}

# ─── Custom User Model ────────────────────────────────
AUTH_USER_MODEL = "authentication.User"

# ─── Password Validators ──────────────────────────────
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ─── DRF ──────────────────────────────────────────────
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.LimitOffsetPagination",
    "PAGE_SIZE": 20,
}

# ─── JWT ──────────────────────────────────────────────
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME":  timedelta(hours=24),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS":  True,
    "ALGORITHM":              "HS256",
    "SIGNING_KEY":            os.getenv("SECRET_KEY"),
    "AUTH_HEADER_TYPES":      ("Bearer",),
    "USER_ID_FIELD":          "id",
    "USER_ID_CLAIM":          "user_id",
}

# ─── CORS ─────────────────────────────────────────────
CORS_ALLOW_ALL_ORIGINS = DEBUG

# ─── AI Chatbot ───────────────────────────────────────
OPENAI_API_KEY  = os.getenv("OPENAI_API_KEY", "")
GEMINI_API_KEY  = os.getenv("GEMINI_API_KEY", "")
AI_PROVIDER     = os.getenv("AI_PROVIDER", "openai")
# # Add these lines for model configuration
# GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5-pro")  # or "gemini-pro"
# OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5-pro")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")
AI_TEMPERATURE = float(os.getenv("AI_TEMPERATURE", "0.7"))
AI_MAX_TOKENS = int(os.getenv("AI_MAX_TOKENS", "1000"))
# ─── Static Files ─────────────────────────────────────
STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# Test settings - only used when running tests
import sys
if 'pytest' in sys.argv[0] or 'test' in sys.argv:
    print("Running in test mode - overriding database settings")
    
    # Use environment variables for test database
    # These will be set by testcontainers
    DATABASES['default']['HOST'] = os.environ.get('TEST_DB_HOST', 'localhost')
    DATABASES['default']['PORT'] = os.environ.get('TEST_DB_PORT', '5432')
    DATABASES['default']['NAME'] = os.environ.get('TEST_DB_NAME', 'test_db')
    DATABASES['default']['USER'] = os.environ.get('TEST_DB_USER', 'test_user')
    DATABASES['default']['PASSWORD'] = os.environ.get('TEST_DB_PASSWORD', 'test_password')
    DATABASES['default']['ATOMIC_REQUESTS'] = False
    print(f"ATOMIC_REQUESTS in test settings: {DATABASES['default']['ATOMIC_REQUESTS']}")
    
    # Use in-memory email backend for tests
    EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
    
    # Disable password hashing for faster tests
    PASSWORD_HASHERS = [
        'django.contrib.auth.hashers.MD5PasswordHasher',
    ]

    # Remove AtomicRequestsMiddleware for async tests
    MIDDLEWARE = [mw for mw in MIDDLEWARE if mw != 'django.db.transaction.AtomicRequestsMiddleware']