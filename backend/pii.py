from presidio_analyzer import AnalyzerEngine
from presidio_anonymizer import AnonymizerEngine
import logging

logger = logging.getLogger(__name__)

analyzer = AnalyzerEngine()
anonymizer = AnonymizerEngine()

def redact_text(text: str) -> str:
    """
    Redacts PII from text before it is sent to the LLM or saved to the DB.
    """
    try:
        # We explicitly search for emails, phone numbers, and persons for safety.
        # Adding a higher score_threshold prevents false positives like "muskmelon" -> <PERSON>
        results = analyzer.analyze(
            text=text, 
            entities=["EMAIL_ADDRESS", "PHONE_NUMBER", "PERSON"], 
            language='en', 
            score_threshold=0.85
        )
        anonymized = anonymizer.anonymize(text=text, analyzer_results=results)
        return anonymized.text
    except Exception as e:
        logger.error(f"PII redaction error: {e}")
        return text