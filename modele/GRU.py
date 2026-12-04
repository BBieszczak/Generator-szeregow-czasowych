import pandas as pd
import torch.nn as nn

from modele._wspolne import trenuj_i_prognozuj_torch


class _GRUModel(nn.Module):
    def __init__(self, input_dim: int, hidden_dim: int = 16):
        super().__init__()
        self.gru = nn.GRU(input_dim, hidden_dim, batch_first=True)
        self.fc = nn.Linear(hidden_dim, 1)

    def forward(self, x):
        out, _ = self.gru(x)
        return self.fc(out[:, -1, :])


def prognozuj_gru(df: pd.DataFrame, df_przyszle: pd.DataFrame | None, horyzont: int, epoki: int = 60) -> pd.Series:
    return trenuj_i_prognozuj_torch(df, df_przyszle, horyzont, _GRUModel, "Trenowanie sieci GRU", epoki, lr=0.03)
