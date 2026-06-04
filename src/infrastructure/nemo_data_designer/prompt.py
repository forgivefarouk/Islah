

INSTRUCTION_SYSTEM_PROMPT = '''You create realistic user instructions for supervised fine-tuning datasets.Return only the user instruction. No explanations.'''



INSTRUCTION_PROMPT='''You are creating supervised fine-tuning data from a document chunk.\n\nCreate ONE realistic user instruction.\n\nUser persona:\n"""\n{{ persona }}\n"""\n\nDocument text:\n"""\n{{ text }}\n"""\n\nTask type: {{ task_type }}\nDifficulty: {{ difficulty }}\n\nThe final assistant answer must follow these constraints:\n{{ constraints_text }}\n\nRequirements:\n- The instruction must match the selected persona.\n- The instruction must be answerable using ONLY the document text.\n- Do not ask for information outside the document text.\n- Do not mention "chunk", "context", "provided text", or "document text".\n- Include the selected constraints naturally inside the instruction.\n- Make it sound like a real user request.\n- Return only the instruction.'''

ANSWER_SYSTEM_PROMPT ='''You answer using only the supplied document text and obey all formatting constraints.Return only the answer. No explanations.'''

ANSWER_PROMPT='''You are generating the assistant answer for supervised fine-tuning.\n\nDocument text:\n"""\n{{ text }}\n"""\n\nUser instruction:\n"""\n{{ instruction }}\n"""\n\nThe answer must satisfy these constraints:\n{{ constraints_text }}\n\nRules:\n- Use only the document text.\n- Do not invent facts.\n- If the document text does not specify the answer, say that it is not specified.\n- Follow all constraints exactly.\n- Match the user\'s persona and intent.\n- Return only the assistant answer.'''



JUDGE_SYSTEM_PROMPT = '''You are a strict dataset validator.Judge only PASS or FAIL according to the rubric. Do not be lenient.'''

JUDGE_PROMPT = '''
You are a strict validation judge for supervised fine-tuning data.

Validate the generated row below.

DOCUMENT TEXT:
"""
{{ text }}
"""

USER INSTRUCTION:
"""
{{ instruction }}
"""

ASSISTANT ANSWER:
"""
{{ answer }}
"""

FINAL ANSWER CONSTRAINTS, in natural language:
{{ constraints_text }}

CONSTRAINT METADATA, if useful:
{{ constraints_json }}

Validation policy:
1. FAIL if the user instruction is empty, whitespace only, or meaningless.
2. FAIL if the assistant answer is empty, whitespace only, or meaningless.
3. FAIL if the instruction cannot be answered using only the document text.
4. FAIL if the answer uses facts that are not supported by the document text.
5. FAIL if the answer violates ANY listed final-answer constraint.
6. PASS only when all checks pass.

Be strict with formatting and counting constraints such as exact word counts, exact bullet counts,
required/forbidden words, required language, JSON-only answers, casing rules, commas, quotations,
postscript markers, ending phrases, or any other constraint expressed in the instruction/metadata.

Return the judge score only through the configured rubric. Do not rewrite the answer.
'''


PROMPT_REGISTRY = {
    "instruction_system": INSTRUCTION_SYSTEM_PROMPT,
    "instruction_prompt": INSTRUCTION_PROMPT,
    "answer_system": ANSWER_SYSTEM_PROMPT,
    "answer_prompt": ANSWER_PROMPT,
    "judge_system": JUDGE_SYSTEM_PROMPT,
    "judge_prompt": JUDGE_PROMPT,
}
