
import json
from pathlib import Path
from collections import Counter

source_file = Path("asphalt_data.js")
output_file = Path("car_database.py")

source = source_file.read_text(encoding="utf-8")

# Find the beginning of the cars array
start = source.index("const cars =") + len("const cars =")

# Find where the cars array ends
end = source.index("];", start) + 1

# Extract only the cars array
cars_json = source[start:end].strip()

cars = json.loads(cars_json)
# Extract car names
car_names = sorted({
    car["carName"].strip()
    for car in cars
    if car.get("carName")
})

# Generate Python database
content = "CAR_DATABASE = " + repr(car_names) + "\n\n"

content += '''
def normalize_car_name(name):
    return "".join(
        char.upper()
        for char in name
        if char.isalnum()
    )


NORMALIZED_CAR_DATABASE = {
    normalize_car_name(car): car
    for car in CAR_DATABASE
}
'''

output_file.write_text(content, encoding="utf-8")

print("Car database generated successfully!")
print("Total source records:", len(cars))
print("Unique car names:", len(car_names))

print("\nCars by class:")
for car_class, count in sorted(
    Counter(car.get("class", "Unknown") for car in cars).items()
):
    print(f"Class {car_class}: {count}")
