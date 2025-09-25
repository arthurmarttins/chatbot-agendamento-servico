from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import Client, User, Business, Service, ServiceVariant, Appointment, Transaction, WorkingHours

@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ('name', 'phone_number')

@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'role', 'is_staff', 'is_superuser')
    list_filter = ('role', 'is_staff', 'is_superuser')
    search_fields = ('name', 'email')
    ordering = ('name',)

    # Campos do formulário de criação de usuário
    add_fieldsets = (
        (None, {'fields': ('name', 'email', 'password', 'role', 'is_staff', 'is_superuser', 'is_active')}),
    )

    # Campos do formulário de edição de usuário
    fieldsets = (
        (None, {'fields': ('name', 'email', 'password')}), # Campo 'password' adicionado aqui
        ('Permissões', {'fields': ('role', 'is_staff', 'is_superuser', 'is_active')}),
        ('Datas Importantes', {'fields': ('last_login', 'date_joined')}),
    )

    def save_model(self, request, obj, form, change):
        if 'password' in form.changed_data:
            obj.set_password(form.cleaned_data['password'])
        super().save_model(request, obj, form, change)


@admin.register(Business)
class BusinessAdmin(admin.ModelAdmin):
    list_display = ('name', 'owner')

@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ('name', 'business')

@admin.register(ServiceVariant)
class ServiceVariantAdmin(admin.ModelAdmin):
    list_display = ('name', 'service', 'price', 'duration_minutes')

@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ('client', 'service_variant', 'start_time', 'status')
    list_filter = ('status', 'start_time')

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if not request.user.is_superuser:
            return queryset.filter(provider_user=request.user)
        return queryset

@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ('type', 'amount', 'transaction_date', 'business')
    list_filter = ('type', 'transaction_date')

@admin.register(WorkingHours)
class WorkingHoursAdmin(admin.ModelAdmin):
    list_display = ('provider', 'date', 'start_time', 'end_time')
    list_filter = ('provider', 'date')