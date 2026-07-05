# LegalLint 3-Minute Demo Script

## 0:00 - 0:30: Set Up The Problem

"Legal teams and city staff often compare long regulation sets manually. LegalLint is not a legal chatbot. It is a formal contradiction detector. The LLM converts text into structured rules, and Z3 checks whether those encoded rules can all be true together."

Open `http://localhost:8000`.

## 0:30 - 1:10: Load And Split Clauses

Click **Load Demo Data**.

Say: "This seed file contains realistic fictional building-code clauses. It includes a sprinkler requirement, a historic-landmark prohibition, a redundant sprinkler rule, and ordinary unrelated clauses."

Click **1. Split Clauses**.

Point at the clause panel.

Say: "The ingest stage is separate and inspectable. We are not sending one opaque blob into a model."

## 1:10 - 1:50: Formalize Rules

Click **2. Extract Rules**.

Point at the JSON editor.

Say: "Each clause becomes a typed JSON rule: modality, actor, controlled action, and conditions. The controlled vocabulary is critical because Z3 can only compare normalized terms."

If no Anthropic key is configured, point at the warning.

Say: "For local demo reliability, this run used the transparent fallback formalizer. With an API key, the same endpoint calls Anthropic and validates the JSON with Pydantic."

## 1:50 - 2:35: Show The Proof

Click **3. Run Z3**.

Point at the contradiction report.

Say: "Here is the key output. One encoded rule requires `install_sprinkler_system`; another prohibits it. Their conditions can overlap: a residential building over 75 feet can also be a historic landmark."

Point at the unsat core.

Say: "This is the proof object. Z3 tracked the two rule assertions and returned them as an unsat core. The confidence badge means mathematically proven for these encoded rules, not legally proven in the real world."

## 2:35 - 3:00: Redundancy, Gap, And Guardrail

Point at the redundancy and gap findings.

Say: "The same pipeline also flags redundant rules and sampled uncovered cases. The JSON remains editable, so a human can correct extraction errors and rerun the solver."

Close with:

"LegalLint keeps the LLM boxed into extraction and explanation. The contradiction claim comes from the solver."
