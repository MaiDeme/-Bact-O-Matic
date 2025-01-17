from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser, Annotation, Gene, Protein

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

class AnnotationAdmin(admin.ModelAdmin):
    model = Annotation
    list_display = ('gene_protein','annotator', 'status')
    list_filter = ('annotator', 'status')


admin.site.register(CustomUser, CustomUserAdmin)
admin.site.register(Annotation, AnnotationAdmin)

admin.site.register(Gene)
admin.site.register(Protein)