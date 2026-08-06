"""Numpy-inference strategic policy — the learnable head over HeuristicPolicy.

Phase 2 trains an MLP (in torch, see Task 5's export_npz) that reads
features.featurize(ctx) and picks one bin per knob in KNOBS. This module
only ever does INFERENCE, in pure numpy — no torch import anywhere, because
policy_learned.py ships inside the Kaggle submission bundle and torch is not
available (and must never be required) there.

LearnedPolicy subclasses policy.HeuristicPolicy and overrides nothing about
crop_plan/market_orders' logic — it only sets the day's strategic knobs
(the same attributes HeuristicPolicy.__init__ takes as kwargs) once per day,
then delegates entirely to the parent implementation. This means a knob
setting can never produce an illegal market order or crop claim: every value
the net can select is drawn from the same bins a human already tuned by hand
in policy.HeuristicPolicy's defaults, and the parent class's own tile/budget
clamping (min(want, avail), budget -= cost only if affordable, ...) still
applies unchanged.

Untrained (weights_path=None) behaves EXACTLY as HeuristicPolicy: no net is
loaded, no knob is overridden, no RNG is drawn. This is what makes it safe
to ship even before training finishes — the class degrades to today's tuned
heuristic, not to some undefined or crashing state.

Two decode paths share one index bookkeeping (head_segments): decode_knobs
argmaxes each head's segment (deterministic — the ship-time eval path,
LearnedPolicy's default). sample_knobs instead softmaxes each head and draws
one bin from it, returning (bin_indices, joint logprob) — the PPO collection
path, used only when LearnedPolicy.start_recording(rng) has been called
(collector.py, Task 4). Heads decode independently, so the joint logprob of
a sampled action is just the sum of each head's log-probability at its
sampled index.

Knob space (7 heads, LOCKED — Task 5's torch network must match this exactly):
    melon_tiles   -> self.melon_tiles                 (replaces value)
    wheat_tiles   -> self.wheat_tiles                  (replaces value)
    cow_target    -> self.targets["COW"]               (replaces value)
    sheep_target  -> self.targets["SHEEP"]             (replaces value)
    hand_cap      -> self.hand_ramp[-1]'s hand count   (overrides only the
                     FINAL ramp level; earlier (day, hands) steps are kept —
                     the early-day ramp is load-bearing, measured to beat a
                     flat hire count)
    land_quads    -> self.land_quadrants               (replaces value)
    sell_hold     -> self._sell_hold flag, consumed only inside
                     market_orders() to suppress SELL orders for
                     ("MELON", "MILK", "WOOL") that day. WHEAT and
                     FERTILIZER always sell regardless of sell_hold: WHEAT is
                     feed-linked (holding it back starves the herd) and
                     FERTILIZER has no town demand and only ever loses value,
                     so there is never a reason to hold it.

MLP shape (LOCKED): 32 (features.FEATURE_DIM) -> 64 (tanh) -> 64 (tanh) ->
[sum(len(bins) for _, bins in KNOBS) logits, +1 value] = 26 + 1 = 27 outputs.

Weight array names in the .npz (stable, documented — Task 5's export_npz
writes these same names so save_weights/load_weights round-trip a torch
model's trained parameters unchanged):
    W1 (32, 64)   b1 (64,)
    W2 (64, 64)   b2 (64,)
    W3 (64, 27)   b3 (27,)
Row-vector convention: forward computes x @ W + b (x is a 1-D (32,) row),
matching torch.nn.Linear's weight.T layout — Task 5 must transpose
Linear.weight (out_features, in_features) to (in_features, out_features)
when exporting.
"""
import numpy as np

import features
import policy

KNOBS = [
    ("melon_tiles",  (0, 14, 28, 42)),
    ("wheat_tiles",  (10, 20, 30, 45)),
    ("cow_target",   (0, 4, 8, 12)),
    ("sheep_target", (0, 3, 6, 9)),
    ("hand_cap",     (4, 8, 12, 16)),     # overrides HAND_RAMP's final level
    ("land_quads",   (1, 2, 3, 4)),
    ("sell_hold",    (0, 1)),             # 1 = hold premium sales this day
]

HIDDEN = 64
N_LOGITS = sum(len(bins) for _, bins in KNOBS)  # 26
N_OUT = N_LOGITS + 1                            # + 1 value head = 27

_PREMIUM = ("MELON", "MILK", "WOOL")


def forward(arrays, x):
    """MLP forward pass, pure numpy. x: float32[FEATURE_DIM] (or batched
    [N, FEATURE_DIM]). Returns (logits, value): logits is float[N_LOGITS]
    (concatenated across all 7 knob heads, in KNOBS order), value is a
    scalar float. Module-level so Task 5's torch/numpy agreement test can
    import and call it directly against the same weight arrays.
    """
    h1 = np.tanh(x @ arrays["W1"] + arrays["b1"])
    h2 = np.tanh(h1 @ arrays["W2"] + arrays["b2"])
    out = h2 @ arrays["W3"] + arrays["b3"]
    logits = out[..., :N_LOGITS]
    value = out[..., N_LOGITS]
    return logits, value


def head_segments(logits):
    """logits: float[N_LOGITS] -> list of per-head logit slices, in KNOBS
    order. Shared index bookkeeping for decode_knobs (argmax, deterministic
    eval path) and sample_knobs (softmax sample, PPO collection path) — the
    two paths must never duplicate this `i += n` walk, or they will silently
    drift apart on which logits belong to which head."""
    segs = []
    i = 0
    for _name, bins in KNOBS:
        n = len(bins)
        segs.append(logits[i:i + n])
        i += n
    return segs


def decode_knobs(logits):
    """logits: float[N_LOGITS] -> {knob_name: chosen_bin_value}, argmax per
    head segment (deterministic — inference has no need to sample)."""
    knobs = {}
    for (name, bins), seg in zip(KNOBS, head_segments(logits)):
        knobs[name] = bins[int(np.argmax(seg))]
    return knobs


def sample_knobs(logits, rng):
    """logits: float[N_LOGITS] -> (bin_indices, logprob).

    Per-head segment: softmax over that head's logits, sample one bin index
    from it. Heads are independent (one softmax per knob, no cross-head
    interaction), so the joint logprob of the sampled action is just the sum
    of each head's log-probability at its sampled index.

    `rng` needs only a `.choice(n, p=probs)` method — np.random.Generator
    satisfies this, as does the test's hand-rolled stub.
    """
    bin_indices = []
    logprob = 0.0
    for seg in head_segments(logits):
        seg = np.asarray(seg, dtype=np.float64)
        shifted = seg - seg.max()
        probs = np.exp(shifted)
        probs /= probs.sum()
        idx = int(rng.choice(len(probs), p=probs))
        bin_indices.append(idx)
        logprob += float(np.log(probs[idx]))
    return np.array(bin_indices, dtype=np.int64), logprob


def random_weights(rng, scale=0.1):
    """Random weight dict with the naming scheme documented on the module
    docstring, suitable for save_weights/load_weights round-tripping and for
    proving the knob->executor wiring can't produce an illegal agent no
    matter what the net outputs (test_random_weights_run_a_full_fastsim_episode)."""
    return {
        "W1": rng.normal(0, scale, (features.FEATURE_DIM, HIDDEN)).astype(np.float32),
        "b1": np.zeros(HIDDEN, dtype=np.float32),
        "W2": rng.normal(0, scale, (HIDDEN, HIDDEN)).astype(np.float32),
        "b2": np.zeros(HIDDEN, dtype=np.float32),
        "W3": rng.normal(0, scale, (HIDDEN, N_OUT)).astype(np.float32),
        "b3": np.zeros(N_OUT, dtype=np.float32),
    }


def save_weights(path, arrays):
    np.savez(path, **arrays)


def load_weights(path):
    loaded = np.load(path)
    return {k: loaded[k] for k in loaded.files}


class LearnedPolicy(policy.HeuristicPolicy):
    """HeuristicPolicy with its strategic knobs re-decided once per day by a
    numpy MLP over features.featurize(ctx). See module docstring for the
    knob -> attribute mapping and the untrained-safety guarantee.

    Knob decisions are cached on (ctx["day"], ctx["player"]) — crop_plan and
    market_orders are each called many times a day (once per hour main.py's
    agent() runs) and must not re-sample per call, or the strategic signal a
    Phase 2 RL trainer sees is corrupted by intra-day churn. The player key
    matters because a single LearnedPolicy instance may legitimately serve
    BOTH seats of a mirrored self-play episode (one weights array, one
    Python object, passed as both agents to fastsim.run_episode) — without
    it, whichever farm's turn ran first that day would decide the knobs from
    ITS features (its own money, n_have, opponent summary), and the other
    farm would silently inherit knobs decided from the wrong farm's
    perspective. main.py's ctx always carries "player" (0 or 1, from
    obs["player"]); ctx.get("player", 0) covers any caller that omits it.
    """

    def __init__(self, weights_path=None, **kwargs):
        super().__init__(**kwargs)
        self.weights_path = weights_path
        self.arrays = load_weights(weights_path) if weights_path is not None else None
        self._hand_ramp_base = self.hand_ramp
        self._day_by_player = {}
        self._knobs_by_player = {}
        self._forced = None
        self._sell_hold = 0
        self._recording = False
        self._rng = None
        self.trajectory = []

    def start_recording(self, rng):
        """Enable PPO-collection mode: from now on, each fresh per-day knob
        decision SAMPLES from the softmax heads (policy_learned.sample_knobs)
        instead of taking the argmax, and appends
        (features_vec, bin_indices, logprob, value) to self.trajectory.
        Exactly one entry per (day, player) pair that actually decides on
        this instance — the same once-per-day cache that _decide_knobs
        already enforces, so repeated crop_plan/market_orders calls within
        one day never double-record. `rng` should be a fresh
        np.random.Generator (e.g. np.random.default_rng(seed)) — collector.py
        owns seeding it per episode/worker.

        Resets self.trajectory to [] — calling this again starts a fresh
        recording (does not append to a previous one)."""
        self._recording = True
        self._rng = rng
        self.trajectory = []

    def _force_knobs(self, knobs):
        """Test hook: force specific knob values directly, bypassing the
        net entirely. `knobs` may be a partial dict (only some knob names).
        Applied on every subsequent crop_plan/market_orders call regardless
        of day — test-only, real inference uses the once-per-day cache."""
        self._forced = dict(knobs)

    def _apply_knobs(self, knobs):
        if "melon_tiles" in knobs:
            self.melon_tiles = knobs["melon_tiles"]
        if "wheat_tiles" in knobs:
            self.wheat_tiles = knobs["wheat_tiles"]
        if "cow_target" in knobs or "sheep_target" in knobs:
            targets = dict(self.targets)
            if "cow_target" in knobs:
                targets["COW"] = knobs["cow_target"]
            if "sheep_target" in knobs:
                targets["SHEEP"] = knobs["sheep_target"]
            self.targets = targets
        if "hand_cap" in knobs:
            base = self._hand_ramp_base
            last_day, _last_hands = base[-1]
            self.hand_ramp = tuple(list(base[:-1]) + [(last_day, knobs["hand_cap"])])
        if "land_quads" in knobs:
            self.land_quadrants = knobs["land_quads"]
        if "sell_hold" in knobs:
            self._sell_hold = knobs["sell_hold"]

    def _decide_knobs(self, ctx):
        if self._forced is not None:
            self._apply_knobs(self._forced)
            return
        if self.arrays is None:
            return  # untrained: identical to HeuristicPolicy, no override
        player = ctx.get("player", 0)
        day = ctx["day"]
        if self._day_by_player.get(player) != day:
            x = features.featurize(ctx)
            logits, value = forward(self.arrays, x)
            if self._recording:
                bin_indices, logprob = sample_knobs(logits, self._rng)
                knobs = {name: bins[idx] for (name, bins), idx in
                         zip(KNOBS, bin_indices)}
                self.trajectory.append((x, bin_indices, logprob, float(value)))
            else:
                knobs = decode_knobs(logits)
            self._knobs_by_player[player] = knobs
            self._day_by_player[player] = day
        # Re-apply every call (not just on a fresh decision): the shared
        # attributes HeuristicPolicy reads (self.melon_tiles, self.targets,
        # ...) may have been overwritten by the OTHER farm's turn since this
        # farm's knobs were last decided, if one instance serves both seats.
        self._apply_knobs(self._knobs_by_player[player])

    def crop_plan(self, ctx):
        self._decide_knobs(ctx)
        return super().crop_plan(ctx)

    def market_orders(self, ctx):
        self._decide_knobs(ctx)
        orders = super().market_orders(ctx)
        if self._sell_hold:
            orders = [o for o in orders
                      if not (o[0] == "SELL" and o[1] in _PREMIUM)]
        return orders


def make_agent(weights_path):
    """Build an independent agent function (obs -> action dict) backed by
    its own LearnedPolicy loaded from weights_path, suitable for
    fastsim.run_episode, rollout.duel, or the kaggle_environments harness.

    Returns a closure over a fresh LearnedPolicy instance that calls
    main.agent_with_policy(obs, pol) directly — it does NOT read or mutate
    the main.POLICY module global. Two make_agent() calls therefore yield
    two genuinely independent agents, safe to use as both seats of one
    fastsim.run_episode/rollout.duel call within a single process:

        a = make_agent(path_a); b = make_agent(path_b)
        fastsim.run_episode(a, b, seed)   # seat 0 truly runs weights A

    (An earlier version swapped main.POLICY at module level. Two calls
    silently collapsed onto whichever policy was constructed last, for BOTH
    seats — main.agent always read whatever main.POLICY currently pointed
    to. That broke rollout.duel and any A/B comparison in one process; see
    test_two_agents_with_different_weights_are_independent.)

    A single LearnedPolicy instance remains safe to serve BOTH seats of a
    mirrored self-play episode (fastsim.run_episode(agent, agent, seed), one
    weights array controlling both farms) — its knob cache is keyed on
    ctx["player"] as well as ctx["day"]; see LearnedPolicy's docstring.
    """
    import main
    pol = LearnedPolicy(weights_path)
    fn = lambda obs: main.agent_with_policy(obs, pol)
    # Expose the backing policy on the returned callable. Not needed by the
    # executor -- purely so callers/tests can assert two agents hold
    # distinct weight arrays directly (fn.policy.arrays), without running a
    # full episode just to observe a difference in outcome.
    fn.policy = pol
    return fn
