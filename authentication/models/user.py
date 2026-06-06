from django.db import models
from django.contrib.auth.models import AbstractUser
from authentication.logics.usermanager import UserManager


USER_ROLE_CHOICES = (
    (1, "Superadmin"),
    (2, "Admin"),
    (3, "Accountant"),
    (4, "Teacher"),
    (5, "Student"),
)


class User(AbstractUser):
    username = None
    email = models.EmailField(unique=True, blank=True, null=True)
    phone = models.CharField(max_length=20, blank=True, null=True)
    role = models.IntegerField(choices=USER_ROLE_CHOICES, default=1)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        db_table = "user"
        verbose_name = "User"
        verbose_name_plural = "Users"

    def __str__(self):
        if self.first_name or self.last_name:
            return f"{self.first_name} {self.last_name}".strip()
        return self.email or str(self.id)