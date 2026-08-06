import numpy as np
import torch
import ppo
import policy_learned
import features


def test_actor_critic_matches_numpy_inference():
    """torch forward and the numpy inference in policy_learned must agree —
    otherwise we train one network and ship a different one."""
    model = ppo.ActorCritic(features.FEATURE_DIM, policy_learned.KNOBS)
    ppo.export_npz(model, "/tmp/test_ppo_export.npz")
    arrays = policy_learned.load_weights("/tmp/test_ppo_export.npz")
    x = np.random.default_rng(1).standard_normal(features.FEATURE_DIM).astype(np.float32)
    np_logits, np_value = policy_learned.forward(arrays, x)
    with torch.no_grad():
        t_logits, t_value = model(torch.from_numpy(x))
    assert np.allclose(np_logits, t_logits.numpy(), atol=1e-5)
    assert np.allclose(np_value, t_value.numpy(), atol=1e-5)


def test_ppo_learns_a_synthetic_preference():
    """On a bandit where bin 2 of knob 0 always pays, the policy must shift
    toward it — proves gradients flow end to end."""
    torch.manual_seed(0)
    model = ppo.ActorCritic(features.FEATURE_DIM, policy_learned.KNOBS)
    opt = torch.optim.Adam(model.parameters(), lr=3e-3)
    rng = np.random.default_rng(0)
    for _ in range(30):
        obs = rng.standard_normal((64, features.FEATURE_DIM)).astype(np.float32)
        with torch.no_grad():
            logits, values = model(torch.from_numpy(obs))
        acts, lps = ppo.sample(logits)
        rew = (acts[:, 0] == 2).astype(np.float32)
        batch = {"obs": obs, "actions": acts, "logprobs": lps,
                 "values": values.numpy(), "rewards": rew,
                 "dones": np.ones(64, dtype=np.float32)}
        ppo.update(model, opt, batch)
    with torch.no_grad():
        logits, _ = model(torch.from_numpy(
            rng.standard_normal((256, features.FEATURE_DIM)).astype(np.float32)))
    probs = ppo.head_probs(logits, 0)
    assert probs[:, 2].mean() > 0.6
