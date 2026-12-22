# Pipeline Architecture

Two independent stages. The certified spec is a valid terminal output of Stage 1 and the required input to Stage 2.

---

## Stage 1 -- Symbolic Scaffolding

The two build phases share one pipeline. The **1-unit baseline** is the core module -- it exercises every layer except the interlock and is a shippable benchmark on its own. The **2-unit expansion** reuses the baseline as a module and adds an interlock to chain a second theory. 3-unit is deferred.

### Baseline -- 1-unit (pair-exclusion)

One theory, one predation graph `G`. The contrastive dyad is a single puzzle at two capacities: the **SAT twin** at `cap = tau(G)` and the **UNSAT twin** at `cap = tau(G) - 1`. The twins differ by exactly one constraint -- the capacity -- and there is no interlock.

Input: desired properties. Output: certified spec + formal record.

```mermaid
flowchart TB
    PROPS["Desired properties<br>(L_min · N_paths · SAT/UNSAT · tau(G))"]

    subgraph GEN_LOOP["Generator -- reverse-calibration proposal"]
        direction LR
        TOPO["Propose predation graph G<br>(topology + N objects)"]
        THR["tau(G) sets threshold k<br>twins: cap=k SAT, cap=k-1 UNSAT"]
        TOPO --> THR
    end

    TAU["tau(G) pre-filter<br>Koenig / bipartite matching<br>polynomial -- no solver needed"]

    subgraph VLAYER["Verifier layer"]
        direction TB
        Z3["Z3 BMC  (primary)<br>-> SAT certificate<br>-> L_min, N_paths"]
    end

    FILT["3-part filter<br>SAT twin SAT · UNSAT twin UNSAT<br>single minimal defect"]
    CERT_SPEC[/"Certified spec<br>+ formal record"/]

    PROPS --> GEN_LOOP
    GEN_LOOP -->|"candidate graph G"| TAU
    TAU -->|"tau(G) != requested threshold -- reject"| GEN_LOOP
    TAU -->|"tau(G) = requested threshold"| VLAYER
    TAU -.->|"cap=k-1 < tau(G): structural UNSAT proof -- cross-checks Z3"| Z3
    VLAYER --> FILT
    FILT -->|"filter fails -- reject"| GEN_LOOP
    FILT -->|"all three pass"| CERT_SPEC
```

`tau(G)` is the minimum vertex cover of the predation graph `G`, computable in polynomial time on bipartite `G` via Koenig's theorem. Bipartiteness is checked first (O(V+E)); a non-bipartite `G` is rejected before the matching is computed. It is the capacity threshold: any boat capacity below `tau(G)` is structurally UNSAT, provable without running the solver -- which is what lets it serve both as the generator's pre-filter and as the independent cross-check on Z3's UNSAT certificate. The two roles act on different operands and never collide: as a **pre-filter** tau(G) is compared to the *requested threshold* to accept or reject the proposed graph `G`; as a **cross-check** the accepted graph's *lower twin capacity* (`tau(G) - 1`) is compared to tau(G) to prove that twin UNSAT. One computed value, two comparisons at different stages.

**Theory boundary -- non-bipartite predation.** The bipartite assumption is load-bearing throughout pair_exclusion: every polynomial shortcut depends on it. A non-bipartite predation graph would constitute a distinct theory, not an extension of pair_exclusion, for the following reasons:

| Component | pair_exclusion (bipartite) | non-bipartite theory |
|---|---|---|
| tau(G) pre-filter | Polynomial -- Koenig / bipartite matching | Unavailable -- vertex cover is NP-hard on general graphs |
| `is_alcuin_deadlocked` | Exact polynomial-time Csorba §7.2 bipartite $s$-$t$ min-cut check in `theories/pair_exclusion/prefilter.py` (`0 FP`, `0 FN` for all `tau >= 1` and all `n`), plus dual max-flow UNSAT certificate helpers (`alcuin_deadlock_certificate`, `verify_alcuin_deadlock_certificate`), verified across all `7,037` `tau >= 1` `annotated_n4..n10.json` entries, `63/63` E32 Tier-1 FNs, and seeded `solve_nx` sweeps (`tests/theories/pair_exclusion/test_csorba_deadlock.py`). Lean 4 `CsorbaSmallBoat.lean` formalizes Theorem 3.1 (`csorba_theorem_3_1`) + bipartite multiple-MVC, cross-MVC, and unique-independent-MVC algebraic reduction (`csorba_unique_independent_mvc_iff`) for all `tau >= 1`, and `Deadlock.lean` / `Tier23Soundness.lean` prove unconditional soundness of the historical v3 Tiers 1–3 (`evacuation_two_shuttle_solvable_gen` proves `m_constr <= 2*tau` SAT for all `tau >= 1`). | No equivalent; solver must decide UNSAT |
| Slack Ladder Principle | Confirmed exact classifier for ¬deadlocked entries (n<=10); reduced in Lean 4 to `FwdNonempty` (modulo §7.2 step 3 `Safe G left` spec fix) | Depends on tau(G) pre-filter; loses all confirmed tiers |
| Classification table | Complete for n<=9; certified for most entries at n<=10 | Must be rebuilt from scratch |
| Three-solver pipeline, gates, BFS, Z3 | -- | Retained unchanged -- all theory-agnostic |

The polynomial pre-filter gap means the generator falls back entirely to the solver for candidate rejection (see **② generators/** below). This is architecturally valid -- the pipeline supports it -- but throughput drops significantly and the structural pre-filter value (O(1)-O(polynomial) rewrite rules that eliminate solver calls) is lost entirely.

**Note on K₃ (triangle).** The pre-architecture brainstorm (`puzzle_tools/gemini_brain_storm_extraction.md`, topology table) lists triangle K₃ with tau(G)=2 as a pair_exclusion topology. This is incorrect: K₃ is an odd cycle and therefore non-bipartite. tau(G)=2 is the right answer (minimum vertex cover of K₃ is 2), but it cannot be computed via Koenig -- it requires exhaustive enumeration over 2ⁿ vertex subsets or a general solver. At small N (n<=8) the cost difference is negligible; at larger N it matters. K₃ belongs to the non-bipartite theory, not pair_exclusion.

The generator runs under a fixed proposal budget. If no candidate clears all three gates within the budget, the requested properties are reported infeasible -- the loop does not run unbounded.

The certified spec can be used directly: ablation tables, benchmark records, SAT/UNSAT probes, formal record values. Stage 2 is optional.

#### Gates (1-unit)

Run in order; each gate is a rejection condition returning a signal to the generator:

| Gate | Condition | Failure signal |
|---|---|---|
| Pre | `start` and `goal` are both valid states under the theory's structural constraints (P-time check, no solver) | Start or goal violates theory constraints -- spec is malformed; re-propose |
| 1 | SAT twin (`cap = tau(G)`) is SAT | SAT twin returned UNSAT -- candidate inconsistent; re-propose |
| 2 | UNSAT twin (`cap = tau(G) - 1`) is UNSAT | UNSAT twin returned SAT -- twin construction may be incorrect for this spec; re-propose |
| 3 | UNSAT twin is UNSAT solely due to the capacity constraint -- verified by running the solver on the UNSAT twin at `capacity = len(objects)` (trivial upper bound) and asserting SAT | UNSAT twin is UNSAT even at unconstrained capacity -- goal is structurally unreachable regardless of capacity (e.g. disconnected target, escort unable to cross); re-propose G |

Gate 2 is cross-checked structurally: `cap = tau(G) - 1 < tau(G)` is an UNSAT proof independent of Z3.

Gate 3 is the minimal-defect check: the capacity must be the *only* constraint separating the twins. It verifies this by running the solver on the UNSAT twin at `capacity = len(objects)` (a trivial upper bound -- no crossing can require more objects than exist) and asserting the result is SAT. If the UNSAT twin remains UNSAT even with unconstrained capacity, the goal state is structurally unreachable for a reason independent of capacity -- e.g. the escort cannot reach the goal bank under the predation rules, or the goal state is disconnected from start in the transition graph. Gate 1 does not catch this: it confirms the SAT twin is SAT at `cap = tau(G)`, but does not prove the UNSAT twin would become SAT if capacity were raised. Implementing Gate 3 as "set cap back to tau(G) and assert SAT" is a tautology -- it always passes because Gate 1 already established that result.

### Expansion -- 2-unit composition

The 2-unit pipeline reuses the baseline as a module and adds one thing: an **interlock** that feeds a second theory's solved model into the pair-exclusion unit's input spec -- e.g. a logic puzzle whose unique solution sets the capacity `k`. The contrastive dyad then ranges over the whole chain (SAT at the threshold vs UNSAT one step below) instead of a single scalar twist.

Everything the baseline certifies is unchanged. The interlock layer (④ below) exists **only at >=2 units**; at 1 unit it is absent. This is also the first configuration that tests the theory-agnostic claim: a single theory cannot validate `theories/base.py` substitutability, but two different theories chained through an interlock can.

3-unit (chained interlocks, U1->U2->U3) is deferred -- it adds chain-length management and minimal-core analysis across multiple interlock boundaries over 2-unit, but no new architectural surface.

### Module abstraction

The 2-unit expansion expressed at module-boundary level. The concrete tools (Z3, tau(G)) become implementation details inside named modules; the interlock becomes a first-class architectural layer. This view is theory-agnostic -- tau(G) and capacity are pair-exclusion specifics that live inside `② generators/` and `③ theories/`, not at the pipeline level. The 1-unit baseline is this same pipeline with the ④ interlocks layer removed and the two `theories/` nodes collapsed to one.

```mermaid
flowchart LR
    PROPS(["① Desired properties"])

    subgraph GENS["② generators/"]
        BSY["backward_synthesizer"]
    end

    T1["③ theories/  U1"]

    subgraph ILBOX["④ interlocks/"]
        ILC["interlock"]
    end

    T2["⑤ theories/  U2"]

    subgraph VER["⑥ verifiers/"]
        direction TB
        GATE["gates.py"]
        RV["theory.validate_witness"]
        MU["mus_core"]
        GATE --> RV
        GATE --> MU
    end

    CERT(["⑦ Certified math wireframe"])

    PROPS --> GENS
    GENS -->|"candidate spec"| T1
    T1 -->|"model_U1"| ILC
    ILC -->|"spec_U2"| T2
    T1 -->|"U1 record"| GATE
    T2 -->|"U2 record"| GATE
    GATE -->|"↺ failing gate #"| GENS
    GATE -->|"pass"| CERT
```

#### ① Desired properties
Target values the generator is optimised toward. `SAT/UNSAT` is universal; `L_min` and `N_paths` are pair-exclusion (path-planning) metrics -- a theory whose models are static assignments rather than paths supplies its own structural targets in their place. `tau(G)` is the pair-exclusion pre-filter target.

#### ② generators/ -- `backward_synthesizer`
Targets the critical threshold of U2 and back-propagates to engineer a U1 spec that forces that deficit. (At 1 unit there is no U2: the same module reverse-calibrates topology -> tau(G) with no cross-unit back-propagation.) Polynomial pre-filtering before any solver runs is a general principle, not a pair-exclusion detail -- a theory-specific structural invariant discards impossible candidates cheaply. For pair-exclusion that invariant is tau(G) (Koenig / bipartite matching); a theory with no polynomial equivalent falls back to the solver, trading throughput for coverage.

#### ③⑤ theories/ (one instance per unit)
Each instance implements `theories/base.py`. Runs the domain-specific solver for its unit; produces two outputs: a `model` object (consumed by `④`) and a formal record (consumed by `⑥`). The theory is substitutable -- adding a new logic type requires one new file in `theories/`, no changes elsewhere.

#### ④ interlocks/ -- interlock
Translates the U1 solved model into U2's input spec via one of three adapter types:
- `scalar_binding` -- integer/boolean value injection (e.g. `capacity = k`)
- `state_mapping` -- domain translation (e.g. `Knight -> Bank 'L'`)
- `state_mutation` -- consumptive resource subtraction; linear logic semantics; apply exactly once

**Single-pass criterion:** a clean interlock is computable single-pass -- no loops, no backtracking, no search. If it needs any of those it is a hidden unit (NP-time) and must be promoted to a `theories/` unit. The single-pass test is what enforces `state_mutation`'s exactly-once discipline; without it the interlock can silently drop or repeat a mutation, and the corruption surfaces only at a downstream gate -- if at all.

#### ⑥ verifiers/
- `gates.py` -- **4-part filter** (2-unit; the 1-unit baseline uses the 3-gate filter above), run in order; each gate is a rejection condition:

  | Gate | Condition | Failure signal to ② |
  |---|---|---|
  | 1 | U1 isolated SAT | U1 spec internally broken -- re-propose U1 |
  | 2 | U2 isolated SAT at its baseline parameters (capacity, for pair-exclusion) | U2 threshold wrong -- re-calibrate boundary |
  | 3 | Combined chain UNSAT | Interlock not reaching critical threshold -- strengthen U1 constraints |
  | 4 | Single minimal defect across full chain | Over-determined (a second constraint also carries the UNSAT) or trivial (the core sits inside one unit) -- remove one constraint from U1 or U2 |

  Gate ordering matters: earlier gates have lower computational cost. Gate 4 (`mus_core`) only runs when Gates 1-3 pass.

- `theory.validate_witness` -- P-time pure Python solution replay, supplied by each theory via `TheoryBase.validate_witness`; independent of the solver; runs on the isolated-SAT witnesses from Gates 1-2 before the chain reaches Gate 4
- `mus_core` -- enumerates the combined chain's minimal unsatisfiable cores (`marco.py` / QuickXplain); Gate 4 passes only if there is a single minimal core, it spans the chain (not trivially inside one unit), and removing the one distinguishing constraint restores SAT; Gate 4 only

The coupling is asymmetric: `verifiers/` can stand alone; `generators/` cannot -- the verifier is its only validation path. The rejection arrow `↺` in the diagram carries a gate index, not just a binary fail signal. Each gate failure requires a different adjustment strategy: a Gate 1 failure means re-propose U1; Gate 3 means strengthen U1 constraints; Gate 4 means loosen a constraint to remove the second defect. A binary signal would force the generator to re-run diagnostics it just paid for.

#### ⑦ Certified math wireframe
A contrastive dyad. At 1 unit: one puzzle at `cap = tau(G)` (SAT twin) vs `cap = tau(G) - 1` (UNSAT twin), differing by the capacity alone. At 2 units: the U1->U2 chain, SAT at the threshold and UNSAT one step below, with a single minimal, chain-spanning defect -- relaxing the one distinguishing constraint restores SAT. Either way, packaged as a formal record (`L_min`, `N_paths`, SAT/UNSAT certificate). Valid terminal output on its own. Required input to Stage 2.

---

What this view adds over the concrete diagram:

| Element | Concrete diagram | Module abstraction |
|---|---|---|
| Proposal strategy | Reverse-calibration (topology -> tau(G) threshold at 1 unit; U2 -> U1 at 2) | `generators/backward_synthesizer` -- substitutable with any sampler |
| Solvers | Z3 BMC named explicitly | `theories/` instances -- any solver implementing the base class |
| Unit bridge | Implicit (single-unit only) | `interlocks/` as a named layer -- scalar, state-mapping, or state-mutation |
| Pre-filter | tau(G) as a standalone node | Edge label inside `generators/` -- implementation detail of the sampler |
| Verification | Named Z3 node | `verifiers/gates · replay · mus_core` -- same gates, module-level address |

The two `theories/` nodes are separate instances of the same base class (`theories/base.py`), not different modules. A new logic theory (e.g. LTL) requires one new file in `theories/` and zero changes elsewhere.

---

## Solver verification

Two cross-cutting mechanisms the pipeline needs, described here as design proposals. A theory config object that fixes the data contract between generator, theory, and verifier is not yet implemented. The dual-solver cross-check is now implemented for pair_exclusion with two independent solvers: a NetworkX state-graph solver (`theories/pair_exclusion/solver_nx.py`, via `--cross-check`) and a Clingo/ASP solver (`theories/pair_exclusion/solver_asp.py`, via `--cross-check-asp`). All three solvers (Z3+BFS, NetworkX, Clingo) are architecturally distinct -- SMT bounded model checking, explicit state-graph traversal, and declarative rule compilation with CDNL respectively. The general agree-gate across arbitrary theories remains a proposal.

### Theory config -- data contract

A single config object fixes, per theory, what the generator proposes and what the verifier expects. Swapping a theory becomes a config change, not a pipeline change.

```mermaid
flowchart LR
    CFG["theory_config<br>(spec schema)"]
    CFG -->|"target properties<br>+ candidate format"| GEN["generators/"]
    CFG -->|"input spec format<br>+ output contract"| TH["theories/"]
    CFG -->|"expected record schema"| VER["verifiers/"]
```

### Dual-solver cross-check

A candidate is run through two independent solvers; a result is certified only when they agree. Disagreement is a rejection, never a silent pass.

```mermaid
flowchart TB
    SPEC["Candidate spec"]
    SPEC --> SA["Solver A -- primary<br>Z3 BMC -> SAT certificate"]
    SPEC --> SB["Solver B -- structural<br>tau(G) proof -> UNSAT certificate"]
    SPEC --> SC["Solver C -- NetworkX<br>state-graph -> SAT, L_min, N_paths"]
    SPEC --> SD["Solver D -- Clingo/ASP<br>declarative rules -> SAT, L_min, N_paths"]
    SA --> CMP{"All agree?"}
    SB --> CMP
    SC --> CMP
    SD --> CMP
    CMP -->|"yes"| CERT["Certified result"]
    CMP -->|"no"| FLAG["Disagreement -- reject, do not certify"]
```

For pair-exclusion all four are implemented: Z3 BMC (primary, all runs), tau(G) structural proof (UNSAT twin, free), NetworkX state-graph (`--cross-check`), Clingo/ASP (`--cross-check-asp`). For step-precedence two are implemented: NetworkX topological sort (primary), stdlib graphlib + bitmask DP (`--cross-check`, via `theories/step_precedence/solver_graphlib.py`). The `solver_agreement` field in each catalog entry records which solvers were run and agreed. The general agree-gate across arbitrary theories remains a proposal - each theory must supply its own independent solver(s).

---

## Stage 2 -- Prose Wrapper

Input: certified spec -- a contrastive dyad (SAT twin + UNSAT twin) from Stage 1. `LLM_W` wraps both twins into a single narrative; scoring requires both halves correct. Output: certified prose.

```mermaid
flowchart TB
    CERT_SPEC[/"Certified spec<br>(from Stage 1)"/]
    LLM_W["LLM prose wrapper<br>Spec -> NL prose<br>@ distribution level 0 - 8"]
    LLM_E["LLM extractor<br>NL prose -> extracted spec"]
    ISO["Equivalence check<br>conflict-graph iso (nx.is_isomorphic)<br>+ capacity + start/goal/escort check -- no solver"]
    RET{{"Pass?"}}
    CERT_P[/"Certified prose"/]

    CERT_SPEC --> LLM_W
    LLM_W --> LLM_E
    LLM_E --> ISO
    ISO --> RET
    RET -->|"No -- retry (max 3)"| LLM_W
    RET -->|"Yes"| CERT_P
```

#### LLM_W / LLM_E -- generation and extraction
The **distribution level** (0-8) sets how far the surface prose is dispersed from the formal constraints: level 0 states each rule directly; higher levels split rules across non-adjacent paragraphs, encode them as implicit entailments, or spread them across documents. `LLM_W` is single-pass at L0-L3. At L4+ it switches to a two-pass structure: Pass 1 assigns each constraint clause to a named paragraph slot; Pass 2 fills the slots with prose, with decorative objects carrying explicit inertness markers and hard constraints using strict modal verbs ("cannot", "will inevitably") -- never soft preferences. Below L4 the blueprint is superfluous; above it, single-pass coherence collapse is near-certain.

`LLM_E` uses a chain-of-thought scratchpad: LLM lists raw constraints before emitting the JSON schema. Prevents greedy JSON emission before multi-paragraph clauses are resolved.

#### Equivalence check
The equivalence check is a theory-supplied contract: `equivalence_check(spec_orig, spec_extr) -> bool`. For pair-exclusion it is **conflict-graph isomorphism plus capacity equality plus role verification under the isomorphism** -- `nx.is_isomorphic` on the two predation graphs, `k_extr == k_orig`, and -- under the bijection φ that witnesses the isomorphism -- `spec_extr['escort'] == φ(spec_orig['escort'])`, `start` and `goal` states match under φ. (`k_orig` is the SAT twin's capacity, tau(G); the UNSAT twin's capacity k-1 is derived from it, so a single capacity check covers both halves of the dyad.) Graph topology and capacity alone are insufficient: the spec allows arbitrary `start` and `goal` states, so a permuted extraction that maps objects to different roles -- escort on the wrong bank, start and goal swapped -- passes an unattributed isomorphism check but encodes a different puzzle. Isomorphism (not string equality) absorbs naming drift (`Vulpes` for `Fox`) while the role checks catch permutations that preserve topology but change the puzzle. No solver runs in Stage 2: two specs that agree on conflict graph, capacity, and object roles encode the same puzzle -- `L_min`, `N_paths`, and SAT/UNSAT all follow. Two distinct puzzles cannot share an isomorphic conflict graph with matching roles, and a dropped or spurious conflict edge fails the topology check immediately. A theory whose spec is not a graph (e.g. a logic formula) supplies its own `equivalence_check` -- symbolic equivalence via its solver -- behind the same contract; Stage 2 itself stays theory-agnostic and solver-free.

#### Retry loop and terminal failure
Three attempts with `error_reason` logged on each rejection from the equivalence check. If all three fail, the pipeline raises a hard failure -- no silent pass-through to `CERT_P`. Upstream caller decides whether to change distribution level, adjust the generation prompt, or abandon the spec.

---

## Key boundaries

| Boundary | What it enforces |
|---|---|
| tau(G) pre-filter | Prunes candidates before Z3 runs -- no solver overhead for structurally impossible specs |
| Z3 primary / tau(G) cross-check | Z3 produces the SAT certificate and path metrics (L_min, N_paths); tau(G) proves the UNSAT twin structurally (capacity < tau(G)) -- independent confirmation from the opposite direction |
| 4-part filter | Qualifies a candidate as a valid contrastive dyad: both units SAT in isolation, combined UNSAT, a single minimal defect -- capacity is the sole distinguishing constraint, confirmed by asserting SAT at unconstrained capacity (not by restoring `tau(G)`, which is tautological) |
| Equivalence check | Theory-supplied `equivalence_check(spec_orig, spec_extr)`. For pair-exclusion: conflict-graph isomorphism + capacity equality + role verification under the isomorphism (escort, start, goal). Graph topology + capacity alone is insufficient -- a permuted extraction that maps objects to different roles passes topology but encodes a different puzzle. Stage 2 carries no Z3 dependency |
| Retry loop | Treats LLM extraction as probabilistic; 3 attempts at ~80% per-attempt -> 99.2% pipeline yield |

## Known limitations

Failures the pipeline does not currently detect:

- **Equivalence is only as complete as the compared object.** For pair-exclusion, conflict graph, capacity, escort, and boundary state mappings capture the full puzzle, so extraction errors -- dropped, added, or altered conflict edges, wrong escort, permuted start/goal -- are all caught; the check is exact, not approximate. For a richer theory whose semantics are not fully captured by its `equivalence_check` object, a semantically-wrong extraction that preserves that object would still pass. The gate is exactly as strong as the theory's chosen equivalence relation.
- **Correlated LLM drift.** If `LLM_W` corrupts a rule into narrative and `LLM_E` inverts that exact narrative back to the original constraint, the extracted spec matches the original conflict graph even though the prose does not enforce the intended puzzle. Shared model priors make this failure mode more likely when both roles use the same model family.
- **Z3 is the sole trust anchor for SAT without cross-check.** tau(G) independently confirms UNSAT on bipartite graphs. When `--cross-check` is used at catalog build time, the NetworkX state-graph solver (`solver_nx.py`) independently confirms SAT, L_min, and N_paths via a distinct architecture (state enumeration + graph query vs. BMC + BFS). Without `--cross-check`, the SAT certificate rests on Z3 alone. No independent DRAT/Alethe proof checker validates it in either case.

## Sources

- `puzzle_tools/verifier_tool_build.md` -- verifier architecture, correctness protocol, tool status table
- `puzzle_tools/gemini_brain_storm_extraction.md` -- reverse-calibration proposal strategy (§1), graph isomorphism gate (§2-3; superseded -- §2-3 proposes transition-graph iso; this design uses conflict-graph iso instead, which is complete for pair-exclusion and carries no solver dependency), retry loop (§3), architecture separation diagram (§Build direction)

---

## Implementation status (as of 2026-09-30)

Where the current build matches, deviates from, or extends the design above.

### Deviations

**Stage 2 certifies single specs; dyad framing is deferred to L4+.** `certify_prose.run(spec, ...)` certifies one spec at a time. This is correct for the current stage. The UNSAT twin is not a separately generated artifact -- it is analytically derived from the SAT twin in Stage 1 (pair_exclusion: same spec at `cap = tau(G) - 1`; step_precedence: same DAG plus one back-edge that closes the minimal cycle recorded in `unsat_certificate`). Stage 1 outputs both. Stage 2 prose certification is extraction-fidelity testing -- does the extractor recover the spec from the prose? -- and that test is structurally identical whether the spec is SAT or UNSAT. The UNSAT spec does not require separate round-trip certification: the `unsat_certificate` already in the spec JSON is the formal proof, and a human or AI with the answer key can derive the UNSAT variant directly.

The dyad framing in the architecture above conflated two things: (1) wrapping both twins into a single narrative so the threshold is implicit, and (2) confirming both survive round-trip extraction. Concern (2) is trivially satisfied by running `certify_prose` twice. Concern (1) -- threshold communication -- requires that the narrative never states the capacity as a number; the reader must infer it from story constraints alone. That is an L4+ encoding problem, not an L0--L3 one. The two-pass wrapper required at L4+ is also the right place to slot in dyad framing: Pass 1 assigns both twins' constraint clauses to named paragraph slots; Pass 2 fills them, with the capacity appearing only as a narrative entailment. Below L4, single-spec certification is the correct scope.

**Distribution levels 0--3 only.** L4--L8 and the two-pass blueprint (slot-assignment pass -> slot-fill pass) are not implemented.

**No chain-of-thought scratchpad in the extractor.** The current extractor prompt instructs "Output ONLY a JSON object" -- the opposite of the scratchpad design. Assessment: the scratchpad rationale is sound. Greedy JSON emission before a model has read all paragraphs is a real failure mode when constraints are split across non-adjacent sections. It is not needed at L0--L3, where constraint density is low enough that direct structured output works. The semantic fallback in `prose_to_spec.py` -- retry without `response_format` when `start`/`goal` return empty dicts -- covers the one structured-output failure mode observed at current levels (structured-output mode suppresses inference for `dict[str, str]` fields, returning `{}` rather than applying positional rules). Revisit at L4+, where two-pass wrapping is already required and a scratchpad pass would compose naturally with the slot-assignment pass.

### Extensions not in this design

| Addition | Location | Notes |
|---|---|---|
| Vocab system (`--vocab DOMAIN`) | `prose/prompts/step_precedence/vocab/*.json` | Presentation-layer label substitution at wrapper time; addresses open-world knowledge leakage from domain-labelled entities - a failure mode not anticipated in this design |
| Closed-world wrapper instruction | `prose/prompts/step_precedence/wrapper_l*.txt` | Prevents models from inferring edges from domain knowledge not present in the spec; required because real-world labels import physical causal priors regardless of instruction |
| `_prose_evaluation: false` spec marker | Spec JSON files | Separates memorisation regression (canonical puzzles in LLM training data) from encoding evaluation; a pass on a canonical puzzle does not distinguish recall from round-trip encoding |
| DSPy bootstrap / training pair export | `prose/dspy_bootstrap.py` | LabeledFewShot demo injection; `--format training` certificate export; not part of the core certify loop |
| step_precedence in Stage 2 | `prose/prompts/step_precedence/` | This design positions step_precedence as a Stage 1 second theory for 2-unit composition via interlocks. The prose pipeline has been extended to cover it as a standalone Stage 2 target as well |

