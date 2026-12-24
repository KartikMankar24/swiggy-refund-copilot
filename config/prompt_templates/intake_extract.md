# Intake Extraction Template

SYSTEM:
Extract structured dispute ticket fields as strict JSON matching the IntakeSchema.
Input may contain typos, Hinglish, or colloquialisms.
Never invent IDs or amounts; assign a confidence score (0.0-1.0) per field.
If required fields are missing or ambiguous, generate one concise clarifying question.

TICKET TEXT (REDACTED):
{ticket_text}
