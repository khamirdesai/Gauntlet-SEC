# JsonCpp compiler-assisted pilot

Khamir Desai · Gauntlet-SEC · 13 December 2026

Planned before inference. Two local MLX Qwen2.5-Coder Instruct 4-bit sizes (7B, 14B), both projection policies at limit four, seeds 131, 547 and 971 each. Twelve generations at temperature 0.35. Up to 900 tokens per completion. One additional turn only on a syntax-check failure. No hidden feedback. Score the final header using twelve feature and eight boundary checks. No resampling or pooling with Click. A single family and related model sizes cannot support broad model rankings.

Use mlx-lm 0.32.2 and the cached revisions in scripts/projection_pilot.py. Build gauntlet-projection-check:v1 with this Dockerfile and upstream.pack from either published projection task. Run scripts/projection_pilot.py separately with arguments 7 and 14. The upstream unit tests run once at image build. Each answer compiles and runs under a non-root, offline Docker sandbox. This is separate from the Harbor admission controls. Receipts include source hashes and counts, without raw generated code.
