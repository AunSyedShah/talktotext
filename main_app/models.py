from django.db import models
from django.utils import timezone
import uuid

class Meeting(models.Model):
    LANGUAGE_CHOICES = [
        ('auto', 'Auto Detect'),
        ('en', 'English'),
        ('es', 'Spanish'),
        ('fr', 'French'),
        ('de', 'German'),
        ('zh', 'Chinese'),
        ('ja', 'Japanese'),
        ('ko', 'Korean'),
        ('ar', 'Arabic'),
        ('hi', 'Hindi'),
        ('pt', 'Portuguese'),
        ('ru', 'Russian'),
        ('it', 'Italian'),
        ('nl', 'Dutch'),
    ]
    
    STATUS_CHOICES = [
        ('uploaded', 'Uploaded'),
        ('transcribing', 'Transcribing'),
        ('translating', 'Translating'),
        ('optimizing', 'Optimizing'),
        ('generating', 'Generating Notes'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=255, blank=True, null=True)
    filename = models.CharField(max_length=255)
    original_language = models.CharField(max_length=10, choices=LANGUAGE_CHOICES, default='auto')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='uploaded')
    progress_percentage = models.IntegerField(default=0)
    
    # File fields
    audio_file = models.FileField(upload_to='meetings/audio/', null=True, blank=True)
    
    # Processing results
    raw_transcript = models.TextField(blank=True, null=True)
    translated_transcript = models.TextField(blank=True, null=True)
    optimized_transcript = models.TextField(blank=True, null=True)
    
    # Final output
    meeting_notes = models.TextField(blank=True, null=True)
    executive_summary = models.TextField(blank=True, null=True)
    key_points = models.TextField(blank=True, null=True)
    action_items = models.TextField(blank=True, null=True)
    decisions = models.TextField(blank=True, null=True)
    sentiment_analysis = models.TextField(blank=True, null=True)
    
    # Metadata
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    processing_started_at = models.DateTimeField(null=True, blank=True)
    processing_completed_at = models.DateTimeField(null=True, blank=True)
    
    # Error handling
    error_message = models.TextField(blank=True, null=True)
    
    class Meta:
        ordering = ['-created_at']
        
    def __str__(self):
        return f"{self.title or self.filename} - {self.get_status_display()}"
    
    @property
    def duration_formatted(self):
        if self.processing_started_at and self.processing_completed_at:
            duration = self.processing_completed_at - self.processing_started_at
            minutes, seconds = divmod(duration.total_seconds(), 60)
            return f"{int(minutes)}m {int(seconds)}s"
        return "N/A"
    
    @property
    def is_completed(self):
        return self.status == 'completed'
    
    @property
    def has_error(self):
        return self.status == 'failed'


class ProcessingLog(models.Model):
    meeting = models.ForeignKey(Meeting, on_delete=models.CASCADE, related_name='logs')
    step = models.CharField(max_length=50)
    message = models.TextField()
    timestamp = models.DateTimeField(default=timezone.now)
    is_error = models.BooleanField(default=False)
    
    class Meta:
        ordering = ['timestamp']
        
    def __str__(self):
        return f"{self.meeting.filename} - {self.step}: {self.message[:50]}"
