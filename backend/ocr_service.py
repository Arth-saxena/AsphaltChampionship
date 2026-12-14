
from fastapi import FastAPI, UploadFile, File, HTTPException
from paddleocr import PaddleOCR
from pathlib import Path
import re
import tempfile
import unicodedata

app = FastAPI(
    title="Asphalt Championship OCR",
    version="2.1"
)

ocr = PaddleOCR(
    lang="en",
    use_textline_orientation=True,
    enable_mkldnn=False
)

MAX_IMAGE_SIZE = 5 * 1024 * 1024


def normalize_text(text):
    text = unicodedata.normalize("NFKC", str(text))
    return re.sub(r"[^A-Z0-9]", "", text.upper())


def extract_time(text):
    match = re.search(
        r"(?<!\d)(\d{1,2}):(\d{2})\.(\d{3})(?!\d)",
        str(text)
    )

    if not match:
        return None

    minutes, seconds, milliseconds = map(int, match.groups())

    if seconds >= 60:
        return None

    return match.group(0)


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

    race_time = None

    for index, text in enumerate(normalized):
        if "YOURTIME" in text:
            race_time = extract_time(detected_text[index])

            if not race_time and index + 1 < len(detected_text):
                race_time = extract_time(detected_text[index + 1])

            if race_time:
                break

    
    # Extract car name
    car_name = None

    for index, text in enumerate(normalized):

        if text in ("CARNAME", "CARNAMES"):

            for candidate in detected_text[index + 1:index + 10]:

                candidate = candidate.strip()
                candidate_normalized = normalize_text(candidate)

                # Ignore table headers, positions and numeric values
                if not candidate:
                    continue

                if candidate_normalized in (
                    "TIME", "PLAYER", "POS", "POSITION",
                    "NEXT", "CARNAME", "CARNAMES"
                ):
                    continue

                if candidate.isdigit():
                    continue

                if extract_time(candidate):
                    continue

                # Ignore likely player names
                if "™" in candidate or candidate.startswith("()"):
                    continue

                car_name = candidate
                break

            break


    leaderboard_time = None

    for index, text in enumerate(normalized):
        if text == "TIME":
            for candidate in detected_text[index + 1:index + 8]:
                detected = extract_time(candidate)

                if detected:
                    leaderboard_time = detected
                    break
            break

    race_time_ms = time_to_milliseconds(race_time)

    time_matches = (
        race_time is not None
        and leaderboard_time is not None
        and race_time == leaderboard_time
    )

    return {
        "results_screen": results_screen,
        "race_time": race_time,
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

        results = ocr.predict(temp_path)
        detected_text = []

        for result in results:
            data = result.json

            if callable(data):
                data = data()

            detected_text.extend(
                data.get("res", {}).get("rec_texts", [])
            )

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
