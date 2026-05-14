import re
from nemo_curator.stages.text.modifiers.doc_modifier import DocumentModifier


class NormalizePdfArtifactsModifier(DocumentModifier):
    def modify_document(self, text: str) -> str:
        # Fix PDF bullet/private-use artifacts
        text = text.replace("\uf0b7", "-")
        text = text.replace("\uf0a7", "-")
        text = text.replace("\uf076", "-")
        text = text.replace("•", "-")

        # Fix escaped forward slashes if they are literally present
        text = text.replace("\\/", "/")
        text = text.replace(r"\/", "/")

        # Remove trailing whitespace from each line
        text = "\n".join(line.rstrip() for line in text.splitlines())

        # Merge simple broken PDF lines
        text = re.sub(
            r"([a-zA-Z0-9_,])\n([a-z])",
            r"\1 \2",
            text
        )

        # Normalize multiple spaces
        text = re.sub(r"[ \t]+", " ", text)

        # Normalize too many blank lines
        text = re.sub(r"\n{3,}", "\n\n", text)

        return text.strip()