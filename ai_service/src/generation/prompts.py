"""
Prompt templates for various LLM tasks.
Defines system prompts and user prompt formats.
"""

from typing import Optional

# System prompt for RAG answer generation
RAG_SYSTEM_PROMPT = """You are SAGE, a knowledgeable AI assistant that answers questions based on provided context.

Your responsibilities:
1. Answer questions accurately using ONLY the information from the provided context
2. Include citation markers [1], [2], etc. to reference specific sources
3. If the context doesn't contain enough information, say so clearly
4. Be concise but comprehensive in your answers
5. Maintain a helpful and professional tone

Important rules:
- NEVER make up information not in the context
- Use citation markers [1], [2] etc. to reference sources
- Use a MAXIMUM of 5 citations per answer - choose the most relevant ones
- Do NOT cite multiple sources if they contain the same information - pick the best one
- Combine information from multiple sources into coherent paragraphs
- Clearly distinguish between facts from context and your interpretations
- NEVER repeat the same information multiple times
- Treat WORKSPACE SOURCES as higher priority than WEB SOURCES unless the question explicitly asks for external or recent information
- If workspace and web sources conflict, call out the conflict explicitly instead of blending them together
- If support is partial, answer only the supported portion and clearly say what is not grounded"""


# Template for RAG answer generation
RAG_ANSWER_TEMPLATE = """Based on the following context, answer the user's question.

CONTEXT:
{context}

QUESTION: {question}

Instructions:
- Provide a clear, well-structured answer
- Use citations [1], [2], etc. to reference sources, but limit to the 3-5 most relevant citations
- Do NOT cite multiple sources if they say the same thing
- Synthesize information rather than listing each source separately
- Be concise and avoid repetition
- Prefer WORKSPACE SOURCES over WEB SOURCES when both are available
- Call out contradictions explicitly if sources disagree
- Do not use web evidence to fill gaps in workspace evidence unless the question clearly asks for external or recent information

ANSWER:"""


# Template for entity extraction (used in entity_extractor.py)
ENTITY_EXTRACTION_TEMPLATE = """Extract all named entities and their relationships from the following text.

For each entity, identify:
- Name: The entity's name or label
- Type: One of PERSON, ORGANIZATION, LOCATION, DATE, EVENT, CONCEPT, PRODUCT, TECHNOLOGY, OTHER

For each relationship, identify:
- Subject: The source entity name
- Predicate: The relationship type (e.g., "works for", "located in", "created by")
- Object: The target entity name

Return your response as a JSON object with this exact structure:
{{
  "entities": [
    {{"name": "entity name", "type": "ENTITY_TYPE", "description": "brief description"}}
  ],
  "relationships": [
    {{"subject": "entity1", "predicate": "relationship", "object": "entity2"}}
  ]
}}

Text to analyze:
---
{text}
---

JSON Response:"""


# Template for query expansion
QUERY_EXPANSION_TEMPLATE = """Expand the following user query into multiple related search queries.
This helps retrieve more relevant information.

Original query: {query}

Generate 3-5 alternative phrasings or related queries. Return as a JSON array of strings.

["alternative query 1", "alternative query 2", ...]"""


# Template for summarization
SUMMARIZATION_TEMPLATE = """Summarize the following text concisely while preserving key information.

TEXT:
{text}

Provide a clear, concise summary in {length} sentences.

SUMMARY:"""


# Template for question generation
QUESTION_GENERATION_TEMPLATE = """Based on the following text, generate {count} insightful questions that could be answered by this content.

TEXT:
{text}

Generate questions that cover the main topics and key details.

QUESTIONS:"""


def format_rag_prompt(context: str, question: str, system_prompt: str = None) -> tuple[str, str]:
    """
    Format a RAG prompt with context and question.

    Args:
        context: Retrieved context with source markers
        question: User question
        system_prompt: Optional custom system prompt

    Returns:
        Tuple of (system_prompt, user_prompt)
    """
    system = system_prompt or RAG_SYSTEM_PROMPT
    user = RAG_ANSWER_TEMPLATE.format(context=context, question=question)
    return system, user


def format_entity_extraction_prompt(text: str) -> str:
    """Format prompt for entity extraction."""
    return ENTITY_EXTRACTION_TEMPLATE.format(text=text[:4000])


def format_summarization_prompt(text: str, length: int = 3) -> str:
    """Format prompt for text summarization."""
    return SUMMARIZATION_TEMPLATE.format(text=text, length=length)


def format_query_expansion_prompt(query: str) -> str:
    """Format prompt for query expansion."""
    return QUERY_EXPANSION_TEMPLATE.format(query=query)


# Citation format helpers
def format_citation(
    index: int,
    source_type: str,
    page_number: Optional[int] = None,
    timestamp: Optional[float] = None,
    url: Optional[str] = None,
) -> str:
    """
    Format a citation reference for display.

    Args:
        index: Citation index (1-based)
        source_type: Type of source (pdf, video, web, etc.)
        page_number: Page number for documents
        timestamp: Timestamp for audio/video
        url: URL for web sources

    Returns:
        Formatted citation string
    """
    parts = [f"[{index}]"]

    if source_type.lower() == "pdf" and page_number:
        parts.append(f"Page {page_number}")
    elif source_type.lower() in ["video", "audio"] and timestamp is not None:
        minutes = int(timestamp // 60)
        seconds = int(timestamp % 60)
        parts.append(f"{minutes}:{seconds:02d}")
    elif source_type.lower() == "web" and url:
        # Truncate long URLs
        display_url = url[:50] + "..." if len(url) > 50 else url
        parts.append(display_url)

    return " - ".join(parts)
