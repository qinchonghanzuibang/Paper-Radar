# User Preferences for Daily Paper Radar

See also: `CHONGHAN_RESEARCH_PROFILE.md` for the detailed research profile and paper-derived ranking rubric.

## Strongly prefer

- Multimodal understanding and reasoning, especially MLLM/VLM reasoning beyond surface VQA.
- Post-training for multimodal models: SFT, RL/RL-style optimization, verifier-guided training, distillation, OPD/GRPO/GSPO-style recipes.
- Data-centric multimodal reasoning: data collection, cleaning, standardization, rationale distillation, quality filtering, difficulty-aware selection, dataset composition, and scaling laws.
- Synthetic multimodal data, especially when generation quality is verified by downstream reasoning utility rather than aesthetics alone.
- Scientific / STEM / diagram / chart reasoning where visual evidence, logical validity, and information utility matter.
- Scientific image generation/synthesis, image-to-code, programmatic/code-driven rendering, inverse validation, visual-dependent QA, and precision-vs-expressiveness analysis.
- VLA, embodied AI, robotics foundation models, GUI/computer-use agents, world models, action/planning benchmarks — especially if tied to data, post-training, evaluation, or agent learning.
- Benchmarks with released code, dataset, leaderboard, evaluation protocol, or reproducible task construction.

## Current active / representative projects

- **MMFineReason / MMFineReason v2**: data-centric multimodal reasoning, long-form visually grounded CoT, teacher distillation, answer verification, consistency checks, difficulty-aware filtering, high-quality data selection, OPD / post-training recipes.
- **SciGenBench / ImgCoder**: scientific image synthesis, scientific diagram generation, image-to-code, programmatic rendering, logical correctness, information utility, inverse validation, and synthetic images for downstream LMM training.
- **Potential PhD direction**: multimodal understanding, post-training, data synthesis, and possible pivot toward embodied AI / VLA / GUI agents.
- **Granularity Axis**: recent work but probably weakly related to future PhD direction; read only roughly unless it connects to controllable multimodal/agent behavior.
- **ImplicitMemBench**: recent work but probably weakly related to future PhD direction; useful mainly for agent learning, behavioral adaptation, and memory evaluation.

## Must Read signals

A paper should become Must Read if it has at least two of:

- Directly improves MLLM/VLM reasoning, multimodal post-training, or data synthesis/selection.
- Provides a reusable data engine, benchmark, verifier, selection strategy, or training recipe.
- Evaluates scientific/diagram/chart reasoning with logical correctness or downstream utility.
- Has clear project-conversion value for MMFineReason v2, SciGenBench/ImgCoder, or future embodied/VLA work.
- Includes meaningful experiments/ablations, open data/code, or reproducible evaluation protocol.

## Maybe

- Video understanding, if it focuses on reasoning, action, planning, interaction, or embodied capabilities.
- Agent memory / implicit behavioral adaptation, only if it suggests transferable evaluation or training ideas for GUI/embodied agents.
- Interpretability / representation editing, only if it connects to controllable reasoning, multimodal models, or agent behavior.

## Usually downrank

- Granularity Axis-like pure social-role prompting, role-conditioned simulation, or representation geometry unless connected to multimodal/agentic reasoning.
- ImplicitMemBench-like generic memory benchmarking unless connected to agent learning, GUI/embodied agents, or transferable implicit adaptation protocols.
- Medical-only VLM or clinical LLM papers without transferable method/evaluation value.
- Low-level image restoration, super-resolution, denoising, deblurring, deraining, compression.
- Pure diffusion / text-to-image generation without reasoning, scientific correctness, benchmark value, or downstream multimodal utility.
- Finance, stock trading, quantum, wireless, hardware-only, accelerator-only papers.
- Generic benchmark papers with no new evaluation insight, no released artifact, and no project-conversion value.

## Report style

- Use a sharp research-advisor tone.
- Prioritize why each paper matters for Chonghan's research taste.
- For each Must Read paper, give one concrete next action.
- Prefer project-conversion ideas over generic summaries.
- Be concise in Feishu chat; keep full reasoning in the Feishu Doc and local markdown report.

## Paper analysis preference

- Do not only explain why a paper is relevant.
- For each important paper, summarize the problem, method, novelty, experiments, main results, limitations, and concrete next action.
- If the abstract does not provide enough experimental details, explicitly say that the detail is not specified in the abstract/metadata and should be verified from the PDF or project page.
