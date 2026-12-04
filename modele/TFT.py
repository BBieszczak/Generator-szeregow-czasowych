import pandas as pd
import torch
import torch.nn as nn

from modele._wspolne import trenuj_i_prognozuj_torch


class _GLU(nn.Module):
    def __init__(self, dim: int):
        super().__init__()
        self.fc = nn.Linear(dim, dim * 2)

    def forward(self, x):
        val, gate = self.fc(x).chunk(2, dim=-1)
        return val * torch.sigmoid(gate)


class _GRN(nn.Module):
    def __init__(self, dim: int):
        super().__init__()
        self.fc1 = nn.Linear(dim, dim)
        self.elu = nn.ELU()
        self.fc2 = nn.Linear(dim, dim)
        self.glu = _GLU(dim)
        self.norm = nn.LayerNorm(dim)

    def forward(self, x):
        return self.norm(x + self.glu(self.fc2(self.elu(self.fc1(x)))))


class _TFTModel(nn.Module):
    def __init__(self, input_dim: int, hidden_dim: int = 16):
        super().__init__()
        self.input_proj = nn.Linear(input_dim, hidden_dim)
        self.grn_input = _GRN(hidden_dim)
        self.mha = nn.MultiheadAttention(embed_dim=hidden_dim, num_heads=2, batch_first=True)
        self.mha_glu = _GLU(hidden_dim)
        self.mha_norm = nn.LayerNorm(hidden_dim)
        self.grn_post = _GRN(hidden_dim)
        self.fc = nn.Linear(hidden_dim, 1)

    def forward(self, x):
        h = self.grn_input(self.input_proj(x))
        attn_out, _ = self.mha(h, h, h)
        h = self.grn_post(self.mha_norm(h + self.mha_glu(attn_out)))
        return self.fc(h[:, -1, :])


def prognozuj_tft(df: pd.DataFrame, df_przyszle: pd.DataFrame | None, horyzont: int, epoki: int = 50) -> pd.Series:
    return trenuj_i_prognozuj_torch(df, df_przyszle, horyzont, _TFTModel, "Trenowanie sieci TFT", epoki, lr=0.02)
