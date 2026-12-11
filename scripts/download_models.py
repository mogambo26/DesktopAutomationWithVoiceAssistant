"""One-time download of the offline speech model. Afterwards Sutradhar needs no internet for voice.

    python scripts/download_models.py small      # tiny | base | small | medium
"""
import sys

size = sys.argv[1] if len(sys.argv) > 1 else "small"
print(f"Downloading Whisper '{size}' (cached for offline use)...")
from faster_whisper import WhisperModel

WhisperModel(size, device="cpu", compute_type="int8")
print("Done. Offline voice recognition is ready.")
