

# Register your models here.

from django.contrib import admin
from .models import Task, PasswordOTP

admin.site.register(Task)
admin.site.register(PasswordOTP)
