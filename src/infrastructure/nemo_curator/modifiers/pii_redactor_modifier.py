from __future__ import annotations

from typing import Any

from loguru import logger
from nemo_curator.stages.text.modifiers import DocumentModifier
from presidio_analyzer import AnalyzerEngine
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig


class PiiRedactorModifier(DocumentModifier):
    """
    Custom PII redactor for NeMo Curator text pipelines.

    This modifier uses Microsoft Presidio to detect and anonymize PII entities.

    Example entities:
        PERSON
        EMAIL_ADDRESS
        PHONE_NUMBER
        ADDRESS
        IP_ADDRESS
        CREDIT_CARD
        US_SSN
        DATE_TIME
        LOCATION
        URL
    """

    def __init__(
        self,
        language: str = "en",
        supported_entities: list[str] | None = None,
        anonymize_action: str = "replace",
        replacement_template: str = "<{entity_type}>",
    ) -> None:
        super().__init__()

        # Required by your installed NeMo Curator modifier style
        self._name = "pii_redactor_modifier"

        self.language = language
        self.supported_entities = supported_entities
        self.anonymize_action = anonymize_action
        self.replacement_template = replacement_template

        self.analyzer = AnalyzerEngine()
        self.anonymizer = AnonymizerEngine()

    def modify_document(self, text: str) -> str:
        if not isinstance(text, str):
            return text

        if not text.strip():
            return text

        try:
            analyzer_results = self.analyzer.analyze(
                text=text,
                language=self.language,
                entities=self.supported_entities,
            )

            if not analyzer_results:
                return text

            operators = self._build_operators()

            anonymized_result = self.anonymizer.anonymize(
                text=text,
                analyzer_results=analyzer_results,
                operators=operators,
            )

            return anonymized_result.text

        except Exception as exc:
            logger.exception("PII redaction failed. Returning original text. Error: {}", exc)
            return text

    def _build_operators(self) -> dict[str, OperatorConfig]:
        """
        Presidio operators.

        replace:
            Ahmed emailed ahmed@example.com
            -> <PERSON> emailed <EMAIL_ADDRESS>

        mask:
            ahmed@example.com
            -> ***************
        """
        if self.anonymize_action == "mask":
            return {
                "DEFAULT": OperatorConfig(
                    "mask",
                    {
                        "masking_char": "*",
                        "chars_to_mask": 100,
                        "from_end": False,
                    },
                )
            }

        if self.anonymize_action == "redact":
            return {
                "DEFAULT": OperatorConfig(
                    "redact",
                    {},
                )
            }

        # Default: replace entity with entity label
        return {
            "DEFAULT": OperatorConfig(
                "replace",
                {
                    "new_value": self.replacement_template,
                },
            )
        }