from django.contrib import admin
from .models import Candidate, Interview, JobOpening, OfferLetter

admin.site.register(JobOpening)
admin.site.register(Candidate)
admin.site.register(Interview)
admin.site.register(OfferLetter)
