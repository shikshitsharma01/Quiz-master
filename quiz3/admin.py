from django.contrib import admin
from .models import Category, Question, Choice, Result

class ChoiceInline(admin.TabularInline):
    model = Choice
    extra = 3

@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('id', 'short_text', 'category', 'time_limit', 'created_at')
    list_filter = ('category',)
    inlines = [ChoiceInline]

    def short_text(self, obj):
        return obj.text[:60]
    short_text.short_description = 'Question'

admin.site.register(Category)
admin.site.register(Result)
