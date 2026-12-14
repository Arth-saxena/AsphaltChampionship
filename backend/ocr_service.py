
from fastapi import FastAPI, UploadFile, File, HTTPException
import pytesseract
import io
from PIL import Image
from pathlib import Path
import re
import tempfile
import unicodedata
from car_database import NORMALIZED_CAR_DATABASE, normalize_car_name
import os

if os.name == "nt":
    pytesseract.pytesseract.tesseract_cmd = (
        r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    )
app = FastAPI(
    title="Asphalt Championship OCR",
    version="2.1"
)

MAX_IMAGE_SIZE = 5 * 1024 * 1024


def normalize_text(text):
    text = unicodedata.normalize("NFKC", str(text))
    return re.sub(r"[^A-Z0-9]", "", text.upper())



def extract_time(text):
    text = str(text)

    # Remove spaces around the decimal point
    text = re.sub(r"\s*\.\s*", ".", text)

    # Match race times with 1-3 millisecond digits
    match = re.search(
        r"(?<!\d)(\d{1,2}):(\d{2})\.(\d{1,3})(?!\d)",
        text
    )

    if not match:
        return None

    minutes, seconds, milliseconds = match.groups()

    if int(seconds) >= 60:
        return None

    milliseconds = milliseconds.ljust(3, "0")

    return f"{minutes}:{seconds}.{milliseconds}"


def time_to_milliseconds(time_text):
    if not time_text:
        return None

    match = re.fullmatch(
        r"(\d{1,2}):(\d{2})\.(\d{3})",
        time_text
    )

    if not match:
        return None

    minutes, seconds, milliseconds = map(int, match.groups())

    if seconds >= 60:
        return None

    return minutes * 60000 + seconds * 1000 + milliseconds



def extract_race_data(detected_text):
    normalized = [normalize_text(text) for text in detected_text]

    results_screen = any(
        "RACERESULTS" in text for text in normalized
    )

    # Extract YOUR TIME
    race_time = None

    for index, text in enumerate(normalized):
        if "YOURTIME" in text:
            search_text = detected_text[index]

            if index + 1 < len(detected_text):
                search_text += " " + detected_text[index + 1]

            race_time = extract_time(search_text)

            if race_time:
                break
    # Extract leaderboard row
    car_name = None
    leaderboard_time = None

    for index, text in enumerate(detected_text):
        normalized_line = normalize_text(text)

        if "PLAYER" in normalized_line and "CARNAME" in normalized_line:
            # Look at the next few OCR lines for the first race row
            for candidate in detected_text[index + 1:index + 5]:

                detected = extract_time(candidate)

                if detected:
                    leaderboard_time = detected

                    # Remove the detected time from the row
                    row_without_time = re.sub(
                        r"\d{1,2}\s*:\s*\d{2}\s*\.\s*\d{1,3}",
                        "",
                        candidate
                    )

                    # Remove position and player-name portion
                    row_without_time = re.sub(
                        r"^\s*\d+\s+\(\(\)\)\s*@?\s*",
                        "",
                        row_without_time
                    )

                    # Find car name after the player name
                    # Identify the car using the official car database
                    normalized_row = normalize_car_name(candidate)

                    for normalized_car, official_name in NORMALIZED_CAR_DATABASE.items():
                        if normalized_car in normalized_row:
                            car_name = official_name
                            break

                    break

            break

   # Use leaderboard time as the official submission time
    official_time = leaderboard_time or race_time

    race_time_ms = time_to_milliseconds(official_time)
    time_matches = (
        race_time is not None
        and leaderboard_time is not None
        and race_time == leaderboard_time
    )

    return {
        "results_screen": results_screen,
        "race_time": official_time,
        "your_time":race_time,
        "race_time_ms": race_time_ms,
        "car_name": car_name,
        "leaderboard_time": leaderboard_time,
        "time_matches": time_matches,
        "detected_text": detected_text
    }

@app.post("/ocr/preview")
async def preview_race_time(screenshot: UploadFile = File(...)):
    if screenshot.content_type not in (
        "image/jpeg", "image/png", "image/webp"
    ):
        raise HTTPException(
            status_code=400,
            detail="Upload a JPG, PNG or WEBP image."
        )

    image_bytes = await screenshot.read(MAX_IMAGE_SIZE + 1)

    if not image_bytes or len(image_bytes) > MAX_IMAGE_SIZE:
        raise HTTPException(
            status_code=400,
            detail="Image must be between 1 byte and 5 MB."
        )

    suffix_map = {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp"
    }

    suffix = suffix_map[screenshot.content_type]
    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            delete=False,
            suffix=suffix
        ) as temp:
            temp.write(image_bytes)
            temp_path = temp.name

        image = Image.open(temp_path).convert("RGB")
        # Dedicated OCR pass for YOUR TIME
        width, height = image.size

        time_crop = image.crop((
        int(width * 0.10),
    int(height * 0.12),
    int(width * 0.90),
    int(height * 0.32)
))

        time_crop = time_crop.resize(
            (time_crop.width * 3, time_crop.height * 3),
            Image.Resampling.LANCZOS
)

        time_text = pytesseract.image_to_string(
        time_crop,
        lang="eng",
        config="--oem 3 --psm 6 -c tessedit_char_whitelist=0123456789:."
    )

        print("TIME OCR:", repr(time_text))
        data = pytesseract.image_to_data(
        image,
            lang="eng",
        config="--oem 3 --psm 6",
        output_type=pytesseract.Output.DICT
        )

        lines = {}

        for i, word in enumerate(data["text"]):
            word = word.strip()

            if not word:
                continue

            key = (
        data["page_num"][i],
        data["block_num"][i],
        data["par_num"][i],
        data["line_num"][i]
        )

            lines.setdefault(key, []).append(word)

        detected_text = [
        " ".join(words)
            for words in lines.values()
        ]
        race_data = extract_race_data(detected_text)

        if not race_data["race_time"]:
            raise HTTPException(
                status_code=422,
                detail={
                    "message": "Could not detect race time.",
                    "detected_text": detected_text
                }
            )

        return {
            "message": "OCR extraction completed.",
            **race_data
        }

    except HTTPException:
        raise

    except Exception as error:
        print("OCR ERROR:", str(error))
        raise HTTPException(
            status_code=500,
            detail="OCR processing failed."
        )

    finally:
        if temp_path and Path(temp_path).exists():
            Path(temp_path).unlink()


@app.get("/health")
def health():
    return {
        "status": "OCR service running",
        "version": "2.1"
    }
