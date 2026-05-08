# User Preferences for Daily Paper Radar

See also: `CHONGHAN_RESEARCH_PROFILE.md` for the detailed research profile and paper-derived ranking rubric.

## Strongly prefer

- Multimodal understanding and generation, especially work that improves model capability rather than only dataset bookkeeping.
- Multimodal post-training: SFT, RL/RL-style optimization, preference optimization, reward models, RLVR/verifiable rewards, GRPO/GSPO, OPD/on-policy distillation, policy distillation, self-improvement, and test-time scaling.
- VLA, embodied AI, humanoid robots, robotics foundation models, robot learning, world models, spatial/action reasoning, and long-horizon planning.
- GUI/computer-use agents when they connect to multimodal models, action policies, post-training, or agent learning.
- Multimodal generation and scientific/image generation papers when they provide model/post-training insights or useful evaluation for generation quality.
- Benchmarks with released code, dataset, leaderboard, evaluation protocol, or reproducible task construction, but generic benchmarks should not rank highly without clear method or project-conversion value.

## Lower-priority support signals

- Data selection, data filtering, difficulty-aware selection, answer verification, and inverse validation are only weak supporting signals. They should not dominate ranking by themselves.
- SciGenBench / ImgCoder-related terms are useful context but should not be high-weight anchors. Avoid over-ranking papers just because they mention scientific images, image-to-code, inverse validation, or visual logic.
- MMFineReason-style data work remains relevant, but Chonghan is currently more interested in post-training / RL algorithms / OPD-like methods than pure data selection.

## Current active / representative projects

- **MMFineReason / MMFineReason v2**: now mainly useful as background for multimodal post-training and reasoning-model recipes; pure data selection / difficulty filtering / answer verification should be weak signals unless tied to RL/OPD or model capability gains.
- **SciGenBench / ImgCoder**: useful background for multimodal generation and evaluation, but related terms should be weak signals unless the paper contributes to model post-training, generation capability, or broader multimodal understanding.
- **Potential PhD direction**: multimodal understanding, post-training, data synthesis, and possible pivot toward embodied AI / VLA / GUI agents.
- **Granularity Axis**: recent work but probably weakly related to future PhD direction; read only roughly unless it connects to controllable multimodal/agent behavior.
- **ImplicitMemBench**: recent work but probably weakly related to future PhD direction; useful mainly for agent learning, behavioral adaptation, and memory evaluation.

## Must Read signals

A paper should become Must Read if it has at least two of:

- Directly improves MLLM/VLM reasoning, multimodal post-training, RL/OPD-style algorithms, VLA/embodied policies, or multimodal generation.
- Provides a reusable data engine, benchmark, verifier, selection strategy, or training recipe.
- Evaluates scientific/diagram/chart reasoning with logical correctness or downstream utility.
- Has clear project-conversion value for multimodal post-training/RL, VLA/embodied/humanoid work, GUI agents, or multimodal generation.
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
