"""Small, safe patch for the Antigravity animation plugin so ReelCraft's Italian videos get captions in sync.

The plugin's caption timing (voice_sync.py) uses Whisper's English-only model. This lets ReelCraft ask for the
multilingual model when a video is not in English (REELCRAFT_ASR_LANG=it). English videos are unchanged.
Running it twice is harmless; a backup (voice_sync.py.orig) is kept the first time.
"""
import shutil
import sys
from pathlib import Path

VOICE_SYNC = (Path.home() / '.gemini' / 'config' / 'plugins' / 'antigravity-animation-skill'
              / 'skills' / 'kinetic-story-director' / 'scripts' / 'voice_sync.py')

MODEL_OLD = '    model = WhisperModel("base.en", device=device, compute_type=compute_type)\n'
MODEL_NEW = ('    # Language of the narration: English by default; ReelCraft sets REELCRAFT_ASR_LANG (e.g. "it") for other\n'
             '    # languages, which needs the multilingual model and no English prompt.\n'
             '    asr_lang = (os.environ.get("REELCRAFT_ASR_LANG") or "en").strip().lower()\n'
             '    model = WhisperModel("base.en" if asr_lang == "en" else "base", device=device, compute_type=compute_type)\n')
CALL_OLD = '    segs, _ = model.transcribe(audio_16k, word_timestamps=True, initial_prompt="2 AM, amygdala")\n'
CALL_NEW = ('    if asr_lang == "en":\n'
            '        segs, _ = model.transcribe(audio_16k, word_timestamps=True, initial_prompt="2 AM, amygdala")\n'
            '    else:\n'
            '        segs, _ = model.transcribe(audio_16k, word_timestamps=True, language=asr_lang)\n')


def main():
    if not VOICE_SYNC.is_file():
        print(f'Plugin not found at {VOICE_SYNC.parent}. Install the plugin first (see INSTALL.md).')
        return 1
    text = VOICE_SYNC.read_text(encoding='utf-8')
    if 'REELCRAFT_ASR_LANG' in text:
        print('Plugin already patched for Italian captions.')
        return 0
    if MODEL_OLD not in text or CALL_OLD not in text:
        print('The plugin has changed upstream, so the Italian caption patch was skipped. '
              'Everything else works; Italian captions may drift a little.')
        return 0
    backup = VOICE_SYNC.with_suffix('.py.orig')
    if not backup.exists():
        shutil.copy2(VOICE_SYNC, backup)
    text = text.replace(MODEL_OLD, MODEL_NEW, 1).replace(CALL_OLD, CALL_NEW, 1)
    VOICE_SYNC.write_text(text, encoding='utf-8', newline='')
    print('Patched the plugin for Italian captions.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
