
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models


class UserManager(BaseUserManager):
    """
    Custom manager so we can create users with email instead of username.
    Django calls create_user() and create_superuser() internally.
    """

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required")
        email = self.normalize_email(email)   # lowercases the domain part
        user = self.model(email=email, **extra_fields)
        user.set_password(password)           
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """
    Custom User model.

    AbstractBaseUser gives us:
      - password field (hashed automatically via set_password())
      - last_login field
      - is_active field

    PermissionsMixin gives us:
      - is_superuser
      - groups / permissions (needed for Django admin)
    """
    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=255)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)   # required for Django admin access

    created_at = models.DateTimeField(auto_now_add=True)

    # Tell Django to use EMAIL as the login identifier
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]   # asked when running createsuperuser

    objects = UserManager()

    class Meta:
        db_table = "users"

    def __str__(self):
        return self.email