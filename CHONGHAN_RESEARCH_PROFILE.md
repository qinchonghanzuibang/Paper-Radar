# Chonghan Research Profile for Paper Radar

Last updated: 2026-05-08

## Core PhD Taste

Paper Radar should optimize for papers that help Chonghan build a PhD direction around:

- Multimodal understanding and generation, especially capability-oriented MLLM/VLM work.
- Multimodal post-training as the strongest current interest: SFT, RL/RL-style optimization, preference optimization, reward models, RLVR/verifiable rewards, GRPO/GSPO, OPD/on-policy distillation, policy distillation, self-improvement, and test-time scaling.
- Future-facing embodied directions: VLA, embodied AI, humanoid robots, robotics foundation models, robot learning, world models, spatial/action reasoning, and long-horizon planning.
- GUI/computer-use agents when connected to multimodal policies, action learning, post-training, or agent learning.
- Multimodal generation and scientific/image generation are relevant, but SciGenBench-specific terms such as inverse validation / image-to-code / visual logic should be weak support signals rather than strong ranking anchors.
- Data selection, difficulty-aware filtering, and answer verification are low-priority support signals; do not over-rank papers just because these terms appear.

## Representative Recent Papers

### MMFineReason — relevant background, strongest only when tied to post-training/RL

**Direction:** multimodal data cleaning, synthesis, selection, and post-training for reasoning VLMs.

**Key takeaways for Radar:**

- Treat multimodal reasoning as primarily a data-centric problem, not only model scaling.
- Strong signals now should be post-training/RL/OPD or model-capability recipes. Teacher distillation is useful; answer verification, consistency checks, difficulty-aware filtering, and pure data selection are weak support signals only.
- Favor papers that expose concrete data recipes and ablations: what data was collected, how it was cleaned, how rationales were generated, how correctness was verified, and what subset or curriculum actually matters.
- Particularly valuable if a paper shows small high-quality subsets outperforming larger noisy datasets, or if it provides actionable post-training recipes for Qwen/LLaVA-style VLMs.

### SciGenBench / ImgCoder — relevant background, not a strong ranking anchor

**Direction:** scientific image generation as a source of accurate, useful multimodal reasoning data.

**Key takeaways for Radar:**

- Prefer papers evaluating whether generated images are scientifically/logically correct, not merely visually appealing.
- Scientific image generation / image-to-code / inverse validation / visual logic are weak support signals. They matter mainly when connected to multimodal generation capability, model post-training, or broader downstream LMM gains.
- Favor work that studies the precision–expressiveness trade-off between pixel-based T2I and programmatic synthesis.
- Boost papers that connect generation quality to downstream multimodal reasoning performance or synthetic-data scaling.

### Granularity Axis — weak future relevance

**Direction:** representation analysis and activation steering for social-role granularity in LLMs.

**Radar implication:** useful background for interpretability / controllable behavior, but likely not central to Chonghan's PhD direction. Do not over-rank pure role-conditioning, social simulation, or representation-geometry papers unless they connect to multimodal reasoning, agents, embodied behavior, or post-training.

### ImplicitMemBench — weak-to-medium future relevance

**Direction:** implicit memory benchmark for LLM agents.

**Radar implication:** relevant only when agent learning, behavioral adaptation, memory, or embodied/GUI agents are involved. Do not over-rank generic memory benchmark papers unless they suggest a transferable evaluation protocol or agent-training idea.

## Ranking Rubric

### Must Read if the paper has at least two of:

- Directly improves MLLM/VLM reasoning, multimodal post-training, RL/OPD-style algorithms, VLA/embodied policies, or multimodal generation.
- Provides a concrete reusable data engine, benchmark, verifier, selection strategy, or training recipe.
- Evaluates scientific/diagram/chart reasoning with logical correctness or downstream utility.
- Has strong project-conversion value for multimodal post-training/RL, VLA/embodied/humanoid work, GUI agents, or multimodal generation.
- Includes meaningful experiments/ablations, open data/code, or a reproducible evaluation protocol.

### Maybe if:

- Topic is adjacent but the method is generic or insufficiently grounded in multimodal reasoning.
- It is a benchmark without clear new evaluation insight or no obvious project conversion path.
- It is embodied/VLA/agent-related but lacks data/post-training/evaluation relevance.

### Downrank / Skip if:

- Pure low-level vision generation/restoration without reasoning, scientific correctness, or downstream utility.
- Medical-only/finance/quantum/wireless/hardware papers without transferable methodology.
- Pure role-play/social-simulation/representation-analysis work unless connected to multimodal or agentic reasoning.
- Generic memory papers unless they address implicit behavioral adaptation or agent learning in a way that can transfer to embodied/GUI agents.

## Report Expectations

For each important paper, do not just say why it is relevant. Extract:

- Problem
- Method / data pipeline / training recipe
- Novelty
- Experiments and evidence
- Limitations / caveats
- Project connection
- One concrete next action for Chonghan
