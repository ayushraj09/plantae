from datetime import timedelta

from django.contrib import admin
from django.core.cache import cache
from django.utils import timezone
from .models import Account, UserProfile, Visitor
from agent.models import ChatMessage
from django.contrib.auth.admin import UserAdmin
from django.utils.html import format_html

# Admin action to reset chat limits
@admin.action(description="Reset chat message limit for selected users")
def reset_chat_limit(modeladmin, request, queryset):
    for user in queryset:
        cache.delete(f"chat_limit_user_{user.id}")
        cache.delete(f"chat_blocked_{user.id}")
        # Optionally clear old messages to avoid confusion
        ChatMessage.objects.filter(user=user).delete()
    modeladmin.message_user(request, "Chat limits reset for selected users.")

class AccountAdmin(admin.ModelAdmin):
    list_display = ('email', 'first_name', 'last_name', 'created', 'is_active')
    list_display_links = ('email', 'first_name', 'last_name')
    readonly_fields = ('last_login', 'date_joined')
    ordering = ('-date_joined',)
    list_filter = ('is_active', 'date_joined')
    actions = [reset_chat_limit]
    fieldsets = (
        (None, {'fields': ('email', 'first_name', 'last_name', 'password', 'date_joined')}),
    )

    @admin.display(description='Account created', ordering='date_joined')
    def created(self, account):
        return account.date_joined

class UserProfileAdmin(admin.ModelAdmin):
    def thumbnail(self, object):
        return format_html('<img src="{}" width="30" style="border-radius:50%;">'.format(object.profile_picture.url))
    thumbnail.short_description = 'Profile Picture'
    list_display = ('thumbnail', 'user', 'city', 'state', 'country')

ONLINE_WINDOW = timedelta(minutes=5)

class OnlineFilter(admin.SimpleListFilter):
    title = 'online now'
    parameter_name = 'online'

    def lookups(self, request, model_admin):
        return [('yes', 'Yes (last 5 minutes)'), ('no', 'No')]

    def queryset(self, request, queryset):
        cutoff = timezone.now() - ONLINE_WINDOW
        if self.value() == 'yes':
            return queryset.filter(last_seen__gte=cutoff)
        if self.value() == 'no':
            return queryset.filter(last_seen__lt=cutoff)
        return queryset

class VisitorAdmin(admin.ModelAdmin):
    list_display = ('ip_address', 'online', 'user', 'last_seen', 'first_seen', 'requests', 'last_path', 'user_agent')
    list_filter = (OnlineFilter, 'last_seen')
    list_select_related = ('user',)
    search_fields = ('ip_address', 'user__email', 'user_agent')
    ordering = ('-last_seen',)

    @admin.display(description='Online now', boolean=True)
    def online(self, visitor):
        return visitor.last_seen >= timezone.now() - ONLINE_WINDOW

    # Recorded automatically, so read-only here
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

admin.site.register(Visitor, VisitorAdmin)
admin.site.register(Account, AccountAdmin)
admin.site.register(UserProfile, UserProfileAdmin)
