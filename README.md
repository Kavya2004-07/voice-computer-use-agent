# Voice computer-use agent

A desktop agent that listens to a spoken command, looks at the screen and clicks or types.

## Files

- `baseline.py`: typed command, sequential loop
- `voice_baseline.py`: voice command, sequential loop
- `live_stt_test.py`: live transcription test
- `concurrent_agent.py`: listens and captures the screen concurrently

## Setup (Windows, PowerShell)

    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    $env:GEMINI_API_KEY="your-key"
    .venv\Scripts\python concurrent_agent.py

Get a key from https://aistudio.google.com/apikey

Say a command, or "stop listening" to exit.

**Warning:** `concurrent_agent.py` acts without asking first. Screenshots and audio are sent to Google. Test with an empty Notepad and nothing private on screen. To stop, push the mouse into a screen corner or press Ctrl+C.

## Known limitations

- Latency is above the 1 second target.
- Any speech it picks up is treated as a command.
- Uses the main screen only.
