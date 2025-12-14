from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .metrics import risk_by_generation_from_result
from .result import PVAResult


@dataclass(frozen=True, slots=True)
class Reporter:
    result: PVAResult

    def summary_table(self) -> pd.DataFrame:
        return pd.DataFrame([self.result.summary])

    def plot_trajectories(self, output_path: str | Path, *, show_mean: bool = True) -> None:
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(8, 5))
        for df in self.result.trajectories:
            ax.plot(df["generation"], df["total"], color="grey", alpha=0.3, linewidth=0.5)

        if show_mean:
            combined = pd.concat(self.result.trajectories, ignore_index=True)
            mean_df = combined.groupby("generation", sort=True)["total"].mean().reset_index()
            ax.plot(
                mean_df["generation"],
                mean_df["total"],
                color="blue",
                linewidth=2,
                label="Mean total",
            )
            ax.legend()

        ax.set_xlabel("Generation")
        ax.set_ylabel("Total population size")
        ax.set_title("Population trajectories")
        fig.tight_layout()
        fig.savefig(str(output_path))
        plt.close(fig)

    def plot_extinction_hist(self, output_path: str | Path) -> None:
        import matplotlib.pyplot as plt

        times = [t for t in self.result.quasi_extinction_times if t < float("inf")]
        q_threshold = int(self.result.summary.get("q_threshold", 0))
        event_name = "extinction" if q_threshold == 0 else "quasi-extinction"
        fig, ax = plt.subplots(figsize=(6, 4))
        if times:
            ax.hist(times, bins=20, color="salmon", edgecolor="black")
            ax.set_xlabel(f"Time to {event_name}")
            ax.set_ylabel("Frequency")
            ax.set_title(f"Distribution of time to {event_name}")
        else:
            ax.text(0.5, 0.5, f"No {event_name}s observed.", ha="center", va="center")
            ax.axis("off")
        fig.tight_layout()
        fig.savefig(str(output_path))
        plt.close(fig)

    def plot_risk_over_time(self, output_path: str | Path) -> None:
        import matplotlib.pyplot as plt

        risk = risk_by_generation_from_result(self.result)
        q_threshold = int(self.result.summary.get("q_threshold", 0))
        event_name = "extinction" if q_threshold == 0 else "quasi-extinction"

        fig, ax = plt.subplots(figsize=(7, 4))
        ax.plot(
            risk["generation"],
            risk["fraction_at_or_below_threshold"],
            linewidth=2,
        )
        ax.set_xlabel("Generation")
        ax.set_ylabel("Fraction at/below threshold")
        ax.set_title(f"{event_name.capitalize()} risk over time")
        fig.tight_layout()
        fig.savefig(str(output_path))
        plt.close(fig)
