# Calligraphy ayah experiment

This experiment is isolated from the production renderer and publishing workflows.

## Data sources

- **MP3Quran API v4** supplies the selected recitation, the surah audio file, ayah boundaries, and word-level timing events.
- Word text is taken from the timing response when available, so the displayed positions match the timing positions. The local Quran text is only a fallback.
- The timing API is automatic; its documentation notes that small timing errors can occur.

## Local preview

From the repository root:

```powershell
$env:PYTHONPATH = (Get-Location).Path
python scripts/render_calligraphy_preview.py
```

The script chooses an unused ayah without modifying the used-ayah list, chooses a compatible recitation, clips the full-surah audio to that ayah, and reveals words at their supplied timestamps. It creates `previews/calligraphy_preview.mp4`.

No publishing occurs. The production renderer, production audio module, used-ayah state, and workflows are not modified.
