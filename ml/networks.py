"""CPU networks. All inputs already passed the versioned feature transforms."""

import torch
from torch import nn
from torch.nn import functional as F

from .common import FLAGS, PROTOCOLS


class NextEvent(nn.Module):
    def __init__(self, size, embedding, hidden):
        super().__init__()
        self.embed = nn.Embedding(size, embedding, padding_idx=0)
        self.lstm = nn.LSTM(embedding, hidden, batch_first=True)
        self.head = nn.Linear(hidden, size)

    def forward(self, x):
        states, _ = self.lstm(self.embed(x))
        return self.head(states)


def make_model(name, features, cfg):
    h = cfg["hidden"]
    if name == "mlp":
        return nn.Sequential(
            nn.Linear(3 + len(FLAGS) + len(PROTOCOLS), h),
            nn.ReLU(),
            nn.Linear(h, h // 2),
            nn.ReLU(),
            nn.Linear(h // 2, 2),
        )
    size = len(features["vocabulary"])
    if name == "autoencoder":
        z = cfg["latent"]
        return nn.Sequential(
            nn.Linear(size, h),
            nn.ReLU(),
            nn.Linear(h, z),
            nn.ReLU(),
            nn.Linear(z, h),
            nn.ReLU(),
            nn.Linear(h, size),
        )
    if name == "lstm":
        return NextEvent(size, cfg["embedding"], h)
    raise ValueError("Unsupported architecture")


def costs(name, model, x):
    if name == "autoencoder":
        return (model(x) - x).square().mean(1)
    if name == "lstm":
        # Prediction at position i never consumes the target at i+1.
        logits = model(x[:, :-1])
        return F.cross_entropy(logits.transpose(1, 2), x[:, 1:], reduction="none").mean(
            1
        )
    raise ValueError("Expected a window model")


@torch.inference_mode()
def score(name, model, inputs):
    x = torch.from_numpy(inputs)
    if name == "mlp":
        return torch.softmax(model(x), dim=1)[:, 1].numpy()
    return costs(name, model, x).numpy()
