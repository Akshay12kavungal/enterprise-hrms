from django.contrib import admin
from .models import OnboardingChecklist, OnboardingTask

admin.site.register(OnboardingChecklist)
admin.site.register(OnboardingTask)
