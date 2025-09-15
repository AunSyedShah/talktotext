# TalkToText Pro - AI-Powered Meeting Documentation System

## 📋 Project Overview

**TalkToText Pro** is a comprehensive Django-based web application that transforms meeting audio recordings into structured, actionable meeting notes using advanced AI technologies. The system automates the entire meeting documentation process, from audio transcription to professional report generation, significantly improving productivity for distributed teams.

---

## 🎯 Problem Definition

### Current Challenges in Meeting Documentation

1. **Manual Transcription Burden**
   - Time-consuming manual note-taking during meetings
   - Inconsistent documentation quality across team members
   - Missed important details due to human limitations

2. **Post-Meeting Processing Overhead**
   - Hours spent transcribing and organizing meeting recordings
   - Inconsistent meeting note formats across teams
   - Difficulty in extracting actionable insights from raw transcripts

3. **Collaboration and Sharing Issues**
   - Limited sharing options for meeting documentation
   - Lack of structured, professional meeting reports
   - Difficulty in tracking decisions and action items

4. **Multi-language Team Challenges**
   - Language barriers in global teams
   - Translation requirements for international meetings
   - Inconsistent terminology across languages

### Solution: AI-Powered Automated Meeting Documentation

TalkToText Pro addresses these challenges by providing:
- **Automated Speech-to-Text** conversion using Google Gemini AI
- **Intelligent Translation** for multi-language support
- **AI-Powered Content Analysis** for structured meeting notes
- **Professional Document Generation** (PDF/Word formats)
- **Real-time Progress Tracking** for user experience
- **Cloud-based Processing** for scalability

---

## 🏗️ Design Specifications

### System Architecture

#### Technology Stack
- **Backend Framework**: Django 5.2.6
- **Database**: SQLite (development) / PostgreSQL (production)
- **AI Services**: Google Gemini AI 2.5 Flash
- **Translation**: Google Translate API (googletrans 4.0.2)
- **Document Generation**:
  - PDF: ReportLab 4.4.3
  - Word: python-docx 1.2.0
- **Frontend**: Bootstrap 5, HTML5, CSS3, JavaScript
- **Deployment**: Django WSGI/ASGI compatible

#### Core Components

1. **Meeting Model** (UUID-based)
   - Audio file storage and metadata
   - Processing status tracking (7 states)
   - Structured meeting notes storage
   - Progress percentage and timestamps

2. **AI Processing Pipeline**
   - Speech-to-Text Service (Gemini AI)
   - Translation Service (Google Translate)
   - Text Optimization Service (Gemini AI)
   - Meeting Notes Generation Service (Gemini AI)

3. **Document Export System**
   - PDF generation with professional formatting
   - Word document creation
   - Email sharing functionality

4. **Real-time Progress Tracking**
   - AJAX-based status polling
   - Visual progress indicators
   - Live status updates

### Database Schema

```sql
-- Meeting Table
CREATE TABLE main_app_meeting (
    id UUID PRIMARY KEY,
    title VARCHAR(255),
    filename VARCHAR(255) NOT NULL,
    original_language VARCHAR(10) DEFAULT 'auto',
    status VARCHAR(20) DEFAULT 'uploaded',
    progress_percentage INTEGER DEFAULT 0,
    audio_file VARCHAR(100),
    raw_transcript TEXT,
    translated_transcript TEXT,
    optimized_transcript TEXT,
    meeting_notes TEXT,
    executive_summary TEXT,
    key_points TEXT,
    action_items TEXT,
    decisions TEXT,
    sentiment_analysis TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    processing_started_at TIMESTAMP,
    processing_completed_at TIMESTAMP,
    error_message TEXT
);

-- Processing Log Table
CREATE TABLE main_app_processinglog (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    meeting_id UUID REFERENCES main_app_meeting(id),
    step VARCHAR(50) NOT NULL,
    message TEXT NOT NULL,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_error BOOLEAN DEFAULT FALSE
);
```

### API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Dashboard with statistics |
| `/upload/` | GET/POST | Audio file upload interface |
| `/history/` | GET | Meeting history with search |
| `/meeting/<uuid>/` | GET | Meeting detail and progress |
| `/meeting/<uuid>/download/pdf/` | GET | PDF export |
| `/meeting/<uuid>/download/word/` | GET | Word document export |
| `/meeting/<uuid>/share/email/` | POST | Email sharing |
| `/api/meeting/<uuid>/status/` | GET | Real-time status API |
| `/api/meeting/<uuid>/start/` | POST | Start processing |

---

## 🔄 System Flow Diagrams

### High-Level System Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   User Upload   │───▶│  Django Backend  │───▶│   AI Services   │
│   Audio File    │    │   Processing     │    │   (Gemini AI)   │
└─────────────────┘    └──────────────────┘    └─────────────────┘
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   File Storage  │    │   Database       │    │   Structured    │
│   (Media)       │    │   (SQLite)       │    │   Notes Output  │
└─────────────────┘    └──────────────────┘    └─────────────────┘
```

### AI Processing Pipeline Flow

```
Audio File Upload
        │
        ▼
   ┌────────────┐
   │ Language   │ ← User Selection (14 languages + auto-detect)
   │ Selection  │
   └────────────┘
        │
        ▼
   ┌────────────┐     ┌──────────────────┐
   │ Speech-to- │────▶│   Raw Transcript │
   │ Text (AI)  │     └──────────────────┘
   └────────────┘
        │
        ▼
   ┌────────────┐     ┌──────────────────┐
   │ Translation│────▶│Translated Text   │
   │ (if needed)│     │(English)         │
   └────────────┘     └──────────────────┘
        │
        ▼
   ┌────────────┐     ┌──────────────────┐
   │ Text       │────▶│Optimized Text    │
   │ Optimization│     │(Clean, Token-opt)│
   └────────────┘     └──────────────────┘
        │
        ▼
   ┌────────────┐     ┌──────────────────┐
   │ Meeting    │────▶│ Structured Notes │
   │ Notes Gen  │     │ • Executive Sum. │
   │ (AI)       │     │ • Key Points     │
   └────────────┘     │ • Decisions      │
                      │ • Action Items   │
                      │ • Sentiment      │
                      └──────────────────┘
                               │
                               ▼
                      ┌──────────────────┐
                      │   Export Options │
                      │ • PDF Document   │
                      │ • Word Document  │
                      │ • Email Sharing  │
                      └──────────────────┘
```

### User Interaction Flow

```
User Actions                  System Responses
├── Upload Audio File         ├── File Validation
│   ├── Select Language       │   ├── Format Check
│   ├── Auto-start Processing │   ├── Language Detection
│                             │   ├── Background Processing
│                             │
├── Monitor Progress          ├── Real-time Updates
│   ├── View Status           │   ├── Progress Bar
│   ├── See Logs              │   ├── Step Indicators
│   ├── Estimated Time        │   ├── Live Messages
│                             │
├── View Results              ├── Structured Display
│   ├── Executive Summary     │   ├── Professional UI
│   ├── Key Points            │   ├── Bootstrap Layout
│   ├── Action Items          │   ├── Export Options
│   ├── Decisions             │
│   ├── Sentiment Analysis    │
│                             │
└── Export/Share              ├── Multiple Formats
    ├── Download PDF          │   ├── Professional Docs
    ├── Download Word         │   ├── Email Integration
    └── Share via Email       │   ├── Cloud Storage
```

---

## 🧪 Test Data Used in the Project

### Audio Test Files

The project includes sample audio files for testing various scenarios:

#### Available Test Files (in `/media/meetings/audio/`):
- `Recording_11.m4a` - Short meeting recording
- `Recording_12.m4a` - Team discussion
- `Recording_13.m4a` - Multiple speakers
- `Recording_14.m4a` - Technical discussion
- `Recording_15.m4a` - Project planning meeting
- `resources_RC_Conversation_Sample.mp3` - Sample conversation

### Test Scenarios

#### 1. Basic Functionality Test
```bash
# Upload a short audio file
File: Recording_11.m4a (2-3 minutes)
Language: Auto-detect
Expected: Complete processing pipeline
```

#### 2. Multi-language Test
```bash
# Test translation functionality
File: Any audio with non-English speech
Language: Spanish/French/German/etc.
Expected: Accurate translation to English
```

#### 3. Long Audio Test
```bash
# Test token optimization
File: Recording_15.m4a (longer meeting)
Expected: Proper text chunking and optimization
```

#### 4. Export Functionality Test
```bash
# Test document generation
Input: Any completed meeting
Expected: Professional PDF and Word documents
```

### Sample Meeting Data Structure

```json
{
  "meeting_id": "550e8400-e29b-41d4-a716-446655440000",
  "title": "Weekly Team Standup - Sept 13, 2025",
  "language": "en",
  "processing_status": "completed",
  "executive_summary": "Team reviewed project progress, discussed blockers, and assigned action items for the upcoming sprint.",
  "key_points": [
    "Project Alpha is 75% complete with expected delivery by end of week",
    "Database optimization reduced query time by 40%",
    "New feature requests prioritized for next sprint"
  ],
  "decisions": [
    "Approved additional resources for Project Alpha",
    "Postponed mobile app release by one week"
  ],
  "action_items": [
    "John: Complete database documentation by Friday",
    "Sarah: Review and approve design mockups",
    "Mike: Coordinate with QA team for testing schedule"
  ],
  "sentiment_analysis": {
    "overall_tone": "positive",
    "engagement_level": "high",
    "confidence_level": "high",
    "key_emotions": ["professional", "collaborative", "productive"],
    "analysis_summary": "Meeting showed strong team collaboration with clear focus on deliverables"
  }
}
```

---

## 🚀 Project Installation Instructions

### Prerequisites

#### System Requirements
- **Python**: 3.8 or higher
- **Operating System**: Windows 10+, macOS 10.15+, Linux (Ubuntu 18.04+)
- **RAM**: Minimum 4GB, Recommended 8GB
- **Storage**: 2GB free space
- **Internet**: Required for AI services

#### Required Accounts
- **Google AI Studio**: For Gemini API key
- **Gmail Account**: For email sharing functionality (optional)

### Installation Steps

#### 1. Clone the Repository
```bash
git clone <repository-url>
cd tts
```

#### 2. Create Virtual Environment
```bash
# Windows
python -m venv venv
venv\Scripts\activate

# Linux/macOS
python3 -m venv venv
source venv/bin/activate
```

#### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

#### 4. Environment Configuration

Create a `.env` file in the project root:

```bash
# .env file
GEMINI_API_KEY=your_gemini_api_key_here
DJANGO_SETTINGS_MODULE=tts.settings
DEBUG=True
SECRET_KEY=your-secret-key-here
```

**Getting Gemini API Key:**
1. Visit [Google AI Studio](https://aistudio.google.com/)
2. Create a new project or select existing
3. Navigate to API Keys section
4. Generate a new API key
5. Copy the key to your `.env` file

#### 5. Database Setup
```bash
# Run Django migrations
python manage.py makemigrations
python manage.py migrate
```

#### 6. Create Superuser (Optional)
```bash
python manage.py createsuperuser
```

#### 7. Collect Static Files
```bash
python manage.py collectstatic --noinput
```

---

## ▶️ Steps to Execute the Project

### Starting the Development Server

#### Basic Startup
```bash
# Activate virtual environment
venv\Scripts\activate  # Windows
# or
source venv/bin/activate  # Linux/macOS

# Start Django development server
python manage.py runserver
```

#### Server Output
```
Watching for file changes with StatReloader
Performing system checks...

System check identified no issues (0 silenced).
September 15, 2025 - 10:30:00
Django version 5.2.6, using settings 'tts.settings'
Starting development server at http://127.0.0.1:8000/
Quit the server with CTRL-BREAK.
```

### Accessing the Application

1. **Open Browser**: Navigate to `http://127.0.0.1:8000/`
2. **Dashboard**: View statistics and recent meetings
3. **Upload Audio**: Click "Upload Audio" to start

### Complete Usage Workflow

#### Step 1: Upload Audio File
```
1. Click "Upload Audio" from dashboard
2. Fill meeting title (optional)
3. Select original language or choose "Auto Detect"
4. Drag and drop or click to select audio file
5. Supported formats: MP3, WAV, MP4, M4A, OGG
6. Click "Upload & Process"
```

#### Step 2: Monitor Processing
```
1. Redirected to meeting detail page
2. Watch real-time progress bar
3. View step-by-step processing status:
   - File Uploaded ✓
   - Speech to Text (Gemini AI)
   - Translation (if needed)
   - Text Optimization
   - Generating Notes
   - Completed ✓
4. Processing typically takes 1-3 minutes
```

#### Step 3: View Results
```
1. Executive Summary section
2. Key Discussion Points
3. Decisions Made
4. Action Items with assignees
5. Sentiment Analysis
6. Meeting metadata
```

#### Step 4: Export/Share
```
1. Click "Export Notes" dropdown
2. Choose format:
   - Download as PDF (professional formatting)
   - Download as Word (.docx format)
   - Share via Email (modal dialog)
3. Email sharing requires recipient address
```

### Testing the Application

#### API Key Verification
```
1. Visit: http://127.0.0.1:8000/test-gemini/
2. Check API key status
3. Test basic Gemini AI connectivity
```

#### Processing Test
```
1. Upload sample audio file
2. Monitor processing logs
3. Verify all steps complete successfully
4. Check generated documents
```

### Troubleshooting

#### Common Issues

**Issue: "Gemini API key not found"**
```
Solution: Check .env file has correct GEMINI_API_KEY
```

**Issue: "Unsupported file format"**
```
Solution: Use MP3, WAV, MP4, M4A, or OGG files only
```

**Issue: Processing fails**
```
Solution: Check logs/tts.log for detailed error messages
```

**Issue: Email sharing not working**
```
Solution: Configure SMTP settings in Django settings
```

### Production Deployment

#### Using Gunicorn (Recommended)
```bash
pip install gunicorn
gunicorn tts.wsgi:application --bind 0.0.0.0:8000
```

#### Using Docker
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["gunicorn", "tts.wsgi:application", "--bind", "0.0.0.0:8000"]
```

---

## 📊 Performance Metrics

### Processing Times (Approximate)
- **Audio Upload**: < 5 seconds
- **Speech-to-Text**: 30-90 seconds (per minute of audio)
- **Translation**: 10-30 seconds
- **Text Optimization**: 15-45 seconds
- **Notes Generation**: 20-60 seconds
- **Total Processing**: 2-5 minutes for typical meetings

### Supported Audio Formats
- MP3, WAV, MP4, M4A, OGG
- Maximum file size: 100MB (configurable)
- Recommended: < 50MB for optimal performance

### AI Service Limits
- Gemini AI: 2 million tokens per minute
- Google Translate: 5000 characters per request
- Automatic chunking for large files

---

## 🔧 Configuration Options

### Environment Variables
```bash
# Required
GEMINI_API_KEY=your_api_key
SECRET_KEY=django-secret-key

# Optional
DEBUG=True
DATABASE_URL=sqlite:///db.sqlite3
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
```

### Django Settings Customization
```python
# settings.py modifications
MAX_UPLOAD_SIZE = 100 * 1024 * 1024  # 100MB
PROCESSING_TIMEOUT = 600  # 10 minutes
SUPPORTED_FORMATS = ['mp3', 'wav', 'mp4', 'm4a', 'ogg']
```

---

## 🤝 Contributing

### Development Setup
```bash
# Fork and clone
git clone your-fork-url
cd tts

# Create feature branch
git checkout -b feature/new-feature

# Make changes and test
# Submit pull request
```

### Code Standards
- Follow PEP 8 Python style guide
- Use Django best practices
- Add comprehensive docstrings
- Include unit tests for new features

---

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

---

## 📞 Support

For support and questions:
- Check the troubleshooting section above
- Review application logs in `logs/tts.log`
- Test with sample audio files first
- Ensure API keys are properly configured

---

## 🔄 Version History

### v1.0.0 (Current)
- Complete AI processing pipeline
- Real-time progress tracking
- Professional document export
- Multi-language support
- Bootstrap 5 responsive UI
- SQLite database backend
- Comprehensive error handling

---

*TalkToText Pro - Transforming meetings into actionable insights with the power of AI.*