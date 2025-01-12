from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser, AnnotationGenome

class CustomUserAdmin(UserAdmin):
    model = CustomUser
    list_display = ('email', 'role', 'is_active')
    list_filter = ('email', 'role', 'is_active',)
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        (None, {'fields': ('first_name', 'last_name', 'phone_number')}),
        ('Permissions', {'fields': ('role', 'is_active')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'password1', 'password2', 'role', 'is_active')}
        ),
    )
    search_fields = ('email',)
    ordering = ('email',)

class AnnotationGenomeAdmin(admin.ModelAdmin):
    model = AnnotationGenome
    list_display = ('annotation_text', 'annotator', 'is_validated')
    list_filter = ('annotation_text', 'annotator', 'is_validated')



admin.site.register(CustomUser, CustomUserAdmin)
admin.site.register(AnnotationGenome, AnnotationGenomeAdmin)