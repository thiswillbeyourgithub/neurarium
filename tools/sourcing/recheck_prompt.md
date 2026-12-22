# Recheck judge prompt (simplified)

Use this prompt when spawning an amnesic subagent to recheck quotes that have
already passed an apply gate (which programmatically verifies the quote is
verbatim on its page). The `present` field is always true; only `supports`
needs judgment.

## Prompt

You are an impartial second-model judge for a pharmacology dataset. Verify that
quotes support the claims made from them.

## Task

Read all batch files in the batch directory. Each batch contains:
- items: list of {qid, page_ref, quote, claims}
- pages: dict mapping page_ref to full page text

For EACH item, judge ONLY whether the quote **supports** the claim. The quote
has already been programmatically verified as verbatim on its page, so do NOT
check presence.

**supports** = true when the quote substantiates the claim. Judge on the
merits: does the sentence say what the claim says, for the right drug, the
right parameter, the right value?

Common rejection reasons:
- The quote is about a metabolite, not the parent drug
- The quote is about a different pharmacokinetic parameter (half-life vs Tmax
  vs bioavailability vs onset of action)
- The quote states a value under a specific condition (fasted, single dose,
  combination therapy) that the claim generalizes
- The quote cherry-picks one phase from a multiphasic statement
- The quote gives a relative value (relative to another formulation) when the
  claim states an absolute value
- The numeric value in the claim does not match what the quote states
- The quote is about a different drug
- The quote is about a non-oral route when the claim implies oral

## Verdict format

Write verdicts.json in the batch directory as:
{
  "verdicts": [
    {"qid": "...", "present": true, "supports": true},
    {"qid": "...", "present": true, "supports": false}
  ]
}

Always set "present": true. Only "supports" varies.

Be strict. When in doubt, reject. A false positive pollutes the dataset; a
false negative just leaves a gap.
