from django.contrib import admin
from .models import ExitChecklistItem, ExitInterview, FullAndFinalSettlement, Resignation

admin.site.register(Resignation)
admin.site.register(ExitChecklistItem)
admin.site.register(ExitInterview)
admin.site.register(FullAndFinalSettlement)
