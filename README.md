# Kaggriculture

Agent for the Kaggle [Kaggriculture](https://www.kaggle.com/competitions/kaggriculture)
simulation competition. Turn-based two-player farming sim, 720 turns, shared market.

## Submission — it is a BUNDLE, not a single file

`main.py` alone will not work. Build the tarball with every module the agent imports:

```bash
mkdir -p /tmp/sub && cp main.py policy.py policy_learned.py features.py /tmp/sub/
cp versions/weights_v10.npz /tmp/sub/weights.npz
cd /tmp/sub && tar -czf submission.tar.gz main.py policy.py policy_learned.py features.py weights.npz
kaggle competitions submit kaggriculture -f /tmp/sub/submission.tar.gz -m "..."
```

**Always verify the extracted tarball in isolation before submitting** — extract to
an empty directory, do NOT put the repo on `sys.path`, and confirm the policy type
is `LearnedPolicy`. `main.py` falls back to `HeuristicPolicy` when anything is
missing, so an incomplete bundle ships the wrong agent silently instead of crashing.
`tests/test_policy.py` guards this, plus the two Kaggle-loader traps (no `__file__`
in its exec; it calls the *last* callable in the module).

## Layout

| Path | What |
|---|---|
| `main.py` | Kaggle entry point — job-construction executor. **Bundle file.** |
| `policy.py` | `HeuristicPolicy` — hand-tuned strategic knobs. **Bundle file.** |
| `policy_learned.py` | `LearnedPolicy` — numpy MLP over 7 knob heads, no torch. **Bundle file.** |
| `features.py` | 32-dim feature vector. **Bundle file.** |
| `fastsim.py` | Fast engine reimplementation (20/20-seed exact equivalence, ~3.9x) |
| `rollout.py` | Parallel head-to-head duels, both seat orders (~631 games/min) |
| `collector.py` | Parallel self-play trajectory collection |
| `ppo.py` | torch actor-critic + clipped PPO. **Training only — never bundled.** |
| `train.py` | Training loop, frozen opponent pool, checkpoints |
| `tests/` | 128 tests, differential against the reference engine |
| `tools/` | `run_match.py` (duel harness), `analyze_episodes.py` (replay mining) |
| `versions/` | Every shipped agent + `VERSIONS.md`, the decision log |
| `docs/superpowers/` | Specs and implementation plans |
| `runs/`, `episodes/`, `kaggriculture-data/` | Gitignored — reproducible or re-downloadable |

## Running things

```bash
/opt/anaconda3/bin/python -m pytest -q          # 128 tests (system python3 lacks kaggle-environments)
/opt/anaconda3/bin/python tools/run_match.py    # duel main.py vs baselines
/opt/anaconda3/bin/python train.py --iters 200 --episodes-per-iter 40 --seed 1234 --out-dir runs/x
```

## Two rules that cost real score to learn

**The engine is the source of truth, not the docs.** Organizers confirmed this
(discussion #732450). Melon's documented `max_yield_day = 12` is not when yield
stops rising — it caps at age 10, and harvesting at 12 burned two tile-days per
cycle. Simulate a mechanic against the engine before designing around it.

**Never rank agents by solo score against a weak baseline.** The market is shared,
so a non-competing opponent inflates anything resembling extra production. Use
`rollout.duel` — both seat orders, holdout seeds. Seeds 1–30 are burned; **31–50
are the ship-gate holdout and must stay untouched**; training draws ≥1000.

See `NOTES.md` for the full ground-truth and strategy record.
