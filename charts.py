
import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

METRO_CITIES = ["Bengaluru", "Delhi", "Hyderabad", "Mumbai"]


def chart_city_bar(tickets):
    closed = tickets[tickets["resolution_hours"].notna()].copy()
    metro = closed[closed["city"].isin(METRO_CITIES)]

    city_means = (
        metro.groupby("city")["resolution_hours"]
        .mean()
        .reindex(METRO_CITIES)
    )

    fig, ax = plt.subplots(figsize=(9, 5))
    city_means.plot(kind="bar", ax=ax)

    ax.set_title("1. Average Resolution Time by City (Hours)")
    ax.set_xlabel("City")
    ax.set_ylabel("Average resolution hours")
    ax.set_ylim(bottom=0)
    ax.tick_params(axis="x", rotation=0)

    return fig


def chart_resolution_hist(tickets):
    closed = tickets[tickets["resolution_hours"].notna()].copy()

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.hist(closed["resolution_hours"], bins=30)

    ax.set_title("Distribution of Resolution Times (30 Bins)")
    ax.set_xlabel("Resolution hours")
    ax.set_ylabel("Number of tickets")

    return fig


def chart_corr_heatmap(features):
    numeric = features.select_dtypes(include="number")
    corr = numeric.corr()

    fig, ax = plt.subplots(figsize=(10, 8))
    image = ax.imshow(corr, cmap="coolwarm", vmin=-1, vmax=1)

    ax.set_xticks(range(len(corr.columns)))
    ax.set_yticks(range(len(corr.columns)))
    ax.set_xticklabels(corr.columns, rotation=90)
    ax.set_yticklabels(corr.columns)

    ax.set_title("2. Feature Correlation Heatmap (Numeric Features)")
    fig.colorbar(image, ax=ax, label="Correlation")

    fig.tight_layout()
    return fig
