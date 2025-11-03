# Audio Transcription Web App

A simple local web app that converts audio files to text using OpenAI Whisper. Works completely offline after setup.

## What it does

Upload audio files (.opus, .m4a, .ogg, .mp3, .wav) and get accurate text transcriptions. Great for voice notes, meetings, lectures, or any audio content.

## Quick setup

```bash
python3 install.py
```

This installs everything you need. Then run:

```bash
python app.py
```

Open your browser to http://localhost:5001

## Manual setup

If you prefer to set it up yourself:

1. Make sure you have Python 3.8+ and FFmpeg installed
2. Create a virtual environment: `python3 -m venv venv`
3. Activate it: `source venv/bin/activate` (Linux/Mac) or `venv\Scripts\activate` (Windows)
4. Install dependencies: `pip install -r requirements.txt`
5. Run the app: `python app.py`

## How to use

1. Choose a Whisper model (medium is recommended for best balance of speed and accuracy)
2. Drag and drop audio files onto the page or click to browse
3. Click "Start Transcription" and wait
4. Copy the text or export it in different formats

## Models explained

- **tiny**: Fastest, least accurate
- **base**: Good for quick transcriptions
- **small**: Balanced option
- **medium**: Best overall choice (recommended)
- **large**: Most accurate, slower

The first time you use a model, it downloads automatically (requires internet). After that, everything works offline.

## Troubleshooting

**FFmpeg not found**: Install FFmpeg first. On Mac: `brew install ffmpeg`. On Ubuntu: `sudo apt install ffmpeg`.

**Out of memory**: Try a smaller model like "small" or "base".

**Slow transcription**: Use "tiny" or "base" model for faster processing.

**Poor accuracy**: Use "medium" or "large" model, ensure good audio quality, and select the correct language.

## Privacy

Everything runs on your computer. No data is sent anywhere. Audio files are automatically deleted after processing.

## File limits

- Maximum 25MB per file
- Supports common audio formats
- Can process multiple files at once

## Technical details

Built with Flask (Python), OpenAI Whisper for transcription, and FFmpeg for audio processing. Uses SQLite to store transcription history.

### v1.0.0 (Current)
- Initial release with full feature set
Your transcriptions are saved locally and can be exported as text files, JSON, or SRT subtitle format.

---

**Quick Start:** `./start_app.sh` → Open `http://localhost:5001`