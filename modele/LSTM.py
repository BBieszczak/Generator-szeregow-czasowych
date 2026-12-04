import pandas as pd
import torch.nn as nn

from modele._wspolne import trenuj_i_prognozuj_torch


class _LSTMModel(nn.Module):
    def __init__(self, input_dim: int, hidden_dim: int = 16):
        super().__init__()
        self.lstm = nn.LSTM(input_dim, hidden_dim, batch_first=True)
        self.fc = nn.Linear(hidden_dim, 1)

    def forward(self, x):
        out, _ = self.lstm(x)
        return self.fc(out[:, -1, :])


def prognozuj_lstm(df: pd.DataFrame, df_przyszle: pd.DataFrame | None, horyzont: int, epoki: int = 60) -> pd.Series:
    return trenuj_i_prognozuj_torch(df, df_przyszle, horyzont, _LSTMModel, "Trenowanie sieci LSTM", epoki, lr=0.03)
