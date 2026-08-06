"""Supervised behavior-cloning trainer for ``imitation.py`` candidate scores.

Usage:
    python train_imitation.py --data runs/imitation/train.npz --out weights.npz
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import torch
import torch.nn.functional as F

import imitation


class ActionScorer(torch.nn.Module):
    """Torch counterpart of imitation.score_candidates, same array layout."""

    def __init__(self):
        super().__init__()
        self.W_state = torch.nn.Parameter(torch.empty(imitation.STATE_DIM, imitation.HIDDEN))
        self.b_state = torch.nn.Parameter(torch.zeros(imitation.HIDDEN))
        self.W_candidate = torch.nn.Parameter(torch.empty(imitation.CANDIDATE_DIM, imitation.HIDDEN))
        self.b_candidate = torch.nn.Parameter(torch.zeros(imitation.HIDDEN))
        torch.nn.init.normal_(self.W_state, std=0.05)
        torch.nn.init.normal_(self.W_candidate, std=0.05)

    def forward(self, states, candidates):
        h = torch.tanh(states @ self.W_state + self.b_state)
        c = candidates @ self.W_candidate + self.b_candidate
        return (c * h.unsqueeze(-2)).sum(dim=-1)


def export_weights(model, path):
    arrays = {
        "W_state": model.W_state.detach().numpy().astype(np.float32),
        "b_state": model.b_state.detach().numpy().astype(np.float32),
        "W_candidate": model.W_candidate.detach().numpy().astype(np.float32),
        "b_candidate": model.b_candidate.detach().numpy().astype(np.float32),
    }
    imitation.save_weights(path, arrays)


def train(data_path, output_path, epochs=20, batch_size=256, learning_rate=3e-4, seed=0):
    """Train sampled-softmax behavior cloning; returns held-out metrics."""
    torch.manual_seed(seed)
    with np.load(data_path) as data:
        states = data["states"].astype(np.float32)
        positives = data["positives"].astype(np.float32)
        negatives = data["negatives"].astype(np.float32)
        mask = data["negative_mask"].astype(bool)
    if len(states) < 2:
        raise ValueError("Need at least two imitation examples")
    split = max(1, int(len(states) * 0.9))
    split = min(split, len(states) - 1)
    model = ActionScorer()
    optimizer = torch.optim.Adam(model.parameters(), lr=learning_rate)
    train_rng = np.random.default_rng(seed)
    for _ in range(epochs):
        order = train_rng.permutation(split)
        for start in range(0, split, batch_size):
            indices = order[start:start + batch_size]
            x = torch.from_numpy(states[indices])
            candidates = np.concatenate([positives[indices, None], negatives[indices]], axis=1)
            logits = model(x, torch.from_numpy(candidates))
            valid = np.concatenate([np.ones((len(indices), 1), dtype=bool), mask[indices]], axis=1)
            logits = logits.masked_fill(~torch.from_numpy(valid), -1e9)
            loss = F.cross_entropy(logits, torch.zeros(len(indices), dtype=torch.long))
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
    with torch.no_grad():
        x = torch.from_numpy(states[split:])
        candidates = np.concatenate([positives[split:, None], negatives[split:]], axis=1)
        logits = model(x, torch.from_numpy(candidates))
        valid = np.concatenate([np.ones((len(x), 1), dtype=bool), mask[split:]], axis=1)
        logits = logits.masked_fill(~torch.from_numpy(valid), -1e9)
        loss = float(F.cross_entropy(logits, torch.zeros(len(x), dtype=torch.long)).item())
        accuracy = float((logits.argmax(dim=1) == 0).float().mean().item())
    export_weights(model, output_path)
    return {"train_examples": split, "validation_examples": len(states) - split,
            "validation_loss": loss, "validation_choice_accuracy": accuracy}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Train the structured replay-imitation policy.")
    parser.add_argument("--data", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--batch-size", type=int, default=256)
    parser.add_argument("--learning-rate", type=float, default=3e-4)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)
    print(json.dumps(train(args.data, args.out, args.epochs, args.batch_size,
                           args.learning_rate, args.seed), sort_keys=True))


if __name__ == "__main__":
    main()
