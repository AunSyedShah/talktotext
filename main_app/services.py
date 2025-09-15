"""
AI Services for TalkToText Pro
Handles speech-to-text, translation, and note generation using various AI providers
"""

import os
import logging
from typing import Optional, Dict, Any
from django.conf import settings
from django.utils import timezone
from google import genai
import re
import time
from typing import Optional
from .models import Meeting, ProcessingLog

logger = logging.getLogger(__name__)


class AIServiceError(Exception):
    """Custom exception for AI service errors"""
    pass


class GeminiSpeechToTextService:
    """Gemini-based speech-to-text service"""
    
    def __init__(self):
        self.client = None
        self.api_key = None
        self._initialize_client()
        
        # Initialize googletrans for faster translation
        from googletrans import Translator
        self.translator = Translator()
    
    def _initialize_client(self):
        """Initialize Gemini client with API key"""
        try:
            # Get API key from environment or settings
            api_key = getattr(settings, 'GEMINI_API_KEY', os.getenv('GEMINI_API_KEY'))
            if not api_key:
                raise AIServiceError("Gemini API key not found. Set GEMINI_API_KEY environment variable.")
            
            # Initialize the client with API key directly
            self.client = genai.Client(api_key=api_key)
            self.api_key = api_key
            logger.info("Gemini client initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize Gemini client: {str(e)}")
            raise AIServiceError(f"Failed to initialize Gemini: {str(e)}")
    
    def transcribe_audio(self, file_path: str, meeting_id: Optional[str] = None) -> str:
        """
        Transcribe audio file using Gemini 2.5 Flash
        
        Args:
            file_path: Path to the audio file
            meeting_id: Optional meeting ID for logging
            
        Returns:
            Transcribed text
        """
        try:
            if not self.client:
                raise AIServiceError("Gemini client not initialized")
                
            if meeting_id:
                self._log_progress(meeting_id, "transcription_start", "Starting Gemini speech-to-text transcription")
            
            # Upload the audio file to Gemini
            if meeting_id:
                self._log_progress(meeting_id, "file_upload", f"Uploading audio file: {os.path.basename(file_path)}")
            
            uploaded_file = self.client.files.upload(file=file_path)
            
            if meeting_id:
                self._log_progress(meeting_id, "file_uploaded", f"File uploaded successfully")
            
            # Create prompt for transcription
            prompt = "Generate a transcript of the speech in this audio file. Provide only the spoken words without any commentary or analysis."
            
            if meeting_id:
                self._log_progress(meeting_id, "processing_start", "Processing audio with Gemini 2.5 Flash model")
            
            # Generate transcription using Gemini with correct API pattern
            if not self.client:
                raise AIServiceError("Gemini client not initialized")
                
            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=[prompt, uploaded_file]
            )
            
            if not response or not response.text:
                raise AIServiceError("Empty response from Gemini API")
            
            transcript = response.text.strip()
            
            if meeting_id:
                self._log_progress(meeting_id, "transcription_complete", 
                                 f"Transcription completed. Length: {len(transcript)} characters")
            
            # Note: File cleanup is handled automatically by Gemini
            
            return transcript
            
        except Exception as e:
            error_msg = f"Gemini transcription failed: {str(e)}"
            logger.error(error_msg)
            if meeting_id:
                self._log_progress(meeting_id, "transcription_error", error_msg, is_error=True)
            raise AIServiceError(error_msg)
    
    def _log_progress(self, meeting_id: str, step: str, message: str, is_error: bool = False):
        """Log progress to database"""
        try:
            meeting = Meeting.objects.get(id=meeting_id)
            ProcessingLog.objects.create(
                meeting=meeting,
                step=step,
                message=message,
                is_error=is_error
            )
        except Exception as e:
            logger.error(f"Failed to log progress: {str(e)}")


class TranslationService:
    """Fast googletrans-based translation service"""
    
    def __init__(self):
        # Initialize googletrans for fast translation
        from googletrans import Translator
        self.translator = Translator()
    
    def translate_to_english(self, text: str, source_language: str = 'auto', meeting_id: Optional[str] = None) -> str:
        """
        Translate text to English if needed
        
        Args:
            text: Text to translate
            source_language: Source language code or 'auto' for auto-detection
            meeting_id: Optional meeting ID for logging
            
        Returns:
            Translated text (or original if already English)
        """
        try:
            if meeting_id:
                self._log_progress(meeting_id, "translation_start", f"Starting translation from {source_language}")
            
            # Skip translation if source is English or auto-detected as English
            if source_language == 'en':
                if meeting_id:
                    self._log_progress(meeting_id, "translation_skip", "Source language is English, skipping translation")
                return text
            
            # Detect language if auto using googletrans (faster)
            if source_language == 'auto':
                try:
                    detected = self.translator.detect(text[:500])  # Smaller sample for faster detection
                    
                    # Handle potential async behavior
                    import asyncio
                    if asyncio.iscoroutine(detected):
                        try:
                            # Get or create event loop
                            try:
                                loop = asyncio.get_event_loop()
                                if loop.is_closed():
                                    loop = asyncio.new_event_loop()
                                    asyncio.set_event_loop(loop)
                            except RuntimeError:
                                loop = asyncio.new_event_loop()
                                asyncio.set_event_loop(loop)
                            
                            detected = loop.run_until_complete(detected)
                        except Exception as async_error:
                            logger.warning(f"Async detection failed: {async_error}")
                            detected = None
                    
                    if detected:
                        detected_lang = getattr(detected, 'lang', 'en')
                        confidence = getattr(detected, 'confidence', 0.0)
                    else:
                        detected_lang = 'en'
                        confidence = 1.0
                        
                except Exception as detect_error:
                    logger.warning(f"Language detection failed: {detect_error}, defaulting to English")
                    detected_lang = 'en'
                    confidence = 1.0
                
                if meeting_id:
                    self._log_progress(meeting_id, "language_detection", 
                                     f"Detected language: {detected_lang} (confidence: {confidence:.2f})")
                
                if detected_lang == 'en':
                    if meeting_id:
                        self._log_progress(meeting_id, "translation_skip", "Detected language is English, skipping translation")
                    return text
                
                source_language = detected_lang
            
            # Perform translation using googletrans (faster than Gemini)
            if meeting_id:
                self._log_progress(meeting_id, "translating", f"Translating from {source_language} to English")
            
            # Split large text into chunks to handle API limits
            chunk_size = 5000  # Increased for better performance
            translated_chunks = []
            
            for i in range(0, len(text), chunk_size):
                chunk = text[i:i + chunk_size]
                try:
                    # Try translation with fewer retries for speed
                    max_retries = 2
                    translated_text = None
                    
                    for attempt in range(max_retries):
                        try:
                            # Use the existing translator instance for better performance
                            translated_chunk = self.translator.translate(chunk, src=source_language, dest='en')
                            
                            # Handle async result
                            import asyncio
                            if asyncio.iscoroutine(translated_chunk):
                                try:
                                    # Create new event loop if needed
                                    try:
                                        loop = asyncio.get_event_loop()
                                        if loop.is_closed():
                                            loop = asyncio.new_event_loop()
                                            asyncio.set_event_loop(loop)
                                    except RuntimeError:
                                        loop = asyncio.new_event_loop()
                                        asyncio.set_event_loop(loop)
                                    
                                    translated_chunk = loop.run_until_complete(translated_chunk)
                                except Exception as async_error:
                                    logger.warning(f"Async handling failed: {async_error}")
                                    translated_chunk = None
                            
                            # Check if result is valid
                            if translated_chunk and hasattr(translated_chunk, 'text') and translated_chunk.text:
                                translated_text = translated_chunk.text
                                break
                            else:
                                logger.warning(f"Translation attempt {attempt + 1} returned invalid result")
                                if attempt < max_retries - 1:
                                    import time
                                    time.sleep(0.2)  # Faster retry for speed
                                    
                        except Exception as retry_error:
                            logger.warning(f"Translation attempt {attempt + 1} failed: {retry_error}")
                            if attempt < max_retries - 1:
                                import time
                                time.sleep(0.3)  # Faster retry for speed
                    
                    # Use translated text if successful, otherwise use original chunk
                    if translated_text:
                        translated_chunks.append(translated_text)
                    else:
                        logger.warning(f"All translation attempts failed for chunk, using original text")
                        translated_chunks.append(chunk)
                        
                except Exception as translate_error:
                    logger.warning(f"Chunk translation failed: {translate_error}, using original text")
                    translated_chunks.append(chunk)
                
                # Log progress less frequently to improve speed (every 25% instead of every chunk)
                if meeting_id and len(text) > chunk_size:
                    progress = ((i + len(chunk)) / len(text)) * 100
                    if i == 0 or progress % 25 < (len(chunk) / len(text)) * 100:  # Log at 0%, 25%, 50%, 75%, 100%
                        self._log_progress(meeting_id, "translation_progress", 
                                         f"Translation progress: {progress:.1f}%")
            
            translated_text = ' '.join(translated_chunks)
            
            if meeting_id:
                self._log_progress(meeting_id, "translation_complete", 
                                 f"Translation completed. Original length: {len(text)}, Translated length: {len(translated_text)}")
            
            return translated_text
            
        except Exception as e:
            error_msg = f"Translation failed: {str(e)}"
            logger.error(error_msg)
            if meeting_id:
                self._log_progress(meeting_id, "translation_error", error_msg, is_error=True)
            # Return original text if translation fails
            return text
    
    def _translate_chunk(self, chunk: str, source_language: str) -> str:
        """Translate a single chunk of text"""
        max_retries = 2
        
        for attempt in range(max_retries):
            try:
                translated_chunk = self.translator.translate(chunk, src=source_language, dest='en')
                
                # Handle async result
                import asyncio
                if asyncio.iscoroutine(translated_chunk):
                    try:
                        loop = asyncio.get_event_loop()
                    except RuntimeError:
                        loop = asyncio.new_event_loop()
                        asyncio.set_event_loop(loop)
                    
                    try:
                        translated_chunk = loop.run_until_complete(translated_chunk)
                    except Exception as async_error:
                        logger.warning(f"Async translation failed: {async_error}")
                        if attempt < max_retries - 1:
                            import time
                            time.sleep(0.3)
                            continue
                        return chunk
                
                # Check if result is valid
                if translated_chunk and hasattr(translated_chunk, 'text'):
                    return translated_chunk.text
                else:
                    logger.warning(f"Translation attempt {attempt + 1} returned invalid result")
                    if attempt < max_retries - 1:
                        import time
                        time.sleep(0.2)
                        
            except Exception as retry_error:
                logger.warning(f"Translation attempt {attempt + 1} failed: {retry_error}")
                if attempt < max_retries - 1:
                    import time
                    time.sleep(0.3)
        
        # All attempts failed, return original chunk
        logger.warning(f"All translation attempts failed for chunk, using original text")
        return chunk
    
    def _log_progress(self, meeting_id: str, step: str, message: str, is_error: bool = False):
        """Log progress to database"""
        try:
            meeting = Meeting.objects.get(id=meeting_id)
            ProcessingLog.objects.create(
                meeting=meeting,
                step=step,
                message=message,
                is_error=is_error
            )
        except Exception as e:
            logger.error(f"Failed to log progress: {str(e)}")


class MeetingNotesService:
    """Gemini-based meeting notes generation service"""
    
    def __init__(self):
        self.client = None
        self._initialize_client()
    
    def _initialize_client(self):
        """Initialize Gemini client"""
        try:
            # Get API key from environment or settings
            api_key = getattr(settings, 'GEMINI_API_KEY', os.getenv('GEMINI_API_KEY'))
            if not api_key:
                raise AIServiceError("Gemini API key not found")
            
            # Initialize Gemini client
            from google import genai
            self.client = genai.Client(api_key=api_key)
            logger.info("Meeting notes Gemini client initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize Gemini client for meeting notes: {str(e)}")
            raise AIServiceError(f"Gemini client initialization failed: {str(e)}")
    
    def generate_meeting_notes(self, optimized_text: str, meeting_id: Optional[str] = None) -> dict:
        """
        Generate comprehensive meeting notes using Gemini AI
        
        Args:
            optimized_text: The cleaned and optimized transcript
            meeting_id: Optional meeting ID for progress logging
            
        Returns:
            Dictionary containing structured meeting notes
        """
        try:
            if not self.client:
                raise AIServiceError("Gemini client not initialized")
            
            if meeting_id:
                self._log_progress(meeting_id, "notes_generation_start", "Starting meeting notes generation with Gemini AI")
            
            # Generate comprehensive meeting notes
            notes_prompt = f"""
Analyze the following meeting transcript and generate comprehensive meeting notes in a structured format.

TRANSCRIPT:
{optimized_text}

Please provide a detailed analysis in the following JSON format:

{{
    "executive_summary": "A concise 2-3 sentence summary of the meeting's main purpose and outcomes",
    "key_points": [
        "List of important points discussed in the meeting",
        "Each point should be clear and actionable",
        "Include any important details or context"
    ],
    "decisions_made": [
        "List of concrete decisions that were made",
        "Include who made the decision if mentioned",
        "Specify any deadlines or conditions"
    ],
    "action_items": [
        "Specific tasks or actions that need to be completed",
        "Include assignee if mentioned",
        "Include deadlines if specified"
    ],
    "sentiment_analysis": {{
        "overall_tone": "positive/neutral/negative/mixed",
        "engagement_level": "high/medium/low",
        "confidence_level": "high/medium/low",
        "key_emotions": ["list", "of", "detected", "emotions"],
        "analysis_summary": "Brief summary of the emotional tone and dynamics"
    }},
    "meeting_metadata": {{
        "estimated_duration": "estimated meeting length",
        "number_of_speakers": "estimated number of different speakers",
        "meeting_type": "formal/informal/brainstorming/decision-making/etc",
        "main_topics": ["list", "of", "main", "topics", "discussed"]
    }}
}}

Ensure the response is valid JSON format. Be thorough but concise. Focus on actionable insights and clear communication.
"""
            
            if meeting_id:
                self._log_progress(meeting_id, "generating_notes", "Processing transcript with Gemini AI for meeting notes")
            
            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=notes_prompt
            )
            
            if not response or not response.text:
                raise AIServiceError("Empty response from Gemini API for meeting notes")
            
            # Parse the JSON response
            import json
            try:
                # Extract JSON from response (in case there's extra text)
                response_text = response.text.strip()
                
                # Find JSON block
                json_start = response_text.find('{')
                json_end = response_text.rfind('}') + 1
                
                if json_start >= 0 and json_end > json_start:
                    json_text = response_text[json_start:json_end]
                    meeting_notes_data = json.loads(json_text)
                else:
                    raise ValueError("No valid JSON found in response")
                
            except (json.JSONDecodeError, ValueError) as e:
                logger.warning(f"Failed to parse JSON response: {e}, using fallback parsing")
                meeting_notes_data = self._fallback_parse_notes(response.text)
            
            # Validate and sanitize the meeting notes data
            validated_data = self._validate_notes_data(meeting_notes_data)
            
            if meeting_id:
                self._log_progress(meeting_id, "notes_generation_complete", 
                                 f"Meeting notes generated successfully. Executive summary: {len(validated_data.get('executive_summary', ''))} chars")
            
            return validated_data
            
        except Exception as e:
            error_msg = f"Meeting notes generation failed: {str(e)}"
            logger.error(error_msg)
            if meeting_id:
                self._log_progress(meeting_id, "notes_generation_error", error_msg, is_error=True)
            raise AIServiceError(error_msg)
    
    def _validate_notes_data(self, notes_data: dict) -> dict:
        """Validate and ensure proper format for notes data"""
        validated_data = {
            'executive_summary': '',
            'key_points': [],
            'decisions_made': [],
            'action_items': [],
            'sentiment_analysis': {},
            'meeting_metadata': {}
        }
        
        # Validate executive summary
        validated_data['executive_summary'] = str(notes_data.get('executive_summary', ''))
        
        # Validate and ensure lists contain only strings
        for field in ['key_points', 'decisions_made', 'action_items']:
            field_data = notes_data.get(field, [])
            if isinstance(field_data, list):
                validated_data[field] = [str(item) for item in field_data]
            elif isinstance(field_data, str):
                validated_data[field] = [field_data]
            else:
                validated_data[field] = [str(field_data)] if field_data else []
        
        # Validate sentiment analysis
        sentiment_data = notes_data.get('sentiment_analysis', {})
        if isinstance(sentiment_data, dict):
            validated_data['sentiment_analysis'] = sentiment_data
        else:
            validated_data['sentiment_analysis'] = {'analysis_summary': str(sentiment_data)}
        
        # Validate meeting metadata
        metadata = notes_data.get('meeting_metadata', {})
        if isinstance(metadata, dict):
            validated_data['meeting_metadata'] = metadata
        else:
            validated_data['meeting_metadata'] = {'summary': str(metadata)}
        
        return validated_data
    
    def _fallback_parse_notes(self, response_text: str) -> dict:
        """Fallback parsing if JSON parsing fails"""
        return {
            "executive_summary": "Meeting notes generated successfully. Please review the full transcript for detailed information.",
            "key_points": [
                "Meeting transcript processed and analyzed",
                "Detailed discussion captured in the transcript",
                "Please refer to the full transcript for specific details"
            ],
            "decisions_made": [
                "Decisions may be present in the transcript - please review for specific details"
            ],
            "action_items": [
                "Action items may be present in the transcript - please review for specific details"
            ],
            "sentiment_analysis": {
                "overall_tone": "neutral",
                "engagement_level": "medium", 
                "confidence_level": "medium",
                "key_emotions": ["professional"],
                "analysis_summary": "Meeting completed with standard professional tone"
            },
            "meeting_metadata": {
                "estimated_duration": "not specified",
                "number_of_speakers": "multiple",
                "meeting_type": "general discussion",
                "main_topics": ["general discussion"]
            }
        }
    
    def _log_progress(self, meeting_id: str, step: str, message: str, is_error: bool = False):
        """Log progress to database"""
        try:
            meeting = Meeting.objects.get(id=meeting_id)
            ProcessingLog.objects.create(
                meeting=meeting,
                step=step,
                message=message,
                is_error=is_error
            )
        except Exception as e:
            logger.error(f"Failed to log progress: {str(e)}")


class TextOptimizationService:
    """Gemini AI-powered service for cleaning and optimizing transcribed text"""
    
    def __init__(self):
        self.client = None
        self._initialize_gemini_client()
        
        # Fallback filler words for basic optimization
        self.filler_words = [
            'um', 'uh', 'like', 'you know', 'actually', 'basically', 'literally',
            'sort of', 'kind of', 'i mean', 'well', 'so', 'anyway', 'right',
            'okay', 'alright', 'uhh', 'ahh', 'hmm', 'err'
        ]
    
    def _initialize_gemini_client(self):
        """Initialize Gemini client for text optimization"""
        try:
            from google import genai
            api_key = getattr(settings, 'GEMINI_API_KEY', os.getenv('GEMINI_API_KEY'))
            if not api_key:
                logger.warning("Gemini API key not found for text optimization, using basic optimization")
                return
            
            self.client = genai.Client(api_key=api_key)
            logger.info("Gemini client initialized successfully for text optimization")
        except Exception as e:
            logger.warning(f"Failed to initialize Gemini client for text optimization: {e}, using basic optimization")
    
    def optimize_text(self, text: str, meeting_id: Optional[str] = None) -> str:
        """
        Clean and optimize text using Gemini AI for better quality
        
        Args:
            text: Raw transcript text
            meeting_id: Optional meeting ID for logging
            
        Returns:
            Cleaned and optimized text
        """
        try:
            if meeting_id:
                self._log_progress(meeting_id, "optimization_start", 
                                 f"Starting AI-powered text optimization. Original length: {len(text)} characters")
            
            original_length = len(text)
            
            # Use Gemini AI if available, otherwise fallback to basic optimization
            if self.client:
                optimized_text = self._optimize_with_gemini(text, meeting_id)
            else:
                if meeting_id:
                    self._log_progress(meeting_id, "optimization_fallback", "Using basic optimization (Gemini not available)")
                optimized_text = self._basic_optimization(text)
            
            # Ensure token limits compliance
            optimized_text = self._enforce_token_limits(optimized_text, meeting_id)
            
            optimization_stats = {
                'original_length': original_length,
                'optimized_length': len(optimized_text),
                'reduction_percentage': ((original_length - len(optimized_text)) / original_length * 100) if original_length > 0 else 0
            }
            
            if meeting_id:
                self._log_progress(meeting_id, "optimization_complete", 
                                 f"Text optimization completed. Reduced from {original_length} to {len(optimized_text)} characters "
                                 f"({optimization_stats['reduction_percentage']:.1f}% reduction)")
            
            return optimized_text
            
        except Exception as e:
            error_msg = f"Text optimization failed: {str(e)}"
            logger.error(error_msg)
            if meeting_id:
                self._log_progress(meeting_id, "optimization_error", error_msg, is_error=True)
            return text  # Return original text if optimization fails
    
    def _optimize_with_gemini(self, text: str, meeting_id: Optional[str] = None) -> str:
        """Use Gemini AI to optimize text content"""
        try:
            if meeting_id:
                self._log_progress(meeting_id, "gemini_optimization", "Processing text with Gemini AI for optimization")
            
            optimization_prompt = f"""Please optimize this meeting transcript text by:

1. Remove filler words (um, uh, like, you know, actually, basically, etc.)
2. Remove repetitive content and redundant phrases
3. Fix grammar and punctuation errors
4. Improve sentence structure and flow
5. Remove excessive pauses and interruptions
6. Keep all important information and meaning intact
7. Make the text clear and professional

Original text:
{text}

Please provide only the optimized text without any commentary or explanations:"""

            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=optimization_prompt
            )
            
            if response and response.text:
                optimized_text = response.text.strip()
                if meeting_id:
                    self._log_progress(meeting_id, "gemini_optimization_complete", 
                                     f"Gemini optimization successful. Length reduced from {len(text)} to {len(optimized_text)}")
                return optimized_text
            else:
                raise Exception("Empty response from Gemini")
                
        except Exception as e:
            logger.warning(f"Gemini optimization failed: {e}, using basic optimization")
            if meeting_id:
                self._log_progress(meeting_id, "gemini_optimization_fallback", f"Gemini failed: {e}, using basic method")
            return self._basic_optimization(text)
    
    def _basic_optimization(self, text: str) -> str:
        """Fallback basic text optimization"""
        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Remove filler words (case insensitive)
        filler_pattern = r'\b(?:' + '|'.join(re.escape(word) for word in self.filler_words) + r')\b'
        text = re.sub(filler_pattern, '', text, flags=re.IGNORECASE)
        
        # Remove excessive punctuation
        text = re.sub(r'[.]{2,}', '.', text)  # Multiple periods
        text = re.sub(r'[,]{2,}', ',', text)  # Multiple commas
        
        # Clean up spacing around punctuation
        text = re.sub(r'\s+([,.!?])', r'\1', text)  # Remove space before punctuation
        text = re.sub(r'([,.!?])\s*', r'\1 ', text)  # Ensure space after punctuation
        
        # Remove basic repeated words
        words = text.split()
        cleaned_words = []
        prev_word = None
        
        for word in words:
            word_clean = word.lower().strip('.,!?')
            if word_clean != prev_word or len(word_clean) > 3:
                cleaned_words.append(word)
                prev_word = word_clean
        
        return ' '.join(cleaned_words).strip()
    
    def _enforce_token_limits(self, text: str, meeting_id: Optional[str] = None) -> str:
        """Ensure text fits within OpenAI token limits"""
        # Approximate token calculation (4 chars per token)
        max_chars = 15000  # Conservative estimate for OpenAI limits
        
        if len(text) <= max_chars:
            return text
        
        if meeting_id:
            self._log_progress(meeting_id, "token_limit_enforcement", 
                             f"Text length {len(text)} exceeds limits, truncating to {max_chars} chars")
        
        # Try to truncate at sentence boundary
        sentences = text.split('.')
        truncated_text = ""
        
        for sentence in sentences:
            if len(truncated_text + sentence + '.') <= max_chars:
                truncated_text += sentence + '.'
            else:
                break
        
        if truncated_text:
            return truncated_text.strip()
        else:
            # If even first sentence is too long, hard truncate
            return text[:max_chars].strip() + "..."
    
    def _log_progress(self, meeting_id: str, step: str, message: str, is_error: bool = False):
        """Log progress to database"""
        try:
            meeting = Meeting.objects.get(id=meeting_id)
            ProcessingLog.objects.create(
                meeting=meeting,
                step=step,
                message=message,
                is_error=is_error
            )
        except Exception as e:
            logger.error(f"Failed to log progress: {str(e)}")


class DocumentExportService:
    """Service for generating PDF and Word documents from meeting notes"""
    
    def __init__(self):
        pass
    
    def generate_pdf(self, meeting) -> bytes:
        """Generate PDF document from meeting notes"""
        try:
            from reportlab.lib.pagesizes import letter, A4
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            from reportlab.lib import colors
            from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY
            from io import BytesIO
            import json
            
            buffer = BytesIO()
            doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=72, leftMargin=72,
                                  topMargin=72, bottomMargin=18)
            
            # Container for the 'Flowable' objects
            elements = []
            
            # Define styles
            styles = getSampleStyleSheet()
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=20,
                spaceAfter=30,
                alignment=TA_CENTER,
                textColor=colors.darkblue
            )
            
            heading_style = ParagraphStyle(
                'CustomHeading',
                parent=styles['Heading2'],
                fontSize=14,
                spaceAfter=12,
                spaceBefore=20,
                textColor=colors.darkblue
            )
            
            normal_style = ParagraphStyle(
                'CustomNormal',
                parent=styles['Normal'],
                fontSize=11,
                spaceAfter=12,
                alignment=TA_JUSTIFY
            )
            
            # Title
            title = Paragraph(f"Meeting Notes: {meeting.title}", title_style)
            elements.append(title)
            elements.append(Spacer(1, 12))
            
            # Meeting Info Table
            meeting_info = [
                ['Meeting ID:', str(meeting.id)],
                ['Date:', meeting.created_at.strftime('%B %d, %Y at %H:%M')],
                ['Language:', meeting.get_original_language_display()],
                ['Status:', meeting.get_status_display()],
            ]
            
            if meeting.processing_completed_at:
                processing_time = meeting.processing_completed_at - meeting.processing_started_at
                meeting_info.append(['Processing Time:', str(processing_time).split('.')[0]])
            
            info_table = Table(meeting_info, colWidths=[2*inch, 4*inch])
            info_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (0, -1), colors.lightgrey),
                ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
                ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 0), (-1, -1), 10),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
                ('GRID', (0, 0), (-1, -1), 1, colors.black)
            ]))
            
            elements.append(info_table)
            elements.append(Spacer(1, 20))
            
            # Executive Summary
            if meeting.executive_summary:
                elements.append(Paragraph("Executive Summary", heading_style))
                elements.append(Paragraph(meeting.executive_summary, normal_style))
                elements.append(Spacer(1, 12))
            
            # Key Points
            if meeting.key_points:
                elements.append(Paragraph("Key Discussion Points", heading_style))
                key_points_list = meeting.key_points.split('\n')
                for point in key_points_list:
                    if point.strip():
                        elements.append(Paragraph(f"• {point.strip()}", normal_style))
                elements.append(Spacer(1, 12))
            
            # Decisions Made
            if meeting.decisions:
                elements.append(Paragraph("Decisions Made", heading_style))
                decisions_list = meeting.decisions.split('\n')
                for decision in decisions_list:
                    if decision.strip():
                        elements.append(Paragraph(f"• {decision.strip()}", normal_style))
                elements.append(Spacer(1, 12))
            
            # Action Items
            if meeting.action_items:
                elements.append(Paragraph("Action Items", heading_style))
                action_items_list = meeting.action_items.split('\n')
                for item in action_items_list:
                    if item.strip():
                        elements.append(Paragraph(f"• {item.strip()}", normal_style))
                elements.append(Spacer(1, 12))
            
            # Sentiment Analysis
            if meeting.sentiment_analysis:
                try:
                    sentiment_data = json.loads(meeting.sentiment_analysis)
                    elements.append(Paragraph("Sentiment Analysis", heading_style))
                    
                    elements.append(Paragraph(f"<b>Overall Tone:</b> {sentiment_data.get('overall_tone', 'N/A').title()}", normal_style))
                    elements.append(Paragraph(f"<b>Engagement Level:</b> {sentiment_data.get('engagement_level', 'N/A').title()}", normal_style))
                    elements.append(Paragraph(f"<b>Confidence Level:</b> {sentiment_data.get('confidence_level', 'N/A').title()}", normal_style))
                    
                    if sentiment_data.get('analysis_summary'):
                        elements.append(Paragraph(f"<b>Analysis:</b> {sentiment_data.get('analysis_summary')}", normal_style))
                    
                    elements.append(Spacer(1, 12))
                except json.JSONDecodeError:
                    pass
            
            # Full Transcript
            if meeting.meeting_notes:
                elements.append(Paragraph("Complete Meeting Transcript", heading_style))
                # Split transcript into smaller paragraphs for better formatting
                transcript_paragraphs = meeting.meeting_notes.split('\n\n')
                for para in transcript_paragraphs:
                    if para.strip():
                        elements.append(Paragraph(para.strip(), normal_style))
                        elements.append(Spacer(1, 6))
            
            # Build PDF
            doc.build(elements)
            pdf = buffer.getvalue()
            buffer.close()
            
            return pdf
            
        except Exception as e:
            logger.error(f"PDF generation failed: {str(e)}")
            raise Exception(f"PDF generation failed: {str(e)}")
    
    def generate_word(self, meeting) -> bytes:
        """Generate Word document from meeting notes"""
        try:
            from docx import Document
            from docx.shared import Inches
            from docx.enum.text import WD_ALIGN_PARAGRAPH
            from docx.shared import RGBColor
            from io import BytesIO
            import json
            
            doc = Document()
            
            # Title
            title = doc.add_heading(f"Meeting Notes: {meeting.title}", 0)
            title.alignment = WD_ALIGN_PARAGRAPH.CENTER
            
            # Meeting Information
            doc.add_heading('Meeting Information', level=1)
            
            info_table = doc.add_table(rows=4, cols=2)
            info_table.style = 'Table Grid'
            
            info_data = [
                ('Meeting ID', str(meeting.id)),
                ('Date', meeting.created_at.strftime('%B %d, %Y at %H:%M')),
                ('Language', meeting.get_original_language_display()),
                ('Status', meeting.get_status_display()),
            ]
            
            for i, (label, value) in enumerate(info_data):
                info_table.cell(i, 0).text = label
                info_table.cell(i, 1).text = value
                # Make labels bold
                info_table.cell(i, 0).paragraphs[0].runs[0].bold = True
            
            # Executive Summary
            if meeting.executive_summary:
                doc.add_heading('Executive Summary', level=1)
                doc.add_paragraph(meeting.executive_summary)
            
            # Key Points
            if meeting.key_points:
                doc.add_heading('Key Discussion Points', level=1)
                key_points_list = meeting.key_points.split('\n')
                for point in key_points_list:
                    if point.strip():
                        p = doc.add_paragraph(point.strip(), style='List Bullet')
            
            # Decisions Made
            if meeting.decisions:
                doc.add_heading('Decisions Made', level=1)
                decisions_list = meeting.decisions.split('\n')
                for decision in decisions_list:
                    if decision.strip():
                        p = doc.add_paragraph(decision.strip(), style='List Bullet')
            
            # Action Items
            if meeting.action_items:
                doc.add_heading('Action Items', level=1)
                action_items_list = meeting.action_items.split('\n')
                for item in action_items_list:
                    if item.strip():
                        p = doc.add_paragraph(item.strip(), style='List Bullet')
            
            # Sentiment Analysis
            if meeting.sentiment_analysis:
                try:
                    sentiment_data = json.loads(meeting.sentiment_analysis)
                    doc.add_heading('Sentiment Analysis', level=1)
                    
                    doc.add_paragraph(f"Overall Tone: {sentiment_data.get('overall_tone', 'N/A').title()}")
                    doc.add_paragraph(f"Engagement Level: {sentiment_data.get('engagement_level', 'N/A').title()}")
                    doc.add_paragraph(f"Confidence Level: {sentiment_data.get('confidence_level', 'N/A').title()}")
                    
                    if sentiment_data.get('analysis_summary'):
                        doc.add_paragraph(f"Analysis: {sentiment_data.get('analysis_summary')}")
                        
                except json.JSONDecodeError:
                    pass
            
            # Full Transcript
            if meeting.meeting_notes:
                doc.add_heading('Complete Meeting Transcript', level=1)
                doc.add_paragraph(meeting.meeting_notes)
            
            # Save to BytesIO
            buffer = BytesIO()
            doc.save(buffer)
            word_doc = buffer.getvalue()
            buffer.close()
            
            return word_doc
            
        except Exception as e:
            logger.error(f"Word document generation failed: {str(e)}")
            raise Exception(f"Word document generation failed: {str(e)}")


class MeetingProcessorService:
    """Main service that orchestrates the entire processing pipeline"""
    
    def __init__(self):
        self.speech_service = GeminiSpeechToTextService()
        self.translation_service = TranslationService()
        self.optimization_service = TextOptimizationService()
        self.notes_service = MeetingNotesService()
    
    def _update_progress(self, meeting_id: str, progress: int, status: str = None, message: str = None):
        """Helper method to update meeting progress and log"""
        try:
            meeting = Meeting.objects.get(id=meeting_id)
            meeting.progress_percentage = progress
            if status:
                meeting.status = status
            meeting.save()
            
            if message:
                ProcessingLog.objects.create(
                    meeting=meeting,
                    step=status or meeting.status,
                    message=message
                )
        except Exception as e:
            logger.error(f"Failed to update progress for meeting {meeting_id}: {str(e)}")

    def process_meeting(self, meeting_id: str) -> Dict[str, Any]:
        """
        Process a meeting through the complete pipeline with detailed progress tracking
        
        Args:
            meeting_id: ID of the meeting to process
            
        Returns:
            Dictionary with processing results
        """
        try:
            # Get meeting object
            meeting = Meeting.objects.get(id=meeting_id)
            
            # Update status and start processing
            meeting.status = 'transcribing'
            meeting.progress_percentage = 5
            meeting.processing_started_at = timezone.now()
            meeting.save()
            
            ProcessingLog.objects.create(
                meeting=meeting,
                step="processing_start",
                message="Starting complete meeting processing pipeline"
            )
            
            # Step 1: Speech-to-Text (5% -> 35%)
            self._update_progress(meeting_id, 10, message="Initializing speech-to-text service")
            audio_path = meeting.audio_file.path
            self._update_progress(meeting_id, 15, message="Uploading audio file to Gemini AI")
            
            raw_transcript = self.speech_service.transcribe_audio(audio_path, str(meeting.id))
            
            meeting.raw_transcript = raw_transcript
            self._update_progress(meeting_id, 35, 'translating', "Speech-to-text transcription completed")
            
            # Step 2: Translation (35% -> 55%)
            self._update_progress(meeting_id, 40, message="Analyzing text language and preparing translation")
            
            translated_transcript = self.translation_service.translate_to_english(
                raw_transcript, 
                meeting.original_language, 
                str(meeting.id)
            )
            
            meeting.translated_transcript = translated_transcript
            self._update_progress(meeting_id, 55, 'optimizing', "Translation completed successfully")
            
            # Step 3: Text Optimization (55% -> 75%)
            self._update_progress(meeting_id, 60, message="Preparing text for optimization")
            
            optimized_transcript = self.optimization_service.optimize_text(
                translated_transcript, 
                str(meeting.id)
            )
            
            meeting.optimized_transcript = optimized_transcript
            self._update_progress(meeting_id, 75, 'generating', "Text optimization completed")
            
            # Step 4: Generate Meeting Notes (75% -> 95%)
            self._update_progress(meeting_id, 80, message="Generating executive summary and key points")
            notes_data = self.notes_service.generate_meeting_notes(optimized_transcript, str(meeting.id))
            
            # Store structured meeting notes in database
            self._update_progress(meeting_id, 90, message="Storing meeting notes and analysis")
            
            meeting.meeting_notes = optimized_transcript  # Keep the full transcript
            meeting.executive_summary = notes_data.get('executive_summary', '')
            
            # Safely convert lists to strings, handling both strings and dictionaries
            def safe_join_list(data_list, separator='\n'):
                """Safely join a list, converting any non-string items to strings"""
                if not isinstance(data_list, list):
                    return str(data_list) if data_list else ''
                
                safe_items = []
                for item in data_list:
                    if isinstance(item, str):
                        safe_items.append(item)
                    elif isinstance(item, dict):
                        # Convert dictionary to a readable string
                        safe_items.append(str(item))
                    else:
                        safe_items.append(str(item))
                
                return separator.join(safe_items)
            
            meeting.key_points = safe_join_list(notes_data.get('key_points', []))
            meeting.action_items = safe_join_list(notes_data.get('action_items', []))
            meeting.decisions = safe_join_list(notes_data.get('decisions_made', []))
            
            # Store sentiment analysis as JSON string
            import json
            meeting.sentiment_analysis = json.dumps(notes_data.get('sentiment_analysis', {}))
            
            self._update_progress(meeting_id, 95, message="Finalizing meeting analysis")
            
            meeting.status = 'completed'
            meeting.progress_percentage = 100
            meeting.processing_completed_at = timezone.now()
            meeting.save()
            
            ProcessingLog.objects.create(
                meeting=meeting,
                step="processing_complete",
                message="Meeting processing completed successfully"
            )
            
            return {
                'success': True,
                'meeting_id': str(meeting.id),
                'transcript_length': len(raw_transcript),
                'optimized_length': len(optimized_transcript)
            }
            
        except Exception as e:
            error_msg = f"Meeting processing failed: {str(e)}"
            logger.error(f"Processing error for meeting {meeting_id}: {error_msg}")
            logger.error(f"Error type: {type(e).__name__}")
            
            # Log the stack trace for debugging
            import traceback
            logger.error(f"Stack trace: {traceback.format_exc()}")
            
            # Update meeting with error status
            try:
                meeting = Meeting.objects.get(id=meeting_id)
                meeting.status = 'failed'
                meeting.error_message = error_msg
                meeting.save()
                
                ProcessingLog.objects.create(
                    meeting=meeting,
                    step="processing_error",
                    message=f"Error: {error_msg} (Type: {type(e).__name__})",
                    is_error=True
                )
            except Exception as log_error:
                logger.error(f"Failed to log processing error: {str(log_error)}")
            
            return {
                'success': False,
                'error': error_msg
            }
    
