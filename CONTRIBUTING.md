# Contributing to Acxon

Thanks for helping. Acxon is a small, free, non-commercial tool; please keep changes small and focused.

## Report a problem
Open an issue and include: Windows version, GPU model and driver version, what you did, what you expected, what happened,
and the relevant part of `data\logs\install.log` or `data\logs\voice.log`. **Remove personal paths and never attach voice
recordings of other people.**

## Suggest or send a change
- Keep the program dependency-free apart from the pinned packages in `requirements.lock.txt`.
- Anything specific to one AI model belongs in `app/ai.py` (chat assistants) or `app/engine.py` (voice); the rest of the app must not depend on a particular model.
- Assistants may only *propose* dubbing jobs. Nothing may be generated, deleted or changed without the user's action.
- Interface text: Chinese is the key in `app/static/i18n.js`; add the English text there when you add a string.
- Do not add models, voices, recordings or other people's software to the repository. List new third-party software in `THIRD_PARTY_NOTICES.md` with its license, and check that the license allows what the installer does.
- Test: run the installer or start the app, then `venv\Scripts\python.exe scripts\smoke_test.py manual`.

## Security
Report security problems privately to the repository owner rather than in a public issue. The app listens on `127.0.0.1` only; changes that widen that are not accepted.

## License
By contributing you agree your contribution is released under the MIT license in `LICENSE`.
