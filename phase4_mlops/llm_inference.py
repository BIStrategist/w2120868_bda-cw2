"""Phase 4.2 - Summarise 10 native warehouse records with a lightweight LLM into validated JSON.

Model : gpt-4.1-mini, Microsoft Foundry deployment (Global Standard, Azure OpenAI v1 API)
Auth  : environment variables only (.env locally, never committed):
        AZURE_OPENAI_BASE_URL, AZURE_OPENAI_API_KEY, AZURE_OPENAI_DEPLOYMENT
Flow  : native CSV -> 10 most recent records for a warehouse/product + Python aggregates
        -> versioned system prompt -> JSON-mode completion (temperature 0)
        -> schema + grounding validation (one corrective retry) -> evidence/p4_llm_summary_<group>.json
Usage : python phase4_mlops/llm_inference.py --warehouse W2
        python phase4_mlops/llm_inference.py --product P140
        python phase4_mlops/llm_inference.py --warehouse W1 --dry-run   (prints the prompt, no API call)
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from grounding import build_evidence, load_native, validate_output

PROMPT_FILE = Path(__file__).parent / "prompts" / "system_prompt.txt"


def build_messages(evidence):
    return [
        {"role": "system", "content": PROMPT_FILE.read_text(encoding="utf-8")},
        {"role": "user", "content": "Evidence:\n" + json.dumps(evidence, indent=2)},
    ]


def make_client():
    from openai import OpenAI

    return OpenAI(base_url=os.environ["AZURE_OPENAI_BASE_URL"], api_key=os.environ["AZURE_OPENAI_API_KEY"])


def summarise(evidence, client, model, max_attempts=2):
    """Call the model, validate, retry once with the problems listed. Returns (output, problems, usage)."""
    messages = build_messages(evidence)
    usage, output, problems = 0, None, ["no attempt made"]
    for _ in range(max_attempts):
        resp = client.chat.completions.create(
            model=model, messages=messages, temperature=0,
            response_format={"type": "json_object"},
        )
        usage += resp.usage.total_tokens if resp.usage else 0
        raw = resp.choices[0].message.content
        try:
            output = json.loads(raw)
            problems = validate_output(output, evidence)
        except json.JSONDecodeError as err:
            output, problems = None, [f"invalid JSON: {err}"]
        if not problems:
            break
        messages += [{"role": "assistant", "content": raw},
                     {"role": "user", "content": "Your answer broke these rules: " + "; ".join(problems)
                      + ". Return a corrected JSON object using only values from the evidence."}]
    return output, problems, usage


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--warehouse", default=None, help="warehouse group, e.g. W2 (default)")
    parser.add_argument("--product", default=None, help="product group instead, e.g. P140")
    parser.add_argument("--data", default="data/raw/warehouse_iot_dataset.csv")
    parser.add_argument("--dry-run", action="store_true", help="print the prompt; do not call the model")
    args = parser.parse_args(argv)

    load_dotenv(".env")
    evidence = build_evidence(load_native(args.data), warehouse=args.warehouse, product=args.product)
    if args.dry_run:
        for m in build_messages(evidence):
            print(f"--- {m['role']} ---\n{m['content']}\n")
        return 0

    model = os.environ["AZURE_OPENAI_DEPLOYMENT"]
    output, problems, tokens = summarise(evidence, make_client(), model)
    result = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model_deployment": model,
        "prompt_file": str(PROMPT_FILE.name),
        "group": evidence["group"],
        "record_window": [evidence["aggregates"]["time_from"], evidence["aggregates"]["time_to"]],
        "validation": {"schema_and_grounding_passed": not problems, "problems": problems},
        "total_tokens": tokens,
        "summary": output,
    }
    out = Path("evidence") / f"p4_llm_summary_{evidence['group'].replace(' ', '_')}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    print(f"\n[saved] {out}")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
