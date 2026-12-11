import os
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

# Structured Output Schema for Advanced Card UI
class MedicineInfo(BaseModel):
    medicine_name: str = Field(description="Standardized name of the medicine")
    active_formula: str = Field(description="Generic salt or active chemical formula")
    primary_use: str = Field(description="Main medical conditions this medicine treats")
    common_side_effects: list[str] = Field(description="List of 3 to 5 common side effects")
    storage_instructions: str = Field(description="Temperature and storage guidelines")
    safety_warning: str = Field(description="Important precaution or contraindication")

def get_medicine_details(medicine_name: str, api_key: str) -> MedicineInfo | str:
    if not api_key:
        return "Error: Please enter your Gemini API Key."
    
    try:
        client = genai.Client(api_key=api_key)
        prompt = f"""
        Provide accurate, concise pharmaceutical details for the medicine: '{medicine_name}'.
        Keep the language clear and professional for a pharmacy inventory system.
        """
        
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=MedicineInfo,
                temperature=0.2,
            ),
        )
        return MedicineInfo.model_validate_json(response.text)
    except Exception as e:
        return f"API Error: {str(e)}"
