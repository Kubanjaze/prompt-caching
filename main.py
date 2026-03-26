import sys
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

import argparse, os, json, warnings
warnings.filterwarnings("ignore")
import pandas as pd
from dotenv import load_dotenv
import anthropic

load_dotenv()
os.environ.setdefault("ANTHROPIC_API_KEY", os.getenv("ANTHROPIC_API_KEY", ""))


def pic50_to_class(pic50: float) -> str:
    if pic50 < 5.0:   return "inactive"
    elif pic50 < 6.0: return "weak"
    elif pic50 < 7.0: return "moderate"
    elif pic50 < 8.0: return "potent"
    else:             return "highly_potent"


def build_system_prompt(df: pd.DataFrame) -> str:
    """Build a large system prompt with full compound reference data (~2000+ tokens)."""
    lines = [
        "You are an expert medicinal chemist specializing in CETP inhibitor SAR analysis.",
        "You have deep knowledge of structure-activity relationships for the following compound library.",
        "",
        "# CETP Inhibitor Compound Library Reference",
        "",
        "## Scaffold Families",
        "- benz: benzanilide derivatives — acrylamide warhead on substituted aniline ring",
        "- naph: naphthylamide derivatives — extended aromatic system for pi-stacking",
        "- ind: indole derivatives — bicyclic N-heterocycle with H-bond donor capability",
        "- quin: quinoline derivatives — bicyclic N-heterocycle with basic nitrogen",
        "- pyr: pyridine derivatives — single-ring N-heterocycle, moderate basicity",
        "- bzim: benzimidazole derivatives — fused imidazole system, dual H-bond capability",
        "",
        "## Activity Classification Thresholds",
        "- inactive: pIC50 < 5.0 (IC50 > 10 uM)",
        "- weak: 5.0 <= pIC50 < 6.0 (IC50 1-10 uM)",
        "- moderate: 6.0 <= pIC50 < 7.0 (IC50 0.1-1 uM)",
        "- potent: 7.0 <= pIC50 < 8.0 (IC50 10-100 nM)",
        "- highly_potent: pIC50 >= 8.0 (IC50 < 10 nM)",
        "",
        "## Full Compound Data",
        "| Compound | SMILES | pIC50 | Class | Family |",
        "|----------|--------|-------|-------|--------|",
    ]
    for _, row in df.iterrows():
        cls = pic50_to_class(row["pic50"])
        fam = row["compound_name"].split("_")[0]
        lines.append(f"| {row['compound_name']} | {row['smiles']} | {row['pic50']:.2f} | {cls} | {fam} |")

    lines.extend([
        "",
        "## SAR Key Insights",
        "1. Electron-withdrawing groups (F, Cl, Br, CF3, CN, NO2) at para position enhance potency in benz series",
        "2. CF3 substitution provides highest potency (pIC50=8.10) in the benz series",
        "3. Disubstitution provides additive potency gain over monosubstitution",
        "4. Ind scaffolds show highest mean potency across all families",
        "5. Pyr scaffolds show lowest mean potency, suggesting suboptimal binding geometry",
        "6. Lipophilicity and electronic effects are both important for potency optimization",
        "7. All compounds in the library pass Lipinski RO5 (fragment-like, MW < 300)",
        "",
        "## Instructions",
        "When asked about a compound, provide:",
        "1. Its activity classification based on pIC50 thresholds above",
        "2. Its scaffold family based on the compound name prefix",
        "3. A brief SAR comment relating the compound to others in its series",
        "",
        "Respond in JSON format:",
        '{"compound_name": "...", "activity_class": "...", "scaffold_family": "...", "sar_comment": "..."}',
    ])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument("--input", required=True)
    parser.add_argument("--n", type=int, default=5, help="Number of sequential requests")
    parser.add_argument("--model", default="claude-haiku-4-5-20251001")
    parser.add_argument("--output-dir", default="output")
    args = parser.parse_args()
    os.makedirs(args.output_dir, exist_ok=True)

    df = pd.read_csv(args.input)
    client = anthropic.Anthropic()

    system_prompt = build_system_prompt(df)
    system_blocks = [
        {"type": "text", "text": system_prompt, "cache_control": {"type": "ephemeral"}}
    ]

    print(f"\nPhase 60 — Prompt Caching Efficiency Demo")
    print(f"Model: {args.model} | Requests: {args.n}")
    print(f"System prompt length: ~{len(system_prompt.split())} words\n")

    results = []
    query_compounds = df.head(args.n)

    for i, (_, row) in enumerate(query_compounds.iterrows()):
        user_msg = f"Classify compound {row['compound_name']} (SMILES: {row['smiles']}, pIC50: {row['pic50']:.2f}). Respond in JSON."
        response = client.messages.create(
            model=args.model,
            max_tokens=256,
            system=system_blocks,
            messages=[{"role": "user", "content": user_msg}],
        )

        usage = response.usage
        cache_create = getattr(usage, "cache_creation_input_tokens", 0) or 0
        cache_read = getattr(usage, "cache_read_input_tokens", 0) or 0

        tag = "CREATE" if cache_create > 0 else ("HIT" if cache_read > 0 else "MISS")
        print(f"  [{i+1}/{args.n}] {row['compound_name']:20s} | "
              f"in={usage.input_tokens:5d} out={usage.output_tokens:3d} | "
              f"cache_create={cache_create:5d} cache_read={cache_read:5d} | {tag}")

        text = ""
        for block in response.content:
            if hasattr(block, "text"):
                text = block.text
                break

        results.append({
            "request": i + 1,
            "compound_name": row["compound_name"],
            "input_tokens": usage.input_tokens,
            "output_tokens": usage.output_tokens,
            "cache_creation_input_tokens": cache_create,
            "cache_read_input_tokens": cache_read,
            "tag": tag,
            "response_text": text[:300],
        })

    # Analyze
    total_input = sum(r["input_tokens"] for r in results)
    total_output = sum(r["output_tokens"] for r in results)
    total_cache_create = sum(r["cache_creation_input_tokens"] for r in results)
    total_cache_read = sum(r["cache_read_input_tokens"] for r in results)
    n_hits = sum(1 for r in results if r["tag"] == "HIT")
    n_creates = sum(1 for r in results if r["tag"] == "CREATE")

    # Cost: Haiku standard=$0.80/MTok, cache_write=$1.00/MTok, cache_read=$0.08/MTok
    cost_uncached = total_input / 1e6 * 0.80
    cost_cached = ((total_input - total_cache_read) / 1e6 * 0.80) + \
                  (total_cache_create / 1e6 * 1.00) + \
                  (total_cache_read / 1e6 * 0.08)
    cost_output = total_output / 1e6 * 4.0
    savings_pct = ((cost_uncached - cost_cached) / max(cost_uncached, 0.0001)) * 100

    report = (
        f"Phase 60 — Prompt Caching Efficiency Demo\n"
        f"{'='*50}\n"
        f"Model:            {args.model}\n"
        f"Requests:         {args.n}\n"
        f"Cache creates:    {n_creates}\n"
        f"Cache hits:       {n_hits}\n"
        f"Cache hit rate:   {n_hits}/{args.n} ({n_hits/args.n:.0%})\n"
        f"Total input tok:  {total_input}\n"
        f"Total output tok: {total_output}\n"
        f"Cache created:    {total_cache_create} tokens\n"
        f"Cache read:       {total_cache_read} tokens\n"
        f"Input cost (uncached): ${cost_uncached:.6f}\n"
        f"Input cost (cached):   ${cost_cached:.6f}\n"
        f"Output cost:           ${cost_output:.6f}\n"
        f"Input savings:         {savings_pct:.1f}%\n"
    )
    print(f"\n{report}")

    with open(os.path.join(args.output_dir, "cache_results.json"), "w") as f:
        json.dump(results, f, indent=2)
    with open(os.path.join(args.output_dir, "cache_report.txt"), "w") as f:
        f.write(report)

    print(f"Saved: {args.output_dir}/cache_results.json")
    print(f"Saved: {args.output_dir}/cache_report.txt")
    print("\nDone.")


if __name__ == "__main__":
    main()
