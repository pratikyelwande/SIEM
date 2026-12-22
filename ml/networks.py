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


class CausalEncoder(nn.Module):
    """Encoder with learned absolute positions and a strictly causal attention mask."""

    def __init__(self, size, cfg):
        super().__init__()
        width = cfg["hidden"]
        self.tokens = nn.Embedding(size, width, padding_idx=0)
        self.positions = nn.Embedding(cfg["capacity"], width)
        self.blocks = nn.ModuleList(
            [
                nn.TransformerEncoderLayer(
                    width,
                    cfg["heads"],
                    cfg["ffn"],
                    cfg["dropout"],
                    activation="gelu",
                    batch_first=True,
                    norm_first=True,
                )
                for _ in range(cfg["layers"])
            ]
        )
        self.output = nn.Sequential(nn.LayerNorm(width), nn.Linear(width, size))

    def forward(self, x):
        steps = x.size(1)
        if not 0 < steps <= self.positions.num_embeddings:
            raise ValueError("Invalid context length")
        pad = x.eq(0)
        if pad[:, 0].any() or (pad[:, :-1] & ~pad[:, 1:]).any():
            raise ValueError("Expected nonempty, right-padded input")
        pos = torch.arange(steps, device=x.device)
        future = pos[None, :] > pos[:, None]
        h = self.tokens(x) + self.positions(pos)
        for block in self.blocks:
            h = block(h, src_mask=future, src_key_padding_mask=pad)
        return self.output(h)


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
    if name == "transformer":
        return CausalEncoder(size, cfg)
    raise ValueError("Unsupported architecture")


def costs(name, model, x):
    if name == "autoencoder":
        return (model(x) - x).square().mean(1)
    if name in {"transformer", "lstm"}:
        targets = x[:, 1:]
        count = targets.ne(0).sum(1)
        if (count == 0).any():
            raise ValueError("At least one next-event target is required")
        logits = model(x[:, :-1])
        loss = F.cross_entropy(
            logits.transpose(1, 2), targets, ignore_index=0, reduction="none"
        )
        return loss.sum(1) / count
    raise ValueError("Expected a window model")


@torch.inference_mode()
def score(name, model, inputs):
    x = torch.from_numpy(inputs)
    if name == "mlp":
        return torch.softmax(model(x), dim=1)[:, 1].numpy()
    return costs(name, model, x).numpy()
