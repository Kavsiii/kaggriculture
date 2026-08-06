"""Torch actor-critic and clipped-PPO update for the strategic policy head.

TRAINING-ONLY module: imports torch freely. Never imported by the Kaggle
submission bundle (main.py / policy.py / policy_learned.py) — those stay
numpy-only forever (see policy_learned.py's module docstring and
test_learned.py's AST no-torch check).

ActorCritic mirrors policy_learned.forward's numpy MLP exactly: 32
(features.FEATURE_DIM) -> 64 (tanh) -> 64 (tanh) -> (sum-of-bins logits, +1
value), same weight array names (W1/b1/W2/b2/W3/b3), same row-vector
(x @ W + b) convention once exported via export_npz. Head ordering for the
logits slice matches policy_learned.KNOBS / head_segments exactly, since
sample() and head_probs() below reuse that same walk.

PPO: per-head categorical distributions (one softmax per knob, independent
across heads — matching policy_learned.sample_knobs's convention exactly),
joint logprob = sum of per-head logprobs. GAE with gamma=1.0, lam=0.95 (the
day-granular trajectories carry a single terminal reward per episode — no
discounting is deliberate, see collector.py's docstring: gamma=1.0 spreads
credit evenly across a ~30-step episode instead of decaying it toward the
end). Clipped surrogate objective (clip=0.2), value loss (MSE against
GAE-computed returns), entropy bonus (0.01) summed across heads.
"""
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F


class ActorCritic(nn.Module):
    """32 -> 64 (tanh) -> 64 (tanh) -> (N_LOGITS logits + 1 value).

    `knobs` is policy_learned.KNOBS (or any list of (name, bins) pairs) —
    only used to compute N_LOGITS = sum(len(bins) for _, bins in knobs) and
    to remember per-head sizes for sample()/head_probs()'s segment walk.
    """

    def __init__(self, feature_dim, knobs):
        super().__init__()
        self.feature_dim = feature_dim
        self.knobs = list(knobs)
        self.head_sizes = [len(bins) for _, bins in self.knobs]
        n_logits = sum(self.head_sizes)
        self.n_logits = n_logits

        self.fc1 = nn.Linear(feature_dim, 64)
        self.fc2 = nn.Linear(64, 64)
        self.fc3 = nn.Linear(64, n_logits + 1)

    def forward(self, x):
        h1 = torch.tanh(self.fc1(x))
        h2 = torch.tanh(self.fc2(h1))
        out = self.fc3(h2)
        logits = out[..., :self.n_logits]
        value = out[..., self.n_logits]
        return logits, value


def head_segments(logits, head_sizes):
    """logits: Tensor[..., N_LOGITS] -> list of per-head logit slices along
    the last axis, in KNOBS order. Mirrors policy_learned.head_segments's
    `i += n` walk exactly — sample()/head_probs() must not drift from it."""
    segs = []
    i = 0
    for n in head_sizes:
        segs.append(logits[..., i:i + n])
        i += n
    return segs


def _default_head_sizes(logits):
    """Fallback head sizes for callers (sample/head_probs) that only have
    logits, not a model instance — derived from policy_learned.KNOBS, the
    LOCKED knob space, imported lazily to avoid a module-load cycle."""
    import policy_learned
    return [len(bins) for _, bins in policy_learned.KNOBS]


def sample(logits, head_sizes=None):
    """logits: Tensor[N, N_LOGITS] -> (actions [N, n_heads] int64 ndarray,
    logprobs [N] float32 ndarray). Per-head categorical sample; joint
    logprob is the sum of each head's log-probability at its sampled index —
    matching policy_learned.sample_knobs's convention exactly."""
    if head_sizes is None:
        head_sizes = _default_head_sizes(logits)
    with torch.no_grad():
        segs = head_segments(logits, head_sizes)
        acts = []
        logps = []
        for seg in segs:
            dist = torch.distributions.Categorical(logits=seg)
            a = dist.sample()
            logps.append(dist.log_prob(a))
            acts.append(a)
        actions = torch.stack(acts, dim=-1).numpy().astype(np.int64)
        logprobs = torch.stack(logps, dim=-1).sum(dim=-1).numpy().astype(np.float32)
    return actions, logprobs


def head_probs(logits, head_index, head_sizes=None):
    """logits: Tensor[N, N_LOGITS] -> softmax probabilities [N, bins] for
    the given head index (numpy ndarray)."""
    if head_sizes is None:
        head_sizes = _default_head_sizes(logits)
    segs = head_segments(logits, head_sizes)
    with torch.no_grad():
        probs = F.softmax(segs[head_index], dim=-1)
    return probs.numpy()


def _joint_logprob_and_entropy(logits, actions, head_sizes):
    """logits: Tensor[N, N_LOGITS], actions: Tensor[N, n_heads] long ->
    (logprob [N], entropy [N]) — sum across heads for both, matching the
    independent-heads convention used throughout this module."""
    segs = head_segments(logits, head_sizes)
    logp_total = 0.0
    ent_total = 0.0
    for h, seg in enumerate(segs):
        dist = torch.distributions.Categorical(logits=seg)
        logp_total = logp_total + dist.log_prob(actions[:, h])
        ent_total = ent_total + dist.entropy()
    return logp_total, ent_total


def _compute_gae(rewards, values, dones, gamma, lam):
    """rewards, values, dones: 1-D float ndarrays [T] -> (advantages [T],
    returns [T]), standard GAE-lambda over a (possibly multi-episode)
    concatenated day-granular trajectory. `dones[t]==1` marks the last step
    of an episode: the bootstrap value for the next step is zeroed there, so
    advantage/credit never leaks across an episode boundary."""
    T = len(rewards)
    advantages = np.zeros(T, dtype=np.float32)
    last_gae = 0.0
    for t in reversed(range(T)):
        next_value = 0.0 if dones[t] else (values[t + 1] if t + 1 < T else 0.0)
        next_nonterminal = 0.0 if dones[t] else 1.0
        delta = rewards[t] + gamma * next_value - values[t]
        last_gae = delta + gamma * lam * next_nonterminal * last_gae
        advantages[t] = last_gae
    returns = advantages + values
    return advantages, returns


def export_npz(model, path):
    """Write model's weights to `path` in policy_learned.load_weights's
    expected layout (W1/b1/W2/b2/W3/b3, row-vector x @ W + b convention).

    torch.nn.Linear stores weight as [out_features, in_features] and
    computes x @ weight.T + bias; numpy's forward computes x @ W + b with W
    as [in_features, out_features] — so each Linear's weight must be
    TRANSPOSED on export. Getting this backwards would silently produce a
    plausible-looking-but-wrong forward pass (no shape error, since the
    hidden layers are 64x64 square) — this is exactly what
    test_actor_critic_matches_numpy_inference guards against."""
    sd = model.state_dict()
    arrays = {
        "W1": sd["fc1.weight"].detach().numpy().T.astype(np.float32).copy(),
        "b1": sd["fc1.bias"].detach().numpy().astype(np.float32).copy(),
        "W2": sd["fc2.weight"].detach().numpy().T.astype(np.float32).copy(),
        "b2": sd["fc2.bias"].detach().numpy().astype(np.float32).copy(),
        "W3": sd["fc3.weight"].detach().numpy().T.astype(np.float32).copy(),
        "b3": sd["fc3.bias"].detach().numpy().astype(np.float32).copy(),
    }
    np.savez(path, **arrays)


def update(model, optimizer, batch, epochs=4, clip=0.2, gamma=1.0, lam=0.95,
           vf_coef=0.5, ent_coef=0.01):
    """One clipped-PPO update over `batch` (a dict shaped like
    collector.collect's output: obs [T,32], actions [T,n_heads], logprobs
    [T] (old, behavior-policy), values [T] (old, behavior-policy), rewards
    [T], dones [T]). Runs `epochs` full-batch passes (no minibatching — the
    batches this trains on are small: one collector.collect call's worth of
    day-granular steps). Returns a dict of the last epoch's scalar losses.
    """
    obs = torch.from_numpy(np.asarray(batch["obs"], dtype=np.float32))
    actions = torch.from_numpy(np.asarray(batch["actions"], dtype=np.int64))
    old_logprobs = torch.from_numpy(np.asarray(batch["logprobs"], dtype=np.float32))
    old_values = np.asarray(batch["values"], dtype=np.float32)
    rewards = np.asarray(batch["rewards"], dtype=np.float32)
    dones = np.asarray(batch["dones"], dtype=np.float32)

    advantages_np, returns_np = _compute_gae(rewards, old_values, dones, gamma, lam)
    advantages = torch.from_numpy(advantages_np)
    returns = torch.from_numpy(returns_np)
    # Normalize advantages for stability (standard PPO practice); guard
    # against a degenerate zero-std batch (e.g. every step got the same
    # advantage) with a small epsilon instead of dividing by zero.
    advantages = (advantages - advantages.mean()) / (advantages.std() + 1e-8)

    head_sizes = model.head_sizes

    last_losses = {}
    for _ in range(epochs):
        logits, values = model(obs)
        new_logprobs, entropy = _joint_logprob_and_entropy(logits, actions, head_sizes)

        ratio = torch.exp(new_logprobs - old_logprobs)
        surr1 = ratio * advantages
        surr2 = torch.clamp(ratio, 1.0 - clip, 1.0 + clip) * advantages
        policy_loss = -torch.min(surr1, surr2).mean()

        value_loss = F.mse_loss(values, returns)
        entropy_loss = -entropy.mean()

        loss = policy_loss + vf_coef * value_loss + ent_coef * entropy_loss

        optimizer.zero_grad()
        loss.backward()
        optimizer.step()

        last_losses = {
            "loss": float(loss.item()),
            "policy_loss": float(policy_loss.item()),
            "value_loss": float(value_loss.item()),
            "entropy": float(entropy.mean().item()),
        }

    return last_losses
