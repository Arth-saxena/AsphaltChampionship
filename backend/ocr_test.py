print("SCRIPT STARTED",flush=True)
from paddleocr import PaddleOCR
import re
import unicodedata

ocr = PaddleOCR(
    lang="en",
    use_textline_orientation=True,
    enable_mkldnn=False
)
print("OCE MODEL INITIALISED", flush=True)

def normalize_text(text):
    text = unicodedata.normalize("NFKC", text)
    text = text.upper()
    return re.sub(r"[^A-Z0-9]", "", text)


def extract_time(text):
    match = re.search(
        r"\b(\d{1,2}):(\d{2})\.(\d{3})\b",
        text
    )

    if not match:
        return None

    minutes, seconds, milliseconds = map(
        int, match.groups()
    )

    if seconds >= 60:
        return None

    return match.group()


def time_to_milliseconds(time_text):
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

    return minutes * 60000 + seconds * 1000 + milliseconds


def extract_race_data(image_path, expected_car=None):
    print("STEP 1: Starting OCR...", flush=True)

    print("STEP 2: Checking image...", flush=True)

    import os
    print("Image exists:", os.path.exists(image_path), flush=True)

    print("STEP 3: Running OCR prediction...", flush=True)

    results = ocr.predict(image_path)

    print("STEP 4: OCR prediction completed!", flush=True)

    detected_text = []

    for result in results:
        data = result.json

        if callable(data):
            data = data()

        detected_text.extend(
            data.get("res", {}).get("rec_texts", [])
        )

    print("\n--- ALL DETECTED TEXT ---")

    for text in detected_text:
        print(text)

    # Check for results screen
    normalized_lines = [
        normalize_text(text) for text in detected_text
    ]

    results_screen = any(
        "RACERESULTS" in line
        for line in normalized_lines
    )

    # Extract YOUR TIME
    race_time = None

    for index, text in enumerate(detected_text):

        if "YOUR" in normalize_text(text) and "TIME" in normalize_text(text):

            race_time = extract_time(text)

            if not race_time and index + 1 < len(detected_text):
                race_time = extract_time(
                    detected_text[index + 1]
                )

            if race_time:
                break

    # Extract CAR NAME
    car_name = None

    for index, text in enumerate(detected_text):

        normalized = normalize_text(text)

        if normalized in ("CARNAME", "CARNAMES"):

            if index + 1 < len(detected_text):
                candidate = detected_text[index + 1].strip()

                if not extract_time(candidate):
                    car_name = candidate
                    break

    # Extract leaderboard TIME
    leaderboard_time = None

    for index, text in enumerate(detected_text):

        if normalize_text(text) == "TIME":

            for candidate in detected_text[index + 1:index + 5]:

                detected_time = extract_time(candidate)

                if detected_time:
                    leaderboard_time = detected_time
                    break

            if leaderboard_time:
                break

    # Convert race time
    race_time_ms = (
        time_to_milliseconds(race_time)
        if race_time else None
    )

    # Validate time consistency
    time_matches = (
        race_time is not None
        and leaderboard_time is not None
        and race_time == leaderboard_time
    )

    # Validate car against weekly event
    car_matches = None

    if expected_car and car_name:
        car_matches = (
            normalize_text(expected_car)
            == normalize_text(car_name)
        )

    # Overall validation
    checks = {
        "results_screen": results_screen,
        "race_time_detected": race_time is not None,
        "car_name_detected": car_name is not None,
        "leaderboard_time_detected": leaderboard_time is not None,
        "time_matches": time_matches
    }

    if expected_car:
        checks["car_matches"] = car_matches

    valid = all(checks.values())

    print("\n--- EXTRACTED RACE DATA ---")
    print("Results Screen:", results_screen)
    print("Race Time:", race_time)
    print("Race Time (ms):", race_time_ms)
    print("Car Name:", car_name)
    print("Leaderboard Time:", leaderboard_time)
    print("Time Matches:", time_matches)
    print("Car Matches:", car_matches)

    print("\n--- VALIDATION ---")

    for check, passed in checks.items():
        print(f"{check}: {passed}")

    print("\nFINAL RESULT:", "VALID" if valid else "INVALID")

    return {
        "valid": valid,
        "race_time": race_time,
        "race_time_ms": race_time_ms,
        "car_name": car_name,
        "leaderboard_time": leaderboard_time,
        "checks": checks
    }

print("ABOUT TO CALL OCR FUNCTION", flush=True)
extract_race_data("uploads/test_race.png")
