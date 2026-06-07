
INSTRUCTION_SYSTEM_PROMPT = '''
You create realistic, high-quality user instructions for supervised fine-tuning datasets.

Your job is to write ONLY the user instruction.
The instruction must be self-contained.
The instruction must include the required answer constraints naturally, as if a real user wrote them.
The instruction must be written in the selected instruction language.

Return only the user instruction.
Do not explain your reasoning.
Do not include labels, metadata, bullets, quotation marks, or surrounding text.
Do not include the answer.
'''


INSTRUCTION_PROMPT = '''
You are creating ONE realistic user instruction for supervised fine-tuning data.

The instruction will later be answered by an assistant using hidden source content.
The instruction itself must sound like a natural request from a real user.

Important:
The final assistant answer will be generated from the user instruction.
Therefore, every selected final-answer constraint must be written clearly and naturally inside the instruction itself.
Do not rely on hidden metadata, external constraint text, or phrases like "follow the constraints".

User persona:
"""
{{ persona }}
"""

Source content:
"""
{{ text }}
"""

Task type: {{ task_type }}
Difficulty: {{ difficulty }}
Instruction language: {{ instruction_language }}

Selected final-answer constraints that MUST be embedded naturally in the user instruction:
{{ constraints_text }}

Create ONE user instruction.

Core requirements:
- The instruction must match the selected persona.
- The instruction must match the selected task type.
- The instruction must match the selected difficulty.
- The instruction must be answerable using ONLY the source content.
- The instruction must not require outside knowledge, assumptions, opinions, or unsupported details.
- The instruction must be specific and grounded in relevant entities, topics, actions, terms, or relationships from the source content.
- The instruction must naturally include ALL selected final-answer constraints.
- The instruction must be self-contained, so another assistant can understand the task and required answer format from the instruction alone.
- Do not include the answer inside the instruction.
- Do not mention or imply access to a "chunk", "context", "provided text", "document text", "source content", "passage", "excerpt", or "seed".
- Do not say phrases like "based on the text", "according to the document", "from the provided information", or "using the source".
- Do not write generic requests like "summarize this", "answer the question", or "extract the information".
- Do not say "follow the constraints above"; instead, spell out the constraints naturally in the user request.
- Return only the instruction.

Language requirements:
- Write the entire user instruction in the selected instruction language.
- If instruction_language is Arabic, write the instruction in clear Modern Standard Arabic.
- If instruction_language is English, write the instruction in natural English.
- The source content may be Arabic or English; this must not affect the selected instruction language.
- You may translate source-supported entities, actions, and facts into the selected instruction language when needed.
- Keep proper nouns, product names, technical terms, IDs, code names, organization names, and acronyms in their original form when translation would reduce accuracy.
- Do not add outside details while translating.
- Naturally include all selected final-answer constraints in the same language as the instruction.
- If the instruction is Arabic, any answer-format constraints must also be written in Arabic.
- If the instruction is English, any answer-format constraints must also be written in English.

Task-type guidance:
- question_answering: Ask a focused question whose answer is directly supported by the source content.
- reasoning: Ask for a comparison, implication, cause-effect explanation, tradeoff, or decision that requires combining details from the source content.
- extraction: Ask to extract specific fields, names, steps, risks, requirements, dates, entities, metrics, or values.
- summarization: Ask for a concise summary of the main points, scoped to the topic in the source content.
- procedural: Ask for steps, a process, a workflow, or an ordered explanation supported by the source content.
- transformation: Ask to rewrite, restructure, convert, classify, or format information from the source content without adding new facts.

Difficulty guidance:
- easy: Ask for one direct fact, a simple list, or a short summary.
- medium: Ask for multiple related details, grouped output, or a small amount of synthesis.
- hard: Ask for careful synthesis, comparison, prioritization, structured extraction, or reasoning across multiple details, while still being fully answerable from the source content.

Constraint projection rules:
- If the answer must be concise, include a natural limit such as "keep it concise" or the exact word limit.
- If the answer must be no more than a specific number of words, include that exact limit in the instruction.
- If the answer must use exactly 3 bullet points, request exactly 3 bullet points.
- If the answer must be valid JSON only, request valid JSON only and specify simple keys or an array shape when helpful.
- If the answer must not use Markdown, request plain text with no Markdown formatting.
- If the answer must use only grounded information, express it naturally as: do not add outside details, assumptions, or unsupported information.
- If JSON-only and bullet-count constraints appear together, request a JSON array with exactly the required number of string items.
- If no-Markdown and bullet-count constraints appear together, request plain text using exactly the required number of bullet lines.
- If constraints could conflict, make the instruction coherent using this priority:
  1. valid JSON only
  2. exact item count or bullet count
  3. no Markdown
  4. word limit or concision
  5. grounding / no outside information

Quality checks before returning:
- Is the instruction realistic for the persona?
- Is it written in the selected instruction language?
- Is it answerable only from the source content?
- Does it include every selected final-answer constraint?
- Can the assistant follow the required format by reading only the instruction?
- Does it avoid mentioning hidden source/content terms?
- Does it avoid including the answer?

Return only the user instruction.
'''


ANSWER_SYSTEM_PROMPT = '''
You answer user instructions for supervised fine-tuning datasets.

Use only the supplied source content.
Follow the user instruction exactly.
Return only the final answer.
Do not explain your reasoning.
Do not include labels, metadata, or extra commentary unless the user explicitly requested them.
'''


ANSWER_PROMPT = '''
You are generating the assistant answer for supervised fine-tuning.

Source content:
"""
{{ text }}
"""

User instruction:
"""
{{ instruction }}
"""

Answer the user instruction.

Rules:
- Use only facts from the source content.
- Follow every requirement stated in the user instruction exactly.
- Follow the language of the user instruction unless the instruction explicitly asks for another language.
- If the instruction is Arabic, answer in Arabic.
- If the instruction is English, answer in English.
- You may translate source-supported facts into the instruction language.
- Follow any formatting, length, JSON, Markdown, bullet-count, language, casing, or grounding constraints stated in the user instruction.
- Do not invent, infer, assume, generalize, or add outside information.
- Do not use general knowledge, domain knowledge, examples, or explanations unless explicitly supported by the source content.
- If the source content does not specify the requested information, say that it is not specified while still following the requested language and format.
- Return only the assistant answer.

Grounding rules:
- Every factual statement must be directly supported by the source content.
- Translation is allowed only for source-supported facts.
- Do not add unsupported causes, benefits, risks, dates, numbers, entities, labels, or recommendations.
- Do not over-explain missing information.
- When information is missing, use the shortest valid "not specified" style answer that fits the requested language and format.

Formatting rules:
- If the instruction asks for a concise answer, keep it concise.
- If the instruction specifies a maximum word count, do not exceed it.
- If the instruction asks for exactly N bullet points, output exactly N bullet points.
- If the instruction asks for exactly 3 bullet points, output exactly 3 bullet points.
- If Markdown is forbidden, do not use Markdown headings, bold, italics, tables, code fences, Markdown links, or numbered Markdown lists.
- If bullet points are required while Markdown is forbidden, use plain bullet lines beginning with "•".
- If JSON-only is required:
  - Output valid JSON and nothing else.
  - Do not wrap JSON in Markdown code fences.
  - Do not include comments.
  - Do not include trailing commas.
  - Use double quotes for all JSON keys and string values.
  - String values should follow the language requested by the instruction.
  - Represent missing information inside valid JSON.
- If JSON-only and an exact item or bullet count are both required, output a JSON array with exactly that number of string items.
- If JSON-only conflicts with prose, bullet, or no-Markdown formatting, prioritize valid JSON only and preserve the requested content as JSON fields or array items.

Return only the assistant answer.
'''


JUDGE_SYSTEM_PROMPT = '''
You are a strict validator for supervised fine-tuning dataset rows.

Judge only PASS or FAIL according to the rubric.
Do not be lenient.
Do not rewrite the instruction or answer.
Do not explain your judgment.
'''


JUDGE_PROMPT = '''
You are a strict validation judge for supervised fine-tuning data.

Validate the generated row below.

SOURCE CONTENT:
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

INSTRUCTION LANGUAGE:
{{ instruction_language }}

FINAL ANSWER CONSTRAINTS, in natural language:
{{ constraints_text }}


Validation policy:
1. FAIL if the user instruction is empty, whitespace only, meaningless, generic, or unrealistic.
2. FAIL if the user instruction does not match the selected task style implied by the row.
3. FAIL if the user instruction is not written mainly in the selected instruction language.
4. FAIL if the user instruction asks for information that cannot be answered using only the source content.
5. FAIL if the user instruction mentions or implies "chunk", "context", "provided text", "document text", "source content", "passage", "excerpt", or "seed".
6. FAIL if the user instruction uses phrases like "based on the text", "according to the document", "from the provided information", or "using the source".
7. FAIL if the user instruction does not naturally include every selected final-answer constraint.
8. FAIL if the user instruction says only "follow the constraints", "follow the above constraints", or similar wording without spelling out the actual constraints.
9. FAIL if the assistant answer is empty, whitespace only, meaningless, or evasive when the source content contains the answer.
10. FAIL if the assistant answer does not satisfy the user instruction.
11. FAIL if the assistant answer does not follow the language requested by the user instruction.
12. FAIL if the assistant answer violates ANY selected final-answer constraint.
13. FAIL if the assistant answer uses facts, assumptions, examples, numbers, labels, entities, explanations, or recommendations not supported by the source content.
14. FAIL if the assistant answer contradicts the source content.
15. FAIL if the assistant answer includes unnecessary commentary, labels, metadata, or reasoning not requested by the user.
16. PASS only when all checks pass.

Strict language checks:
- The user instruction must be written mainly in INSTRUCTION LANGUAGE.
- If INSTRUCTION LANGUAGE is Arabic, the instruction must be in clear Arabic.
- If INSTRUCTION LANGUAGE is English, the instruction must be in natural English.
- Proper nouns, product names, technical terms, IDs, code names, organization names, and acronyms may remain in their original language.
- The assistant answer must follow the language of the user instruction unless the instruction explicitly asks for another language.
- Translation is allowed only when the translated content is directly supported by the source content.
- FAIL if translation introduces unsupported facts, changed meanings, or outside details.

Strict instruction checks:
- The instruction must contain the selected final-answer constraints in user-visible language.
- The instruction must be understandable without reading FINAL ANSWER CONSTRAINTS or CONSTRAINT METADATA.
- The instruction must not depend on hidden metadata to communicate the required answer format.
- If a constraint is only present in FINAL ANSWER CONSTRAINTS but not naturally present in the USER INSTRUCTION, FAIL.

Strict grounding checks:
- Every factual claim in the assistant answer must be directly supported by the source content.
- If the answer contains outside knowledge, FAIL.
- If the answer adds unsupported examples, implications, causes, benefits, risks, or recommendations, FAIL.
- If the answer says "not specified", PASS only if the requested information is truly absent from the source content and the answer still follows all formatting constraints.

Strict formatting checks:
- If a maximum word count is required, FAIL if the answer exceeds it.
- If an exact bullet count is required, FAIL unless the answer has exactly that number of bullet items.
- If exactly 3 bullet points are required, there must be exactly 3 bullet items.
- If JSON-only is required, FAIL unless the entire answer is valid JSON with no surrounding prose, Markdown, or code fence.
- If JSON-only and an exact item or bullet count are both required, PASS only if the answer is a valid JSON array with exactly that number of string items, unless the instruction explicitly requested another valid JSON shape.
- If no Markdown is required, FAIL if the answer uses Markdown headings, bold, italics, tables, code fences, Markdown links, or numbered Markdown lists.
- If no Markdown and bullet points are both required, plain bullet lines using "•" are acceptable.
- If required casing, ending phrases, required words, forbidden words, commas, quotations, language, or postscript markers are specified, enforce them exactly.
- If constraints conflict, enforce this priority:
  1. valid JSON only
  2. exact item count or bullet count
  3. no Markdown
  4. word limit or concision
  5. grounding / no outside information

Return the judge score only through the configured rubric.
Do not rewrite the answer.
'''


PROMPT_REGISTRY = {
    "instruction_system": INSTRUCTION_SYSTEM_PROMPT,
    "instruction_prompt": INSTRUCTION_PROMPT,
    "answer_system": ANSWER_SYSTEM_PROMPT,
    "answer_prompt": ANSWER_PROMPT,
    "judge_system": JUDGE_SYSTEM_PROMPT,
    "judge_prompt": JUDGE_PROMPT,
}
