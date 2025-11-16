import os
import sqlite3
import logging
from datetime import datetime
from flask import Flask, request, render_template, jsonify, send_from_directory, Response
from werkzeug.utils import secure_filename
import whisper
import ffmpeg
import tempfile
import json
import torch
import threading
import time
import uuid

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-change-this'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 25 * 1024 * 1024  # 25MB max file size

# Logging setup
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Reduce werkzeug logging verbosity
logging.getLogger('werkzeug').setLevel(logging.WARNING)

# Allowed file extensions
ALLOWED_EXTENSIONS = {'.opus', '.m4a', '.ogg', '.mp3', '.wav'}

# Global variable to cache the Whisper model
whisper_model = None
current_model_size = "medium"

# Progress tracking
progress_sessions = {}

class ProgressTracker:
    def __init__(self, session_id):
        self.session_id = session_id
        self.progress = 0
        self.message = "Starting..."
        self.total_files = 0
        self.current_file = 0
        self.current_filename = ""
        
    def update(self, progress, message, current_file=None, filename=None):
        self.progress = progress
        self.message = message
        if current_file is not None:
            self.current_file = current_file
        if filename:
            self.current_filename = filename

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and \
           os.path.splitext(filename)[1].lower() in ALLOWED_EXTENSIONS

def init_database():
    """Initialize SQLite database for transcription history"""
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transcriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            original_text TEXT NOT NULL,
            model_used TEXT NOT NULL,
            confidence_score REAL,
            processing_time REAL,
            file_size INTEGER,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    ''')
    
    # Insert default settings
    cursor.execute('INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)', 
                   ('default_model', 'medium'))
    cursor.execute('INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)', 
                   ('auto_language_detection', 'true'))
    
    conn.commit()
    conn.close()

def load_whisper_model(model_size="medium"):
    """Load Whisper model with caching"""
    global whisper_model, current_model_size
    
    if whisper_model is None or current_model_size != model_size:
        logger.info(f"Loading Whisper model: {model_size}")
        try:
            whisper_model = whisper.load_model(model_size, download_root="models")
            current_model_size = model_size
            logger.info(f"Successfully loaded Whisper model: {model_size}")
        except Exception as e:
            logger.error(f"Error loading Whisper model: {str(e)}")
            raise e
    
    return whisper_model

def convert_audio_format(input_path, output_path):
    """Convert audio to WAV format using FFmpeg with optimizations"""
    try:
        (
            ffmpeg
            .input(input_path)
            .output(
                output_path, 
                acodec='pcm_s16le',  # 16-bit PCM
                ac=1,                # Mono channel for speed
                ar='16000',          # 16kHz sample rate (Whisper's native)
                af='highpass=f=80,lowpass=f=8000'  # Filter noise frequencies
            )
            .overwrite_output()
            .run(quiet=True, cmd='ffmpeg')
        )
        return True
    except Exception as e:
        logger.error(f"Error converting audio: {str(e)}")
        return False

def transcribe_audio(file_path, model_size="medium", language=None, progress_tracker=None):
    """Transcribe audio file using Whisper with optimizations and progress tracking"""
    try:
        if progress_tracker:
            progress_tracker.update(10, "Loading Whisper model...")
        
        # Load model
        model = load_whisper_model(model_size)
        
        if progress_tracker:
            progress_tracker.update(20, "Converting audio format...")
        
        # Create temporary WAV file
        with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as temp_wav:
            temp_wav_path = temp_wav.name
        
        # Convert audio to WAV format
        if not convert_audio_format(file_path, temp_wav_path):
            raise Exception("Failed to convert audio format")
        
        if progress_tracker:
            progress_tracker.update(30, "Starting transcription...")
        
        # Transcribe with optimizations
        start_time = datetime.now()
        
        # Optimized parameters for speed and accuracy
        transcribe_options = {
            'verbose': False,
            'fp16': torch.cuda.is_available(),  # Only use FP16 on GPU
            'no_speech_threshold': 0.6,  # Better silence detection
            'temperature': 0.0,  # Deterministic output for better accuracy
            'compression_ratio_threshold': 2.4,  # Better quality detection
            'logprob_threshold': -1.0,  # Better confidence scoring
            'condition_on_previous_text': True,  # Better context awareness
            'initial_prompt': 'Um, you know, like, actually, so, okay, right.'  # Handle filler words
        }
        
        if language:
            transcribe_options['language'] = language
        
        if progress_tracker:
            progress_tracker.update(40, "Processing audio with Whisper...")
        
        result = model.transcribe(temp_wav_path, **transcribe_options)
        
        if progress_tracker:
            progress_tracker.update(80, "Processing results...")
        
        end_time = datetime.now()
        processing_time = (end_time - start_time).total_seconds()
        
        # Clean up temporary file
        os.unlink(temp_wav_path)
        
        # Extract transcription details with improved confidence calculation
        transcription = {
            'text': result['text'].strip(),
            'language': result.get('language', 'unknown'),
            'segments': result.get('segments', []),
            'processing_time': processing_time
        }
        
        # Calculate average confidence using multiple metrics
        if result.get('segments'):
            confidence_scores = []
            for seg in result['segments']:
                # Use both no_speech_prob and avg_logprob for better confidence
                no_speech_prob = seg.get('no_speech_prob', 0.5)
                avg_logprob = seg.get('avg_logprob', -1.0)
                
                # Convert logprob to confidence (higher logprob = better)
                logprob_confidence = min(1.0, max(0.0, (avg_logprob + 1.0)))
                speech_confidence = 1 - no_speech_prob
                
                # Weighted combination of both metrics
                combined_confidence = (speech_confidence * 0.7) + (logprob_confidence * 0.3)
                confidence_scores.append(combined_confidence)
            
            transcription['confidence'] = sum(confidence_scores) / len(confidence_scores)
        else:
            transcription['confidence'] = None
        
        if progress_tracker:
            progress_tracker.update(90, "Finalizing...")
        
        return transcription
        
    except Exception as e:
        logger.error(f"Error transcribing audio: {str(e)}")
        raise e

def save_transcription(filename, transcription, model_used, file_size):
    """Save transcription to database"""
    try:
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO transcriptions 
            (filename, original_text, model_used, confidence_score, processing_time, file_size)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (
            filename,
            transcription['text'],
            model_used,
            transcription.get('confidence'),
            transcription['processing_time'],
            file_size
        ))
        
        conn.commit()
        transcription_id = cursor.lastrowid
        conn.close()
        
        return transcription_id
        
    except Exception as e:
        logger.error(f"Error saving transcription: {str(e)}")
        return None

@app.route('/')
def index():
    """Main page"""
    return render_template('index.html')

@app.route('/progress/<session_id>')
def get_progress(session_id):
    """Server-sent events endpoint for real-time progress updates"""
    def generate():
        while session_id in progress_sessions:
            tracker = progress_sessions[session_id]
            data = {
                'progress': tracker.progress,
                'message': tracker.message,
                'current_file': tracker.current_file,
                'total_files': tracker.total_files,
                'current_filename': tracker.current_filename
            }
            yield f"data: {json.dumps(data)}\n\n"
            
            if tracker.progress >= 100:
                # Clean up session after completion
                del progress_sessions[session_id]
                break
                
            time.sleep(0.5)  # Update every 500ms
    
    return Response(generate(), mimetype='text/plain')

@app.route('/upload', methods=['POST'])
def upload_file():
    """Handle file upload and transcription with progress tracking"""
    try:
        if 'files' not in request.files:
            return jsonify({'error': 'No files provided'}), 400
        
        files = request.files.getlist('files')
        model_size = request.form.get('model_size', 'medium')
        language = request.form.get('language', None)
        
        if not files or all(file.filename == '' for file in files):
            return jsonify({'error': 'No files selected'}), 400
        
        # Create progress tracking session
        session_id = str(uuid.uuid4())
        progress_tracker = ProgressTracker(session_id)
        progress_tracker.total_files = len(files)
        progress_sessions[session_id] = progress_tracker
        
        def process_files():
            results = []
            
            for file_index, file in enumerate(files):
                progress_tracker.current_file = file_index + 1
                progress_tracker.current_filename = file.filename
                
                if file and allowed_file(file.filename):
                    filename = secure_filename(file.filename)
                    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                    filename = f"{timestamp}_{filename}"
                    file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                    
                    try:
                        # Update progress for file upload
                        base_progress = (file_index / len(files)) * 100
                        progress_tracker.update(base_progress, f"Processing {file.filename}...")
                        
                        # Save uploaded file
                        file.save(file_path)
                        file_size = os.path.getsize(file_path)
                        
                        # Transcribe audio with progress tracking
                        transcription = transcribe_audio(file_path, model_size, language, progress_tracker)
                        
                        # Save to database
                        transcription_id = save_transcription(
                            file.filename, transcription, model_size, file_size
                        )
                        
                        result = {
                            'id': transcription_id,
                            'filename': file.filename,
                            'text': transcription['text'],
                            'language': transcription['language'],
                            'confidence': transcription.get('confidence'),
                            'processing_time': transcription['processing_time'],
                            'segments': transcription.get('segments', [])
                        }
                        
                        results.append(result)
                        
                    except Exception as e:
                        logger.error(f"Error processing {file.filename}: {str(e)}")
                        results.append({
                            'filename': file.filename,
                            'error': str(e)
                        })
                    
                    finally:
                        # Clean up uploaded file
                        if os.path.exists(file_path):
                            os.remove(file_path)
                
                else:
                    results.append({
                        'filename': file.filename,
                        'error': 'File type not supported'
                    })
            
            # Mark as complete
            progress_tracker.update(100, "All files processed!")
            
            return results
        
        # Process files in background thread
        results = process_files()
        
        return jsonify({'session_id': session_id, 'results': results})
        
    except Exception as e:
        logger.error(f"Error in upload endpoint: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/history')
def get_history():
    """Get transcription history"""
    try:
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, filename, original_text, model_used, confidence_score, 
                   processing_time, file_size, timestamp
            FROM transcriptions 
            ORDER BY timestamp DESC 
            LIMIT 50
        ''')
        
        rows = cursor.fetchall()
        conn.close()
        
        history = []
        for row in rows:
            history.append({
                'id': row[0],
                'filename': row[1],
                'text': row[2],
                'model_used': row[3],
                'confidence': row[4],
                'processing_time': row[5],
                'file_size': row[6],
                'timestamp': row[7]
            })
        
        return jsonify({'history': history})
        
    except Exception as e:
        logger.error(f"Error getting history: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/export/<int:transcription_id>/<format>')
def export_transcription(transcription_id, format):
    """Export transcription in different formats"""
    try:
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT filename, original_text, timestamp
            FROM transcriptions 
            WHERE id = ?
        ''', (transcription_id,))
        
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return jsonify({'error': 'Transcription not found'}), 404
        
        filename, text, timestamp = row
        base_name = os.path.splitext(filename)[0]
        
        if format == 'txt':
            content = text
            mimetype = 'text/plain'
            extension = 'txt'
        elif format == 'json':
            content = json.dumps({
                'filename': filename,
                'text': text,
                'timestamp': timestamp
            }, indent=2)
            mimetype = 'application/json'
            extension = 'json'
        elif format == 'srt':
            # Simple SRT format (would need segment timing for proper SRT)
            content = f"1\n00:00:00,000 --> 00:01:00,000\n{text}\n"
            mimetype = 'text/plain'
            extension = 'srt'
        else:
            return jsonify({'error': 'Unsupported format'}), 400
        
        # Save to temporary file for download
        temp_filename = f"{base_name}_transcription.{extension}"
        temp_path = os.path.join(app.config['UPLOAD_FOLDER'], temp_filename)
        
        with open(temp_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        return send_from_directory(
            app.config['UPLOAD_FOLDER'], 
            temp_filename, 
            as_attachment=True,
            mimetype=mimetype
        )
        
    except Exception as e:
        logger.error(f"Error exporting transcription: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/models')
def get_available_models():
    """Get available Whisper models"""
    models = ['tiny', 'base', 'small', 'medium', 'large']
    return jsonify({'models': models})

@app.route('/delete-history', methods=['DELETE'])
def delete_all_history():
    """Delete all transcription history"""
    try:
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM transcriptions')
        
        conn.commit()
        conn.close()
        
        logger.info("All transcription history deleted")
        return jsonify({'message': 'All history deleted successfully'})
        
    except Exception as e:
        logger.error(f"Error deleting history: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/delete-history/<int:transcription_id>', methods=['DELETE'])
def delete_individual_history(transcription_id):
    """Delete individual transcription from history"""
    try:
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM transcriptions WHERE id = ?', (transcription_id,))
        
        if cursor.rowcount == 0:
            conn.close()
            return jsonify({'error': 'Transcription not found'}), 404
        
        conn.commit()
        conn.close()
        
        logger.info(f"Transcription {transcription_id} deleted")
        return jsonify({'message': 'Transcription deleted successfully'})
        
    except Exception as e:
        logger.error(f"Error deleting transcription {transcription_id}: {str(e)}")
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    # Create necessary directories
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs('models', exist_ok=True)
    
    # Initialize database
    init_database()
    
    # Run the app
    logger.info("Starting Audio Transcription Web App")
    app.run(debug=True, host='0.0.0.0', port=5001)