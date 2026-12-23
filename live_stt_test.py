"""Live transcription test: words appear while you speak."""
import asyncio
import time

import sounddevice as sd
from google import genai
from google.genai import types

MODEL = "gemini-3.5-transcribe-live"
RATE = 16000
LOUDNESS = 800  # raise if the room is noisy, lower if your voice is missed

client = genai.Client()  # reads GEMINI_API_KEY
config = types.LiveConnectConfig(
    response_modalities=["TEXT"],
    input_audio_transcription=types.AudioTranscriptionConfig(language_codes=["en-IN"]),
)


async def listen_once():
    async with client.aio.live.connect(model=MODEL, config=config) as session:
        done = asyncio.Event()
        last_voice = None

        async def send():
            nonlocal last_voice
            started = time.perf_counter()
            with sd.RawInputStream(samplerate=RATE, channels=1, dtype="int16") as mic:
                print("Speak now...")
                while not done.is_set() and time.perf_counter() - started < 10:
                    buffer, _ = await asyncio.to_thread(mic.read, RATE // 10)
                    data = bytes(buffer)
                    await session.send_realtime_input(
                        audio=types.Blob(data=data, mime_type="audio/pcm;rate=16000")
                    )
                    now = time.perf_counter()
                    if max(map(abs, memoryview(data).cast("h"))) > LOUDNESS:
                        last_voice = now
                    elif last_voice and now - last_voice > 0.6:
                        break  # you stopped speaking
            if not done.is_set():
                await session.send_realtime_input(audio_stream_end=True)

        async def receive():
            async for response in session.receive():
                content = response.server_content
                if not content:
                    continue
                if content.interim_input_transcription:
                    print("  hearing:", content.interim_input_transcription.text)
                if content.input_transcription:
                    print("FINAL:", content.input_transcription.text)
                    if last_voice:
                        print(f"Delay after you stopped: {time.perf_counter() - last_voice:.2f}s")
                    return

        sender = asyncio.create_task(send())
        try:
            await asyncio.wait_for(receive(), timeout=20)
        except asyncio.TimeoutError:
            print("No transcript. Check the microphone or lower LOUDNESS.")
        finally:
            done.set()
            await sender


while input("\nPress Enter to speak (or type quit): ").strip() != "quit":
    try:
        asyncio.run(listen_once())
    except Exception as error:
        print("Failed:", error)
