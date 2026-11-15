"""The ledgered client estimates image prompts from their parts, not len(list)."""
from bima.llm.ledgered import IMAGE_CHARS, prompt_chars


def test_text_prompt_counts_characters():
    assert prompt_chars("abcd") == 4


def test_content_parts_count_text_and_a_fixed_amount_per_image():
    parts = [{"type": "text", "text": "read this"},
             {"type": "image_url", "image_url": {"url": "data:image/png;base64,AAAA"}}]
    assert prompt_chars(parts) == len("read this") + IMAGE_CHARS
