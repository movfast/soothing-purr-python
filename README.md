# Soothing Purr

A Python script that synthesizes a cat purring sound in real time. Hold Shift to purr.

## How it works

The purr is generated purely from math — no audio files needed. It layers multiple sine wave tones (100-310 Hz) with 25 Hz amplitude modulation to create the rapid rumble of a cat's purr, combined with a slow breathing rhythm and a master volume wave for natural variation.

## Usage

1. Install dependencies:
   ```bash
   pip install numpy pygame
   ```

2. Run:
   ```bash
   python purr.py
   ```

3. A small window opens. **Hold Shift** to hear the purr. **Press Escape** or close the window to quit.

## Build standalone executable

To create a standalone binary (no Python required):

```bash
pip install pyinstaller
pyinstaller --onefile purr.py
```

The executable will be in `dist/`.

## Requirements

- Python 3.8+
- numpy
- pygame
