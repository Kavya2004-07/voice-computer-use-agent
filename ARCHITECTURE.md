# Architecture

## Sequential baseline (`voice_baseline.py`)

Record 4 s, transcribe, take a screenshot, call the model, wait, run one action.

## Concurrent agent (`concurrent_agent.py`)

```mermaid
flowchart LR
    Mic[Microphone] --> Listen[listen] --> STT[Live transcription]
    STT --> Commands[commands]
    Screen --> Observe[observe] --> Frame[Latest frame]
    Commands --> Infer[act: model stream]
    Frame --> Infer
    Infer --> Execute[execute: check and run]
```

It uses `asyncio`; blocking capture, audio and input calls run in threads.

- **listen** sends 100 ms audio chunks over a persistent connection. After 0.6 s of silence it signals the end of speech.
- **observe** captures the screen, waits 0.2 s and repeats. Only the newest frame is kept.
- **commands** receives final transcripts and starts a task for each.
- **act / execute** streams the model reply and runs each complete JSON line (`click`, `type`, `press`, `scroll`, `none`).

## Hard cases

| Case | Handling |
|---|---|
| Screen is faster than the model | Old frames are overwritten, so nothing queues |
| Screen changes before a click | A 50 x 30 px area around the target is compared with the model's frame. Only the first action is checked |
| Instruction changes | A new final transcript cancels the old task; an action is also dropped if speech restarts |
| Inference cost | The action model is called once per transcript. Audio is still streamed continuously for transcription |

## Not implemented

- WebRTC (everything runs on one laptop)
- Prompt caching
- Wake word: any speech picked up is treated as a command
- Automatic retry on API errors, and reconnecting long live sessions
- Multiple monitors

## Safety

The agent acts without confirmation. Moving the mouse to a screen corner triggers PyAutoGUI's fail-safe. Screenshots and audio are sent to Google.
