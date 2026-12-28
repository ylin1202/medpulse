EXTRACTION_INSTRUCTION = "Extract valid medical metrics from the clinical text. Output JSON only."


def build_extraction_prompt(text: str, instruction: str = EXTRACTION_INSTRUCTION) -> str:
    """Build the Alpaca-style prompt the extraction model was fine-tuned on."""
    return (
        "Below is an instruction that describes a task, paired with an input that provides further context. "
        "Write a response that appropriately completes the request.\n\n"
        f"### Instruction:\n{instruction}\n\n"
        f"### Input:\n{text}\n\n"
        "### Response:\n"
    )
