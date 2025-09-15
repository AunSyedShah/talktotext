from django.contrib import admin
from .models import Meeting, ProcessingLog


@admin.register(Meeting)
class MeetingAdmin(admin.ModelAdmin):
    list_display = ['title', 'filename', 'status', 'original_language', 'created_at', 'progress_percentage']
    list_filter = ['status', 'original_language', 'created_at']
    search_fields = ['title', 'filename']
    readonly_fields = ['id', 'created_at', 'updated_at', 'processing_started_at', 'processing_completed_at']
    
    fieldsets = [
        ('Meeting Information', {
            'fields': ('id', 'title', 'filename', 'original_language', 'audio_file')
        }),
        ('Processing Status', {
            'fields': ('status', 'progress_percentage', 'error_message')
        }),
        ('Transcription Results', {
            'fields': ('raw_transcript', 'translated_transcript', 'optimized_transcript'),
            'classes': ('collapse',)
        }),
        ('AI Generated Content', {
            'fields': ('meeting_notes', 'executive_summary', 'key_points', 'action_items', 'decisions', 'sentiment_analysis'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at', 'processing_started_at', 'processing_completed_at'),
            'classes': ('collapse',)
        }),
    ]


@admin.register(ProcessingLog)
class ProcessingLogAdmin(admin.ModelAdmin):
    list_display = ['meeting', 'step', 'message_preview', 'timestamp', 'is_error']
    list_filter = ['step', 'is_error', 'timestamp']
    search_fields = ['meeting__title', 'meeting__filename', 'message']
    readonly_fields = ['timestamp']
    
    def message_preview(self, obj):
        return obj.message[:50] + '...' if len(obj.message) > 50 else obj.message
    message_preview.short_description = 'Message Preview'
