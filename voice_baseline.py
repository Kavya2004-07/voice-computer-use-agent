"""Sequential voice baseline: speak -> transcribe -> screenshot -> model -> action.
Emergency stop: push the mouse into a screen corner, or press Ctrl+C in the terminal.
"""
import io
import json
import time
import wave

import mss
import pyautogui
import sounddevice as sd
from google import genai
from google.genai import types
from PIL import Image

MODEL = "gemini-3.5-flash-lite"
RATE = 16000
SECONDS = 4
PROMPT = """You control a computer. Look at the screenshot and do this command: {command}
Reply with ONE JSON object only, in one of these forms:
{{"action": "click", "x": 0-1000, "y": 0-1000}}
{{"action": "type", "text": "..."}}
{{"action": "press", "key": "enter"}}
{{"action": "scroll", "amount": -500}}
{{"action": "none", "reason": "..."}}
x and y are relative to the image: 0,0 is top left and 1000,1000 is bottom right."""

client = genai.Client()  # reads GEMINI_API_KEY


def record():
    print(f"Speak now ({SECONDS} seconds)...")
    audio = sd.rec(SECONDS * RATE, samplerate=RATE, channels=1, dtype="int16")
    sd.wait()
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        wav.writeframes(audio.tobytes())
    return buffer.getvalue()


def transcribe(data):
    response = client.models.generate_content(
        model=MODEL,
        contents=[
            types.Part.from_bytes(data=data, mime_type="audio/wav"),
            "Write down exactly what is said. Reply with the words only. "
            "If there is no speech, reply NONE.",
        ],
    )
    return (response.text or "NONE").strip()


def screenshot():
    with mss.MSS() as sct:
        shot = sct.grab(sct.monitors[1])
    image = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
    image.thumbnail((1280, 1280))
    return image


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


while input("\nPress Enter to speak (or type quit): ").strip() != "quit":
    try:
        data = record()
        start = time.perf_counter()  # speech recording has ended
        command = transcribe(data)
        heard = time.perf_counter()
        print("Heard:", command)
        if command == "NONE":
            continue
        print("Switch to the target window now...")
        time.sleep(3)

        before = time.perf_counter()
        image = screenshot()
        response = client.models.generate_content(
            model=MODEL,
            contents=[image, PROMPT.format(command=command)],
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        cmd = json.loads(response.text)
        answered = time.perf_counter()

        stt = heard - start
        act = answered - before
        print(f"transcribe {stt:.2f}s | screenshot+model {act:.2f}s | total {stt + act:.2f}s")
        print("Action:", cmd)
        if input("Run it? (y/n): ").lower() == "y":
            print("Switch back to the target window...")
            time.sleep(3)
            run(cmd)
    except Exception as error:
        print("Failed:", error)
