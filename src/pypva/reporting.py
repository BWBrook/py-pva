from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .metrics import (
    genetics_by_generation_from_result,
    observed_vs_true_by_generation_from_result,
    occupancy_by_generation,
    patch_genetics_by_generation_from_result,
    patch_risk_by_generation_from_result,
    risk_by_generation_from_result,
)
from .quasi_extinction import quasi_extinction_event_name, quasi_extinction_from_summary
from .result import PVAResult


@dataclass(frozen=True, slots=True)
class Reporter:
    result: PVAResult

    def summary_table(self) -> pd.DataFrame:
        return pd.DataFrame([self.result.summary])

    def _time_step_unit(self) -> str:
        unit = str(self.result.summary.get("time_step_unit", "years")).strip()
        return unit or "time steps"

    def _time_step_xlabel(self) -> str:
        unit = self._time_step_unit()
        if unit.lower() in {"year", "years"}:
            return "Year"
        return f"Time step ({unit})"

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

        ax.set_xlabel(self._time_step_xlabel())
        ax.set_ylabel("Total population size")
        ax.set_title("Population trajectories")
        fig.tight_layout()
        fig.savefig(str(output_path))
        plt.close(fig)

    def plot_extinction_hist(self, output_path: str | Path) -> None:
        import matplotlib.pyplot as plt

        times = [t for t in self.result.quasi_extinction_times if t < float("inf")]
        qx = quasi_extinction_from_summary(self.result.summary)
        event_name = quasi_extinction_event_name(qx)
        fig, ax = plt.subplots(figsize=(6, 4))
        if times:
            ax.hist(times, bins=20, color="salmon", edgecolor="black")
            ax.set_xlabel(f"Time to {event_name} ({self._time_step_unit()})")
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
        qx = quasi_extinction_from_summary(self.result.summary)
        event_name = quasi_extinction_event_name(qx)

        fig, ax = plt.subplots(figsize=(7, 4))
        ax.plot(
            risk["generation"],
            risk["fraction_ever_at_or_below_threshold"],
            linewidth=2,
        )
        ax.set_xlabel(self._time_step_xlabel())
        ax.set_ylabel("Fraction that have reached the threshold")
        ax.set_title(f"{event_name.capitalize()} risk over time")
        fig.tight_layout()
        fig.savefig(str(output_path))
        plt.close(fig)

    def plot_observed_vs_true_over_time(self, output_path: str | Path) -> None:
        if self.result.observed_trajectories is None:
            raise ValueError("Result has no observed_trajectories")

        import matplotlib.pyplot as plt

        df = observed_vs_true_by_generation_from_result(self.result)
        fig, ax = plt.subplots(figsize=(8, 4))
        if df.empty:
            ax.text(0.5, 0.5, "No observation data available.", ha="center", va="center")
            ax.axis("off")
        else:
            x = df["generation"]
            if "q25_total" in df.columns and "q75_total" in df.columns:
                ax.fill_between(
                    x,
                    df["q25_total"],
                    df["q75_total"],
                    alpha=0.15,
                    label="True q25-q75",
                )
            if "q25_observed_total" in df.columns and "q75_observed_total" in df.columns:
                ax.fill_between(
                    x,
                    df["q25_observed_total"],
                    df["q75_observed_total"],
                    alpha=0.15,
                    label="Observed q25-q75",
                )

            ax.plot(x, df["mean_total"], linewidth=2, label="Mean true total")
            ax.plot(x, df["mean_observed_total"], linewidth=2, label="Mean observed total")

            ax.set_xlabel(self._time_step_xlabel())
            ax.set_ylabel("Total population size")
            ax.set_title("Observed vs true totals over time")
            ax.legend()

        fig.tight_layout()
        fig.savefig(str(output_path))
        plt.close(fig)

    def plot_patch_extinction_risk_over_time(
        self,
        output_path: str | Path,
        *,
        patch_names: list[str],
    ) -> None:
        if self.result.patch_trajectories is None:
            raise ValueError("Result has no patch_trajectories")

        import matplotlib.pyplot as plt

        risk = patch_risk_by_generation_from_result(self.result, patch_names=patch_names)
        fig, ax = plt.subplots(figsize=(8, 5))
        for name in patch_names:
            sub = risk.loc[risk["patch"] == name]
            ax.plot(
                sub["generation"],
                sub["fraction_extinct"],
                linewidth=2,
                label=name,
            )

        ax.set_xlabel(self._time_step_xlabel())
        ax.set_ylabel("Fraction extinct (total == 0)")
        ax.set_title("Per-patch extinction risk over time")
        ax.legend()
        fig.tight_layout()
        fig.savefig(str(output_path))
        plt.close(fig)

    def plot_occupancy_over_time(
        self,
        output_path: str | Path,
        *,
        patch_names: list[str],
    ) -> None:
        if self.result.patch_trajectories is None:
            raise ValueError("Result has no patch_trajectories")

        import matplotlib.pyplot as plt

        occ = occupancy_by_generation(self.result.patch_trajectories, patch_names=patch_names)
        n_patches = int(occ["patches"].iloc[0]) if not occ.empty else len(patch_names)

        fig, ax = plt.subplots(figsize=(8, 4))
        ax.plot(
            occ["generation"],
            occ["mean_occupied_patches"],
            linewidth=2,
        )
        ax.set_xlabel(self._time_step_xlabel())
        ax.set_ylabel("Mean occupied patches")
        ax.set_title("Metapopulation occupancy over time")
        ax.set_ylim(0, max(1, n_patches))
        fig.tight_layout()
        fig.savefig(str(output_path))
        plt.close(fig)

    def plot_patch_carrying_capacity_over_time(
        self,
        output_path: str | Path,
        *,
        patch_names: list[str],
    ) -> None:
        if self.result.patch_trajectories is None:
            raise ValueError("Result has no patch_trajectories")

        import matplotlib.pyplot as plt

        df0 = self.result.patch_trajectories[0]
        fig, ax = plt.subplots(figsize=(8, 4))

        if "carrying_capacity" not in df0.columns:
            ax.text(0.5, 0.5, "No carrying capacity data available.", ha="center", va="center")
            ax.axis("off")
        else:
            for name in patch_names:
                sub = df0.loc[df0["patch"] == name].sort_values("generation", kind="stable")
                ax.plot(
                    sub["generation"],
                    sub["carrying_capacity"],
                    linewidth=2,
                    label=name,
                )

            ax.set_xlabel(self._time_step_xlabel())
            ax.set_ylabel("Carrying capacity (K)")
            ax.set_title("Patch carrying capacity over time (replicate 0)")
            ax.legend()

        fig.tight_layout()
        fig.savefig(str(output_path))
        plt.close(fig)

    def plot_genetics_over_time(self, output_path: str | Path) -> None:
        """Plot mean genetics proxies over time (when genetics is enabled)."""
        if self.result.genetics_trajectories is None:
            raise ValueError("Result has no genetics_trajectories")

        import matplotlib.pyplot as plt

        df = genetics_by_generation_from_result(self.result)
        fig, ax = plt.subplots(figsize=(8, 4))
        if df.empty:
            ax.text(0.5, 0.5, "No genetics data available.", ha="center", va="center")
            ax.axis("off")
        else:
            ax.plot(
                df["generation"],
                df["mean_inbreeding_coefficient"],
                linewidth=2,
                label="Mean inbreeding coefficient (F proxy)",
            )
            ax.plot(
                df["generation"],
                df["mean_gene_diversity"],
                linewidth=2,
                label="Mean gene diversity (H proxy)",
            )
            ax.set_xlabel(self._time_step_xlabel())
            ax.set_ylabel("Proxy value")
            ax.set_title("Genetics proxies over time")
            ax.set_ylim(0.0, 1.0)
            ax.legend()

        fig.tight_layout()
        fig.savefig(str(output_path))
        plt.close(fig)

    def plot_patch_genetics_over_time(
        self,
        output_path: str | Path,
        *,
        patch_names: list[str],
    ) -> None:
        if self.result.patch_genetics_trajectories is None:
            raise ValueError("Result has no patch_genetics_trajectories")

        import matplotlib.pyplot as plt

        df = patch_genetics_by_generation_from_result(self.result, patch_names=patch_names)
        fig, axes = plt.subplots(nrows=2, ncols=1, figsize=(9, 6), sharex=True)
        ax_f, ax_gd = axes
        if df.empty:
            ax_f.text(0.5, 0.5, "No genetics data available.", ha="center", va="center")
            ax_f.axis("off")
            ax_gd.axis("off")
        else:
            for name in patch_names:
                sub = df.loc[df["patch"] == name]
                ax_f.plot(
                    sub["generation"],
                    sub["mean_inbreeding_coefficient"],
                    linewidth=2,
                    label=name,
                )
                ax_gd.plot(
                    sub["generation"],
                    sub["mean_gene_diversity"],
                    linewidth=2,
                    label=name,
                )

            ax_f.set_ylabel("Mean F proxy")
            ax_f.set_title("Patch genetics over time")
            ax_f.set_ylim(0.0, 1.0)
            ax_f.legend()

            ax_gd.set_xlabel(self._time_step_xlabel())
            ax_gd.set_ylabel("Mean H proxy")
            ax_gd.set_ylim(0.0, 1.0)

        fig.tight_layout()
        fig.savefig(str(output_path))
        plt.close(fig)
