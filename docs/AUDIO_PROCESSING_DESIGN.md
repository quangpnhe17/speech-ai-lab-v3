# Audio Processing Design (V3)

```
Input (mic AudioWorklet 16 kHz PCM16 frames | upload → FFmpeg 16 kHz mono WAV | dataset WAV)
 → persistence (original kept; live: audio.pcm → original.wav)
 → preprocessing (optional, in-memory copy): DC · high-pass · peak/RMS normalization      app/audio/preprocess.py
 → segmentation                                                                         app/audio/segmentation.py
     file:  full · fixed · adaptive (V2, alias "vad") · overlap · silence · silero_vad · hybrid
     live:  endpoint (default) · adaptive (V2) · fixed                                    app/recording/session.py
 → engine (provider registry, bounded local/cloud pools)
```

* Terms: audio frame (100 ms transport) ≠ inference chunk ≠ speech segment ≠ text segment.
* Every chunk carries `cut_reason` = `pause` | `forced` | `end`; chunks cover the audio contiguously (or with overlap).
* VAD (`app/audio/vad.py`): energy detector with an adaptive noise floor (10th percentile frame dB + 10 dB margin, absolute
  floor −55 dBFS) or Silero VAD 6.3 (CPU, locked, loaded lazily). Falls back to energy when Silero is absent and records the
  detector actually used.
* Live endpointing checks every ~200 ms: speech seen since the segment start (shared per-100 ms speech flags) and the last
  `min_pause_s` (0.6 s) is non-speech → cut at the middle of the pause; `max_segment_s` (20 s) → forced quiet cut.
* Silent chunks are not sent to the engine (`skip_silence`), but their audio stays in the recording.
* Configuration of every stage is stored with each transcription/benchmark run (`pipeline.json`, `configuration.json`).
