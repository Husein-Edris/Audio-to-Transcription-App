import os
import sqlite3
import logging
from datetime import datetime
from flask import Flask, request, render_template, jsonify, send_from_directory
from werkzeug.utils import secure_filename
import whisper
import tempfile
import json

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-change-this'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 25 * 1024 * 1024  # 25MB max file size

# Logging setup
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Allowed file extensions (limited to those that work without FFmpeg conversion)
ALLOWED_EXTENSIONS = {'.wav', '.mp3', '.m4a'}

# Global variable to cache the Whisper model
whisper_model = None
current_model_size = "medium"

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

def transcribe_audio(file_path, model_size="medium", language=None):
    """Transcribe audio file using Whisper (no FFmpeg conversion)"""
    try:
        # Load model
        model = load_whisper_model(model_size)
        
        # Transcribe directly (works for .wav, .mp3, .m4a)
        start_time = datetime.now()
        
        if language:
            result = model.transcribe(file_path, language=language)
        else:
            result = model.transcribe(file_path)
        
        end_time = datetime.now()
        processing_time = (end_time - start_time).total_seconds()
        
        # Extract transcription details
        transcription = {
            'text': result['text'].strip(),
            'language': result.get('language', 'unknown'),
            'segments': result.get('segments', []),
            'processing_time': processing_time
        }
        
        # Calculate average confidence if segments available
        if result.get('segments'):
            avg_confidence = sum(seg.get('no_speech_prob', 0) for seg in result['segments']) / len(result['segments'])
            transcription['confidence'] = 1 - avg_confidence  # Convert no_speech_prob to confidence
        else:
            transcription['confidence'] = None
        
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

@app.route('/upload', methods=['POST'])
def upload_file():
    """Handle file upload and transcription"""
    try:
        if 'files' not in request.files:
            return jsonify({'error': 'No files provided'}), 400
        
        files = request.files.getlist('files')
        model_size = request.form.get('model_size', 'medium')
        language = request.form.get('language', None)
        
        if not files or all(file.filename == '' for file in files):
            return jsonify({'error': 'No files selected'}), 400
        
        results = []
        
        for file in files:
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f"{timestamp}_{filename}"
                file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                
                # Save uploaded file
                file.save(file_path)
                file_size = os.path.getsize(file_path)
                
                try:
                    # Transcribe audio directly (no conversion needed)
                    transcription = transcribe_audio(file_path, model_size, language)
                    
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
                    'error': 'File type not supported (use .wav, .mp3, or .m4a)'
                })
        
        return jsonify({'results': results})
        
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

if __name__ == '__main__':
    # Create necessary directories
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs('models', exist_ok=True)
    
    # Initialize database
    init_database()
    
    # Run the app
    logger.info("Starting WhatsApp Audio Transcription Web App (No FFmpeg)")
    logger.info("Supported formats: .wav, .mp3, .m4a")
    logger.info("For .opus support, install FFmpeg and use app.py instead")
    app.run(debug=True, host='0.0.0.0', port=5001)