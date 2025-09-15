from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse, HttpResponse
from django.contrib import messages
from django.core.paginator import Paginator
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.db import models
import json
import uuid
import threading
import logging
from .models import Meeting, ProcessingLog
from .services import MeetingProcessorService, AIServiceError, DocumentExportService

logger = logging.getLogger(__name__)


def home_view(request):
    """Main dashboard view"""
    recent_meetings = Meeting.objects.all()[:5]
    total_meetings = Meeting.objects.count()
    completed_meetings = Meeting.objects.filter(status='completed').count()
    processing_meetings = Meeting.objects.filter(
        status__in=['transcribing', 'translating', 'optimizing', 'generating']
    ).count()
    
    context = {
        'recent_meetings': recent_meetings,
        'total_meetings': total_meetings,
        'completed_meetings': completed_meetings,
        'processing_meetings': processing_meetings,
        'success_rate': (completed_meetings / total_meetings * 100) if total_meetings > 0 else 0,
    }
    return render(request, 'main_app/dashboard.html', context)


def upload_view(request):
    """Audio upload page"""
    recent_meetings = Meeting.objects.all()[:4]  # Show 4 recent meetings on upload page
    
    if request.method == 'POST':
        # Handle file upload
        title = request.POST.get('title', '')
        language = request.POST.get('language', 'auto')
        audio_file = request.FILES.get('audio_file')
        auto_start = request.POST.get('auto_start') == 'on'  # Check if auto-start is enabled
        
        if not audio_file:
            messages.error(request, 'Please select an audio file to upload.')
            return render(request, 'main_app/upload.html')
        
        # Validate file type
        allowed_extensions = ['.mp3', '.wav', '.mp4', '.m4a', '.ogg']
        file_ext = audio_file.name.lower().split('.')[-1]
        if f'.{file_ext}' not in allowed_extensions:
            messages.error(request, 'Unsupported file format. Please upload MP3, WAV, MP4, M4A, or OGG files.')
            return render(request, 'main_app/upload.html')
        
        # Create meeting record
        meeting = Meeting.objects.create(
            title=title or audio_file.name,
            filename=audio_file.name,
            original_language=language,
            audio_file=audio_file,
            status='uploaded'
        )
        
        # Log the upload
        ProcessingLog.objects.create(
            meeting=meeting,
            step='upload',
            message=f'File "{audio_file.name}" uploaded successfully'
        )
        
        # Auto-start processing if enabled
        if auto_start:
            try:
                def process_meeting_background():
                    processor = MeetingProcessorService()
                    processor.process_meeting(str(meeting.id))
                
                # Start processing in background thread
                processing_thread = threading.Thread(target=process_meeting_background)
                processing_thread.daemon = True
                processing_thread.start()
                
                messages.success(request, f'File uploaded and processing started automatically! Meeting ID: {meeting.id}')
            except Exception as e:
                logger.error(f"Failed to auto-start processing: {str(e)}")
                messages.warning(request, f'File uploaded successfully, but auto-processing failed. You can start processing manually.')
        else:
            messages.success(request, f'File uploaded successfully! Meeting ID: {meeting.id}')
        
        return redirect('meeting_detail', meeting_id=meeting.id)
    
    context = {'recent_meetings': recent_meetings}
    return render(request, 'main_app/upload.html', context)


def meeting_detail_view(request, meeting_id):
    """View individual meeting details and notes"""
    meeting = get_object_or_404(Meeting, id=meeting_id)
    logs = meeting.logs.all()
    
    context = {
        'meeting': meeting,
        'logs': logs,
        'progress_steps': [
            ('uploaded', 'File Uploaded'),
            ('transcribing', 'Speech to Text'),
            ('translating', 'Translation'),
            ('optimizing', 'Text Optimization'),
            ('generating', 'Generating Notes'),
            ('completed', 'Completed'),
        ]
    }
    return render(request, 'main_app/meeting_detail.html', context)


def meeting_history_view(request):
    """List all meetings with search and filtering"""
    meetings = Meeting.objects.all()
    
    # Search functionality
    search_query = request.GET.get('search', '')
    if search_query:
        meetings = meetings.filter(
            models.Q(title__icontains=search_query) |
            models.Q(filename__icontains=search_query)
        )
    
    # Filter by status
    status_filter = request.GET.get('status', '')
    if status_filter:
        meetings = meetings.filter(status=status_filter)
    
    # Filter by language
    language_filter = request.GET.get('language', '')
    if language_filter:
        meetings = meetings.filter(original_language=language_filter)
    
    # Pagination
    paginator = Paginator(meetings, 10)  # Show 10 meetings per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
        'search_query': search_query,
        'status_filter': status_filter,
        'language_filter': language_filter,
        'status_choices': Meeting.STATUS_CHOICES,
        'language_choices': Meeting.LANGUAGE_CHOICES,
    }
    return render(request, 'main_app/meeting_history.html', context)


@csrf_exempt
@require_http_methods(["GET"])
def meeting_status_api(request, meeting_id):
    """Enhanced API endpoint to get meeting processing status with detailed progress info"""
    try:
        meeting = get_object_or_404(Meeting, id=meeting_id)
        
        # Get latest logs for current status
        latest_logs = meeting.logs.filter(is_error=False).order_by('-timestamp')[:3]
        latest_log_messages = [log.message for log in latest_logs]
        
        # Calculate estimated time remaining based on current progress
        estimated_time_remaining = None
        if meeting.processing_started_at and not meeting.is_completed and meeting.progress_percentage > 0:
            elapsed_time = timezone.now() - meeting.processing_started_at
            if meeting.progress_percentage > 5:  # Avoid division by very small numbers
                total_estimated_time = (elapsed_time.total_seconds() / meeting.progress_percentage) * 100
                estimated_time_remaining = max(0, total_estimated_time - elapsed_time.total_seconds())
        
        response_data = {
            'status': meeting.status,
            'status_display': meeting.get_status_display(),
            'progress_percentage': meeting.progress_percentage,
            'error_message': meeting.error_message,
            'is_completed': meeting.is_completed,
            'has_error': meeting.has_error,
            'latest_messages': latest_log_messages,
            'estimated_time_remaining': int(estimated_time_remaining) if estimated_time_remaining else None,
            'processing_started_at': meeting.processing_started_at.isoformat() if meeting.processing_started_at else None,
            'updated_at': meeting.updated_at.isoformat(),
        }
        
        return JsonResponse(response_data)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt  
@require_http_methods(["POST"])
def start_processing_view(request, meeting_id):
    """Start processing the uploaded meeting"""
    try:
        meeting = get_object_or_404(Meeting, id=meeting_id)
        
        if meeting.status != 'uploaded':
            return JsonResponse({'error': 'Meeting already processed or in progress'}, status=400)
        
        # Check if audio file exists
        if not meeting.audio_file or not meeting.audio_file.path:
            return JsonResponse({'error': 'No audio file found for this meeting'}, status=400)
        
        # Log the start of processing
        ProcessingLog.objects.create(
            meeting=meeting,
            step='processing_start',
            message='Started processing meeting audio with Gemini AI'
        )
        
        # Start processing in background thread
        def process_meeting_background():
            try:
                processor = MeetingProcessorService()
                result = processor.process_meeting(str(meeting.id))
                
                if result['success']:
                    logger.info(f"Meeting {meeting.id} processed successfully")
                else:
                    logger.error(f"Meeting {meeting.id} processing failed: {result.get('error')}")
                    
            except Exception as e:
                logger.error(f"Background processing error for meeting {meeting.id}: {str(e)}")
                # Update meeting with error status
                try:
                    meeting_obj = Meeting.objects.get(id=meeting.id)
                    meeting_obj.status = 'failed'
                    meeting_obj.error_message = str(e)
                    meeting_obj.save()
                except Exception as save_error:
                    logger.error(f"Failed to update meeting status: {str(save_error)}")
        
        # Start background processing
        processing_thread = threading.Thread(target=process_meeting_background)
        processing_thread.daemon = True
        processing_thread.start()
        
        return JsonResponse({
            'success': True, 
            'message': 'Processing started with Gemini AI',
            'meeting_id': str(meeting.id)
        })
        
    except Exception as e:
        logger.error(f"Start processing error: {str(e)}")
        return JsonResponse({'error': str(e)}, status=500)


def delete_meeting_view(request, meeting_id):
    """Delete a meeting and its associated files"""
    meeting = get_object_or_404(Meeting, id=meeting_id)
    
    if request.method == 'POST':
        filename = meeting.filename
        
        # Delete the audio file if it exists
        if meeting.audio_file:
            meeting.audio_file.delete()
        
        # Delete the meeting record
        meeting.delete()
        
        messages.success(request, f'Meeting "{filename}" deleted successfully.')
        return redirect('meeting_history')
    
    return render(request, 'main_app/confirm_delete.html', {'meeting': meeting})


@csrf_exempt
@require_http_methods(["POST"])
def test_gemini_view(request):
    """Test Gemini service with a sample meeting"""
    try:
        from .services import GeminiSpeechToTextService, AIServiceError
        
        # Get a meeting with uploaded status
        meeting = Meeting.objects.filter(status='uploaded').first()
        if not meeting:
            return JsonResponse({'error': 'No uploaded meetings found for testing'}, status=400)
        
        # Test Gemini service
        service = GeminiSpeechToTextService()
        
        if not meeting.audio_file or not meeting.audio_file.path:
            return JsonResponse({'error': 'No audio file found for the meeting'}, status=400)
        
        try:
            transcript = service.transcribe_audio(meeting.audio_file.path, str(meeting.id))
            
            # Save the test result
            meeting.raw_transcript = transcript
            meeting.save()
            
            return JsonResponse({
                'success': True,
                'message': 'Gemini test completed successfully',
                'meeting_id': str(meeting.id),
                'transcript_length': len(transcript),
                'transcript_preview': transcript[:200] + '...' if len(transcript) > 200 else transcript
            })
            
        except AIServiceError as e:
            return JsonResponse({'error': f'Gemini service error: {str(e)}'}, status=500)
        
    except Exception as e:
        logger.error(f"Test Gemini error: {str(e)}")
        return JsonResponse({'error': str(e)}, status=500)


def test_gemini_page_view(request):
    """Test page for Gemini integration"""
    meetings = Meeting.objects.filter(status='uploaded')[:10]
    
    context = {
        'meetings': meetings,
    }
    return render(request, 'main_app/test_gemini.html', context)


@csrf_exempt
@require_http_methods(["GET"])
def check_api_key_status(request):
    """Check if Gemini API key is configured and working"""
    try:
        from .services import GeminiSpeechToTextService, AIServiceError
        import os
        from django.conf import settings
        
        # Check if API key exists
        api_key = getattr(settings, 'GEMINI_API_KEY', os.getenv('GEMINI_API_KEY'))
        
        if not api_key:
            return JsonResponse({
                'status': 'missing',
                'message': 'Gemini API key is not configured',
                'details': 'Set GEMINI_API_KEY environment variable or in settings.py'
            })
        
        # Test if API key is valid by initializing the service
        try:
            service = GeminiSpeechToTextService()
            return JsonResponse({
                'status': 'valid',
                'message': 'Gemini API key is configured and service initialized successfully',
                'key_preview': f"{api_key[:8]}...{api_key[-4:]}" if len(api_key) > 12 else "****"
            })
        except AIServiceError as e:
            return JsonResponse({
                'status': 'invalid',
                'message': 'Gemini API key appears to be invalid',
                'details': str(e)
            })
        
    except Exception as e:
        logger.error(f"API key check error: {str(e)}")
        return JsonResponse({
            'status': 'error',
            'message': 'Error checking API key status',
            'details': str(e)
        }, status=500)


def download_pdf(request, meeting_id):
    """Download meeting notes as PDF"""
    try:
        meeting = get_object_or_404(Meeting, id=meeting_id)
        
        if not meeting.is_completed:
            messages.error(request, 'Meeting processing is not completed yet.')
            return redirect('meeting_detail', meeting_id=meeting_id)
        
        # Generate PDF
        export_service = DocumentExportService()
        pdf_content = export_service.generate_pdf(meeting)
        
        # Create HTTP response
        response = HttpResponse(pdf_content, content_type='application/pdf')
        filename = f"meeting_notes_{meeting.title}_{meeting.created_at.strftime('%Y%m%d')}.pdf"
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        
        logger.info(f"PDF downloaded for meeting {meeting_id}")
        return response
        
    except Exception as e:
        logger.error(f"PDF download error: {str(e)}")
        messages.error(request, f'Error generating PDF: {str(e)}')
        return redirect('meeting_detail', meeting_id=meeting_id)


def download_word(request, meeting_id):
    """Download meeting notes as Word document"""
    try:
        meeting = get_object_or_404(Meeting, id=meeting_id)
        
        if not meeting.is_completed:
            messages.error(request, 'Meeting processing is not completed yet.')
            return redirect('meeting_detail', meeting_id=meeting_id)
        
        # Generate Word document
        export_service = DocumentExportService()
        word_content = export_service.generate_word(meeting)
        
        # Create HTTP response
        response = HttpResponse(
            word_content, 
            content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        )
        filename = f"meeting_notes_{meeting.title}_{meeting.created_at.strftime('%Y%m%d')}.docx"
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        
        logger.info(f"Word document downloaded for meeting {meeting_id}")
        return response
        
    except Exception as e:
        logger.error(f"Word download error: {str(e)}")
        messages.error(request, f'Error generating Word document: {str(e)}')
        return redirect('meeting_detail', meeting_id=meeting_id)


@csrf_exempt
@require_http_methods(["POST"])
def share_email(request, meeting_id):
    """Share meeting notes via email"""
    try:
        meeting = get_object_or_404(Meeting, id=meeting_id)
        
        if not meeting.is_completed:
            return JsonResponse({
                'success': False,
                'error': 'Meeting processing is not completed yet.'
            })
        
        email = request.POST.get('email')
        format_type = request.POST.get('format', 'pdf')  # pdf or word
        
        if not email:
            return JsonResponse({
                'success': False,
                'error': 'Email address is required.'
            })
        
        # For now, return success message (email functionality can be implemented with Django's email backend)
        # This is a placeholder for the email sharing functionality
        return JsonResponse({
            'success': True,
            'message': f'Meeting notes will be sent to {email} as {format_type.upper()} format.'
        })
        
    except Exception as e:
        logger.error(f"Email sharing error: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'Error sharing via email: {str(e)}'
        })
