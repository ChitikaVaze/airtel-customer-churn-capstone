
import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
from pathlib import Path

from charts import (
    chart_city_bar,
    chart_resolution_hist,
    chart_corr_heatmap
)

BASE = Path(__file__).resolve().parents[1]

tickets = pd.read_csv(BASE / "data" / "clean" / "tickets.csv")
features = pd.read_csv(BASE / "outputs" / "subscriber_features.csv")


def test_city_bar_chart():
    fig = chart_city_bar(tickets)
    try:
        ax = fig.axes[0]
        assert any(char.isdigit() for char in ax.get_title())
        assert ax.get_ylim()[0] == 0
        assert ax.get_legend() is None
    finally:
        plt.close(fig)


def test_resolution_histogram():
    fig = chart_resolution_hist(tickets)
    try:
        ax = fig.axes[0]
        assert any(char.isdigit() for char in ax.get_title())
        assert len(ax.patches) > 5
    finally:
        plt.close(fig)


def test_correlation_heatmap():
    fig = chart_corr_heatmap(features)
    try:
        ax = fig.axes[0]
        assert any(char.isdigit() for char in ax.get_title())
    finally:
        plt.close(fig)
