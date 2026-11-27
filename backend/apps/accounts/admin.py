from django.contrib import admin
from .models import Permission, Role, User, UserRole

admin.site.register(User)
admin.site.register(Role)
admin.site.register(Permission)
admin.site.register(UserRole)
