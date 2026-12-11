---
name: wake-word-addition
description: How to add "Hey Sutradhar" wake word detection
metadata:
  type: project
---

## Adding "Hey Sutradhar" Wake Word Detection

The current system uses `openwakeword` with the `"hey_jarvis"` model by default. To add "Hey Sutradhar" support, you need a trained/wake word model.

### Options

#### 1. Train Your Own Model (Recommended)

Use `openwakeword`'s training pipeline or export from `Picovoice/Porcupine`. You'll need:

- Positive audio samples of "Hey Sutradhar" (various speakers, accents)
- Negative audio samples (background noise, other wake words, random speech)
- Training script or use Google's open-source wake word training

Example training command (if using openwakeword CLI):
```
openwakeword train \
  --data_dir ./data \
  --model_name sutradhar \
  --num_epochs 10
```

Then update `voice/keyword.py`:
```python
path = MODELS["hey_sutradhar"]["model_path"].replace(".tflite", ".onnx")
```

#### 2. Use Picovoice/Porcupine

Picovoice offers pre-trained wake word models including custom options:
- `picovoice porcupine init` to create custom model
- Requires Picovoice account and license
- More robust but not free

#### 3. Check Existing Models

List available models:
```python
from openwakeword import MODELS
print(list(MODELS.keys()))
# Common ones: hey_jarvis, google_assistant, alexa, computer, etc.
```

### Updating `voice/keyword.py`

After obtaining a `.onnx` model file for "Hey Sutradhar":

```python
def load():
    from openwakeword import MODELS
    from openwakeword.model import Model

    # Add to MODELS dict or use custom path
    path = MODELS.get("hey_sutradhar", {}).get(
        "model_path", 
        r"path\to\hey_sutradhar.onnx"
    )
    return Model(wakeword_models=[path], inference_framework="onnx")
```

### Integration

The `wait_for_keyword()` function doesn't need changes - it works with any ONNX model. Just update the `load()` function to point to your custom model.

### Troubleshooting

- **Model not found**: Ensure the `.onnx` file path is correct and accessible
- **Poor detection**: Collect more diverse audio samples for training
- **False positives**: Increase `THRESHOLD` in `keyword.py` (currently 0.55) or adjust `consecutive` count