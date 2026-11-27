from django.contrib import admin
from .models import Goal, PerformanceCycle, PerformanceImprovementPlan, PerformanceReview

admin.site.register(PerformanceCycle)
admin.site.register(Goal)
admin.site.register(PerformanceReview)
admin.site.register(PerformanceImprovementPlan)
