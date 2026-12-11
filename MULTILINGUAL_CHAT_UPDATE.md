# CareBridge 9.5 – multilingual Care Assistant patch

**For the complete CareBridge 9.4 project only.** The scanner, resident preferences, existing database and installed virtual environment are retained. No new Python dependencies, paid APIs, Ollama, model downloads or GPU are needed.

## Install on Windows
1. Stop the running CareBridge server (Ctrl+C in its terminal).
2. Back up your existing project folder, particularly the `data` directory. Keep the backup private.
3. Extract this ZIP. Copy its contents into the existing `CareBridge_9_India` project directory (the one containing `app.py` and `start.bat`). Merge `static` and `tests` with the existing folders. Choose **Replace the files in the destination** when asked. Do not delete the existing folders. The patch includes no database or installed packages.
4. Start `start.bat` or `start_phone_demo.bat` as usual. Refresh the browser; use Ctrl+F5 on Windows if it still shows the old chatbot.
5. Sign in as administrator, doctor or caregiver and open **Care assistant**. Pick a language using the existing language dropdown. The suggested questions, introduction and replies use the chosen language. A question typed in a supported native script can also select its response language automatically. The existing bilingual display preference adds an English copy of replies where applicable.

## Example queries
- English: Which medicines need restocking?
- Kannada: ಯಾವ ಔಷಧಿಗಳನ್ನು ಮರುಪೂರಣ ಮಾಡಬೇಕು?
- Hindi: किन दवाओं का स्टॉक बढ़ाना है?
- Mixed: Lakshmi Rao ಇಂದಿನ ಔಷಧಿ ವೇಳಾಪಟ್ಟಿ ಏನು?

## Scope
English, Hindi, Kannada, Tamil, Telugu, Malayalam, Marathi, Bengali and Gujarati. Supports existing categories: projected stock shortages, today's medication schedule, overdue/missed/pending records, expired and expiring batches, weekly summaries and documented gap risk. Language selection/detection uses script and keyword rules; Hindi and Marathi share a script and can be ambiguous, so select the desired interface language for ambiguous input. English operational keywords can be mixed with supported native-script questions. Use resident and medicine names as stored in the database (or room number); automatic name transliteration and arbitrary romanized Indian-language queries are not supported. Unknown queries may require using suggested questions. Names, strengths, dates and record values are preserved; draft translations should be reviewed by native speakers. This is not a generative AI chatbot and cannot provide medical advice. Family accounts remain read-only and cannot access the staff chatbot. The risk indicator is a documented-dose gap heuristic, not a clinical prediction.

## Optional tests
Run ` .\.venv\Scripts\python.exe -m unittest discover -s tests -p test_multilingual_chat.py -v ` from PowerShell in the project root. Test cases use temporary fictional databases. The Chromium test harness is optional and requires Playwright and Chromium (not required to run CareBridge).

## Patch contents
- `app.py` (chat route and compatibility wrapper)
- `multilingual_chat.py` (multilingual intent recognition and localized responses)
- `chat_languages.json` (language packs)
- `static/app.js` and `static/i18n.js` (chat UI)
- `Dockerfile` (includes new source files in the container; optional deployment only)
- `tests/test_multilingual_chat.py` and `tests/browser_multilingual_chat.py`

If you maintain local source modifications, compare the changed files before replacing them. Restore backed-up source files to roll back. No database migration is required.
