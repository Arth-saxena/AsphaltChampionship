
from fastapi import FastAPI, UploadFile, File, HTTPException
import pytesseract
from PIL import Image, ImageOps
import io
import re
import unicodedata
import os

from car_database import NORMALIZED_CAR_DATABASE, normalize_car_name


# --------------------------------------------------
# TESSERACT CONFIGURATION
# --------------------------------------------------

if os.name == "nt":
    pytesseract.pytesseract.tesseract_cmd = (
        r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    )


app = FastAPI(
    title="Asphalt Championship OCR",
    version="2.2"
)

MAX_IMAGE_SIZE = 5 * 1024 * 1024

TIME_PATTERN = re.compile(
    r"(?<!\d)(\d{1,2}):(\d{2})\.(\d{1,3})(?!\d)"
)

TIME_OCR_CONFIGS = [
    "--oem 3 --psm 7 -c tessedit_char_whitelist=0123456789:.",
    "--oem 3 --psm 8 -c tessedit_char_whitelist=0123456789:.",
    "--oem 3 --psm 13 -c tessedit_char_whitelist=0123456789:."
]


# --------------------------------------------------
# TEXT NORMALIZATION
# --------------------------------------------------

def normalize_text(text):
    text = unicodedata.normalize("NFKC", str(text))
    return re.sub(r"[^A-Z0-9]", "", text.upper())


# --------------------------------------------------
# TIME EXTRACTION
# --------------------------------------------------

def extract_time(text):
    text = str(text)

    text = re.sub(r"\s*:\s*", ":", text)
    text = re.sub(r"\s*\.\s*", ".", text)

    match = TIME_PATTERN.search(text)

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

    minutes, seconds, milliseconds = map(
        int, match.groups()
    )

    if seconds >= 60:
        return None

    return (
        minutes * 60000
        + seconds * 1000
        + milliseconds
    )


# --------------------------------------------------
# DEDICATED LEADERBOARD TIME OCR
# --------------------------------------------------

def detect_leaderboard_time(image):
    width, height = image.size

    # Crop the far-right leaderboard TIME column.
    # Coordinates are proportional to image dimensions.

    time_crop = image.crop((
        int(width * 0.86),
        int(height * 0.28),
        int(width * 0.98),
        int(height * 0.36)
    ))

    # Convert to grayscale
    gray = ImageOps.grayscale(time_crop)

    # Improve contrast
    gray = ImageOps.autocontrast(gray)

    # Enlarge the time text
    enlarged = gray.resize(
        (gray.width * 5, gray.height * 5),
        Image.Resampling.LANCZOS
    )

    # Create a second high-contrast version
    threshold = enlarged.point(
        lambda pixel: 255 if pixel > 150 else 0
    )

    image_variants = [
        enlarged,
        threshold
    ]

    attempts = []

    # Try multiple Tesseract configurations
    for processed_image in image_variants:

        for config in TIME_OCR_CONFIGS:

            try:
                extracted = pytesseract.image_to_string(
                    processed_image,
                    lang="eng",
                    config=config
                )

                attempts.append(extracted)

                detected_time = extract_time(extracted)

                print(
                    "TIME OCR ATTEMPT:",
                    repr(extracted),
                    "=>",
                    detected_time
                )

                if detected_time:
                    return detected_time, attempts

            except Exception as error:
                print("TIME OCR ATTEMPT ERROR:", str(error))

    return None, attempts


# --------------------------------------------------
# FULL IMAGE OCR
# --------------------------------------------------

def extract_full_image_text(image):

    data = pytesseract.image_to_data(
        image,
        lang="eng",
        config="--oem 3 --psm 6",
        output_type=pytesseract.Output.DICT
    )

    lines = {}

    for index, word in enumerate(data["text"]):

        word = word.strip()

        if not word:
            continue

        key = (
            data["page_num"][index],
            data["block_num"][index],
            data["par_num"][index],
            data["line_num"][index]
        )

        lines.setdefault(key, []).append(word)

    detected_text = [
        " ".join(words)
        for words in lines.values()
    ]

    return detected_text


# --------------------------------------------------
# CAR AND RESULTS SCREEN DETECTION
# --------------------------------------------------

def extract_race_data(detected_text, dedicated_time=None):

    normalized = [
        normalize_text(text)
        for text in detected_text
    ]

    combined_text = "".join(normalized)

    # Detect results screen
    results_screen = (
        "RACERESULTS" in combined_text
        or (
            "YOURTIME" in combined_text
            and "CARNAME" in combined_text
        )
    )

    # Extract YOUR TIME if available
    race_time = None

    for index, text in enumerate(normalized):

        if "YOURTIME" in text:

            search_text = detected_text[index]

            if index + 1 < len(detected_text):
                search_text += " " + detected_text[index + 1]

            race_time = extract_time(search_text)

            if race_time:
                break

    # Dedicated OCR has priority for leaderboard time
    leaderboard_time = dedicated_time

    car_name = None

    # Extract leaderboard row
    for index, text in enumerate(normalized):

        if "PLAYER" in text and "CARNAME" in text:

            for candidate in detected_text[index + 1:index + 5]:

                detected = extract_time(candidate)

                if detected and not leaderboard_time:
                    leaderboard_time = detected

                normalized_row = normalize_car_name(candidate)

                for normalized_car, official_name in NORMALIZED_CAR_DATABASE.items():

                    if normalized_car in normalized_row:
                        car_name = official_name
                        break

                if leaderboard_time and car_name:
                    break

            break

    # Fallback: search all detected lines for a known car
    if not car_name:

        for candidate in detected_text:

            normalized_row = normalize_car_name(candidate)

            for normalized_car, official_name in NORMALIZED_CAR_DATABASE.items():

                if normalized_car in normalized_row:
                    car_name = official_name
                    break

            if car_name:
                break

    # Official submission time
    official_time = leaderboard_time or race_time

    race_time_ms = time_to_milliseconds(official_time)

    time_matches = (
        race_time is not None
        and leaderboard_time is not None
        and race_time == leaderboard_time
    )

    print("NORMALIZED OCR:", normalized)
    print("RESULTS SCREEN:", results_screen)
    print("YOUR TIME:", race_time)
    print("LEADERBOARD TIME:", leaderboard_time)
    print("CAR NAME:", car_name)

    return {
        "results_screen": results_screen,
        "race_time": official_time,
        "your_time": race_time,
        "race_time_ms": race_time_ms,
        "car_name": car_name,
        "leaderboard_time": leaderboard_time,
        "time_matches": time_matches,
        "detected_text": detected_text
    }


# --------------------------------------------------
# OCR PREVIEW ENDPOINT
# --------------------------------------------------

@app.post("/ocr/preview")
async def preview_race_time(
    screenshot: UploadFile = File(...)
):

    allowed_types = (
        "image/jpeg",
        "image/jpg",
        "image/png",
        "image/webp"
    )

    if screenshot.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail="Upload a JPG, PNG or WEBP image."
        )

    image_bytes = await screenshot.read(
        MAX_IMAGE_SIZE + 1
    )

    if not image_bytes or len(image_bytes) > MAX_IMAGE_SIZE:
        raise HTTPException(
            status_code=400,
            detail="Image must be between 1 byte and 5 MB."
        )

    try:

        # Open image directly from memory
        image = Image.open(
            io.BytesIO(image_bytes)
        )

        image = ImageOps.exif_transpose(image).convert("RGB")

        # ------------------------------------------
        # PASS 1: DEDICATED TIME OCR
        # ------------------------------------------

        dedicated_time, time_attempts = (
            detect_leaderboard_time(image)
        )

        print("DEDICATED TIME:", dedicated_time)

        # ------------------------------------------
        # PASS 2: FULL IMAGE OCR
        # ------------------------------------------

        detected_text = extract_full_image_text(image)

        print("FULL IMAGE OCR:", detected_text)

        # ------------------------------------------
        # PASS 3: COMBINE RESULTS
        # ------------------------------------------

        race_data = extract_race_data(
            detected_text,
            dedicated_time=dedicated_time
        )

        # ------------------------------------------
        # VALIDATION
        # ------------------------------------------

        if not race_data["results_screen"]:

            raise HTTPException(
                status_code=422,
                detail={
                    "message": "This does not appear to be a valid race results screen.",
                    "detected_text": detected_text
                }
            )

        if not race_data["race_time"]:

            raise HTTPException(
                status_code=422,
                detail={
                    "message": "Could not detect race time.",
                    "time_ocr_attempts": time_attempts,
                    "detected_text": detected_text
                }
            )

        # ------------------------------------------
        # SUCCESS
        # ------------------------------------------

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


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.get("/health")
def health():

    return {
        "status": "OCR service running",
        "version": "2.2"
    }
