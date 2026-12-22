# Calligraphy ayah experiment

This experiment is isolated from the production renderer. It does not publish videos, mark ayat as used, or alter production workflows.

## Local preview

From the repository root, with dependencies from `requirements.txt` installed:

```powershell
python scripts/render_calligraphy_preview.py
```

The script randomly selects an eligible unused ayah, one configured reciter, a palette, and an ornament, then writes `previews/calligraphy_preview.mp4`. The production `QuranScene` and publishing workflows remain unchanged.
