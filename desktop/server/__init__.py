"""The LAN server: the app that also serves desktop/web (app.py), JSON API v1 (api.py), and the backend behind it,
wired together in context.py: drafts.py, jobs.py, library.py, samples.py, speech.py and assets.py.

May import desktop.core, desktop.ocr and desktop.tts; nothing imports it (D-033). Start it with `epub2ear-server`.
"""
