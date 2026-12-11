"""Conversation segmentation: start a new line where the speaker changes (no speaker names, no identification).

  audio --> speaker-turn detector (Sortformer streaming, frame speaker activity) --> turn change points
  ASR words/segments (+ timestamps) --> aligned to change points --> turns --> formatted conversation text

The ASR transcript (raw_text / processed_text) is never modified: a conversation is the SAME tokens regrouped into
turns, so WER/CER computed on either text are identical by construction (checked at runtime, see ``align``).
"""
