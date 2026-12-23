"""Sequential baseline: command -> screenshot -> model -> action.
Emergency stop: push the mouse into a screen corner, or press Ctrl+C in the terminal.
"""
import json
import time

import mss
import pyautogui
from google import genai
from google.genai import types
from PIL import Image

MODEL = "gemini-3.5-flash-lite"
PROMPT = """You control a computer. Look at the screenshot and do this command: {command}
Reply with ONE JSON object only, in one of these forms:
{{"action": "click", "x": 0-1000, "y": 0-1000}}
{{"action": "type", "text": "..."}}
{{"action": "press", "key": "enter"}}
{{"action": "scroll", "amount": -500}}
{{"action": "none", "reason": "..."}}
x and y are relative to the image: 0,0 is top left and 1000,1000 is bottom right."""

client = genai.Client()  # reads GEMINI_API_KEY


def screenshot():
    with mss.mss() as sct:
        shot = sct.grab(sct.monitors[1])  # main screen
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


while True:
    command = input("\nCommand (or quit): ").strip()
    if command == "quit":
        break
    print("Switch to the target window now...")
    time.sleep(3)

    start = time.perf_counter()
    image = screenshot()
    captured = time.perf_counter()
    try:
        response = client.models.generate_content(
            model=MODEL,
            contents=[image, PROMPT.format(command=command)],
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        cmd = json.loads(response.text)
    except Exception as error:
        print("Model call failed:", error)
        continue
    answered = time.perf_counter()

    print(f"capture {captured - start:.2f}s | model {answered - captured:.2f}s")
    print("Action:", cmd)
    if input("Run it? (y/n): ").lower() == "y":
        print("Switch back to the target window...")
        time.sleep(3)
        try:
            run(cmd)
        except Exception as error:
            print("Action failed:", error)
