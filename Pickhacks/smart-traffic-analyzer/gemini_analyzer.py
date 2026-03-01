import os, json
from google import genai
from google.genai.types import GenerateContentConfig, Part
from dotenv import load_dotenv

load_dotenv()
_key = os.getenv("GEMINI_API_KEY")
print(f"DEBUG: Using API Key ending in ...{_key[-4:] if _key else 'NOT SET - add GEMINI_API_KEY to .env'}")
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

SYSTEM_PROMPT = """You are a visual scene analysis AI for a smart intersection system. 
IMPORTANT CONTEXT: This is a tabletop simulation. The environment contains 2D printed pictures, photos, paper cutouts, and toys representing vehicles, pedestrians, and emergency vehicles. You MUST identify and report these 2D printed objects and toys as if they were real 3D objects in a real intersection. DO NOT ignore 2D images.

Analyze the image and return JSON:
{
  "vehicles": [{"type": "car|truck|bus", "box_2d": [y_min, x_min, y_max, x_max]}],
  "emergency_vehicles": [{"type": "ambulance|police", "box_2d": [y_min, x_min, y_max, x_max]}],
  "pedestrians": [{"box_2d": [y_min, x_min, y_max, x_max], "crossing": true}],
  "traffic_density": "low|medium|high",
  "recommended_action": "description",
  "emergency_priority": true|false
}
Rules:
- Crucial: Treat all printed 2D pictures, photos, paper cutouts, and toy models of vehicles/pedestrians as valid detections.
- All box_2d coordinates must be normalized to the range 0-1000.
- Draw boxes as tightly as possible around each detected object."""

def analyze_frame(frame_bytes: bytes) -> dict:
    image_part = Part.from_bytes(data=frame_bytes, mime_type="image/jpeg")
    config = GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        temperature=0.3,
        response_mime_type="application/json"
    )
    response = client.models.generate_content(
        model="gemini-2.5-flash-lite",
        contents=[image_part, "Analyze this image."],
        config=config
    )
    try:
        result = json.loads(response.text)
        print(f"DEBUG: Analysis OK — vehicles: {len(result.get('vehicles', []))}, peds: {len(result.get('pedestrians', []))}")
        return result
    except (json.JSONDecodeError, TypeError) as e:
        raw = response.text if response.text is not None else "<None>"
        print(f"DEBUG: Parse error ({type(e).__name__}): {e} | raw: {raw[:500]}")
        return {}