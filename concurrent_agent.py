"""Concurrent agent: listen, observe, infer and execute run at the same time.
Say a command. Say "stop listening" to exit.
Emergency stop: push the mouse into a screen corner, or press Ctrl+C.
It acts WITHOUT asking first, so test only in an empty Notepad.
"""
import asyncio
import csv
import json
import time

import mss
import pyautogui
import sounddevice as sd
from google import genai
from google.genai import types
from PIL import Image, ImageChops, ImageStat

MODEL = "gemini-3.5-flash-lite"
STT_MODEL = "gemini-3.5-transcribe-live"
RATE = 16000
LOUDNESS = 800  # use the value that worked in live_stt_test.py
PROMPT = """You control a computer. Look at the screenshot and do this command: {command}
Reply with one JSON object per line and nothing else, using these forms:
{{"action": "click", "x": 0-1000, "y": 0-1000}}
{{"action": "type", "text": "..."}}
{{"action": "press", "key": "enter"}}
{{"action": "scroll", "amount": -500}}
{{"action": "none", "reason": "..."}}
Use as few actions as possible.
x and y are relative to the image: 0,0 is top left and 1000,1000 is bottom right."""

client = genai.Client(http_options={"api_version": "v1beta"})
state = {"frame": None, "last_voice": 0.0, "running": True}


def screenshot():
    with mss.MSS() as sct:
        shot = sct.grab(sct.monitors[1])
    image = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
    image.thumbnail((1280, 1280))
    return image


def changed(old, new, cmd):
    """Has the area around the click target changed since the model saw it?"""
    x, y = cmd["x"] / 1000 * old.width, cmd["y"] / 1000 * old.height
    box = (int(x) - 25, int(y) - 15, int(x) + 25, int(y) + 15)
    difference = ImageChops.difference(old.crop(box), new.crop(box))
    return sum(ImageStat.Stat(difference).mean) / 3 > 20


def run(cmd):
    kind = cmd.get("action")
    if kind == "click":
        width, height = pyautogui.size()
        pyautogui.click(cmd["x"] / 1000 * width, cmd["y"] / 1000 * height)
    elif kind == "type":
        pyautogui.write(cmd["text"])
    elif kind == "press":
        pyautogui.press(cmd["key"])
    elif kind == "scroll":
        pyautogui.scroll(int(cmd["amount"]))


async def observe():
    """Keep only the newest frame, so old frames never queue up."""
    while state["running"]:
        state["frame"] = await asyncio.to_thread(screenshot)
        await asyncio.sleep(0.2)


async def act(command, speech_end, heard):
    """Infer and execute. Each complete line runs as soon as it arrives."""
    frame = state["frame"]
    buffer, first = "", True
    try:
        stream = await client.aio.models.generate_content_stream(
            model=MODEL, contents=[frame, PROMPT.format(command=command)]
        )
        async for chunk in stream:
            buffer += chunk.text or ""
            *lines, buffer = buffer.split("\n")
            for line in lines:
                first = await execute(line, frame, command, speech_end, heard, first)
        await execute(buffer, frame, command, speech_end, heard, first)
    except Exception as error:
        print("Failed:", error)


async def execute(line, frame, command, speech_end, heard, first):
    line = line.strip().rstrip(",")
    if not line.startswith("{"):
        return first
    cmd = json.loads(line)
    ready = time.perf_counter()
    if state["last_voice"] > heard + 0.3:
        print("Dropped: you started speaking again.")
        return first
    if first and cmd.get("action") == "click":
        now = await asyncio.to_thread(screenshot)
        if changed(frame, now, cmd):
            print("Dropped: the screen changed. Say it again.")
            return first
    await asyncio.to_thread(run, cmd)
    print("Done:", cmd)
    if first:
        total = time.perf_counter() - speech_end
        stt, model = heard - speech_end, ready - heard
        print(f"transcribe {stt:.2f}s | model {model:.2f}s | total {total:.2f}s")
        with open("results.csv", "a", newline="") as file:
            csv.writer(file).writerow(
                [command, f"{stt:.2f}", f"{model:.2f}", f"{total:.2f}", cmd.get("action")]
            )
    return False


async def listen(session):
    speaking = False
    with sd.RawInputStream(samplerate=RATE, channels=1, dtype="int16") as mic:
        print("Listening. Switch to Notepad and speak.")
        while state["running"]:
            buffer, _ = await asyncio.to_thread(mic.read, RATE // 10)
            data = bytes(buffer)
            await session.send_realtime_input(
                audio=types.Blob(data=data, mime_type="audio/pcm;rate=16000")
            )
            now = time.perf_counter()
            if max(map(abs, memoryview(data).cast("h"))) > LOUDNESS:
                state["last_voice"], speaking = now, True
            elif speaking and now - state["last_voice"] > 0.6:
                speaking = False
                await session.send_realtime_input(audio_stream_end=True)


async def commands(session):
    task = None
    while state["running"]:
        async for response in session.receive():
            content = response.server_content
            if not content or not content.input_transcription:
                continue
            command = (content.input_transcription.text or "").strip()
            if not command:
                continue
            heard = time.perf_counter()
            print("\nHeard:", command)
            if task and not task.done():
                task.cancel()  # a newer instruction replaces the old one
            if "stop listening" in command.lower():
                state["running"] = False
                return
            task = asyncio.create_task(act(command, state["last_voice"], heard))


async def main():
    config = types.LiveConnectConfig(
        response_modalities=["TEXT"],
        input_audio_transcription=types.AudioTranscriptionConfig(language_codes=["en-IN"]),
    )
    watcher = asyncio.create_task(observe())
    while state["frame"] is None:
        await asyncio.sleep(0.1)
    async with client.aio.live.connect(model=STT_MODEL, config=config) as session:
        microphone = asyncio.create_task(listen(session))
        try:
            await commands(session)
        finally:
            state["running"] = False
            await asyncio.gather(microphone, watcher, return_exceptions=True)


if __name__ == "__main__":
    asyncio.run(main())
