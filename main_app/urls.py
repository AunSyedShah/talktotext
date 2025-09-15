from django.urls import path
from . import views

urlpatterns = [
    # Main pages
    path('', views.home_view, name='home'),
    path('upload/', views.upload_view, name='upload'),
    path('history/', views.meeting_history_view, name='meeting_history'),
    path('test-gemini/', views.test_gemini_page_view, name='test_gemini_page'),
    
    # Meeting specific pages
    path('meeting/<uuid:meeting_id>/', views.meeting_detail_view, name='meeting_detail'),
    path('meeting/<uuid:meeting_id>/delete/', views.delete_meeting_view, name='delete_meeting'),
    
    # Export endpoints
    path('meeting/<uuid:meeting_id>/download/pdf/', views.download_pdf, name='download_pdf'),
    path('meeting/<uuid:meeting_id>/download/word/', views.download_word, name='download_word'),
    path('meeting/<uuid:meeting_id>/share/email/', views.share_email, name='share_email'),
    
    # API endpoints
    path('api/meeting/<uuid:meeting_id>/status/', views.meeting_status_api, name='meeting_status_api'),
    path('api/meeting/<uuid:meeting_id>/start/', views.start_processing_view, name='start_processing'),
    path('api/test-gemini/', views.test_gemini_view, name='test_gemini'),
    path('api/check-api-key/', views.check_api_key_status, name='check_api_key'),
]