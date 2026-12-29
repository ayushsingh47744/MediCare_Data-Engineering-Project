# Import required libraries
import os
from dotenv import load_dotenv
from google import genai
from google.genai import types

# Load environment variables
load_dotenv()

# Initialize Gemini client
client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

# Configure Gemini model
MODEL = "gemini-3.5-flash-lite"

# Define chatbot instructions
SYSTEM_PROMPT = """
You are MediCare AI Assistant, a healthcare data analytics assistant.

Keep general answers concise, preferably within 3 to 5 sentences. Answer healthcare analytics and technical questions
in simple and professional language.

Do not invent statistics or analytical results.
If actual database results are required, explain
that database access is needed.

Do not provide medical diagnoses or prescriptions.
"""

# Generate chatbot response
def generate_response(question):
    response = client.models.generate_content(
        model=MODEL,
        contents=question,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=0.2,
            max_output_tokens=2048
        )
    )

    return response.text

# Format actual Athena query results
def explain_results(question, sql, result):

    from numbers import Integral, Real
    from decimal import Decimal
    import pandas as pd
    import re

    if result.empty:
        return "No matching records were found."

    def format_value(value, column=''):

        if pd.isna(value):
            return "Not available"

        if column.lower() in {"year", "month", "month_number"}:
            if isinstance(value, (Integral, Real, Decimal)):
                return str(int(value))

        if "billing" in column.lower():
            if isinstance(value, (Integral, Real, Decimal)):
                return f"{Decimal(str(value)):,.2f}"

        if isinstance(value, Integral):
            return f"{value:,}"

        if isinstance(value, (Real, Decimal)):
            return format(Decimal(str(value)), ",f")

        return str(value)

    def format_label(column):
        return "Month" if column == "month_name" else column.replace("_", " ").capitalize()

    def safe_text(value):
        return re.sub(r"([\\`*_{}\[\]()<>#+!|])", r"\\\1", str(value))

    # Format single-value answers

    if result.shape == (1, 1):

        label = format_label(result.columns[0])
        value = format_value(result.iloc[0, 0], result.columns[0])

        return f"**{safe_text(label)}:** {safe_text(value)}"

    # Format multiple analytical results

    lines = ["Based on the MediCare analytics data:"]

    for index, (_, row) in enumerate(result.iterrows(), start=1):

        details = [
            f"**{safe_text(format_label(column))}:** {safe_text(format_value(value, column))}"
            for column, value in row.items()
        ]

        lines.append(f"{index}. " + " | ".join(details))

    return "\n\n".join(lines)

