"""Report step: build charts and a summary table from the loaded data.

Writes PNG charts (light and dark versions) and refreshes the "latest run"
section of the README between two marker comments.
"""

from __future__ import annotations

import argparse
import logging
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from sqlalchemy import select  # noqa: E402
from sqlalchemy.engine import Engine  # noqa: E402

from pipeline import config, load  # noqa: E402

logger = logging.getLogger(__name__)

README_START = "<!-- LATEST:START -->"
README_END = "<!-- LATEST:END -->"

# One fixed color per city, validated for color-vision deficiency on both surfaces.
THEMES = {
    "light": {
        "surface": "#ffffff",
        "text": "#1f2328",
        "muted": "#59636e",
        "grid": "#e6e8eb",
        "forecast": "#f3f4f6",
        "series": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"],
    },
    "dark": {
        "surface": "#0d1117",
        "text": "#e6edf3",
        "muted": "#9198a1",
        "grid": "#21262d",
        "forecast": "#161b22",
        "series": ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b"],
    },
}
CITY_ORDER = [city.name for city in config.CITIES]


def load_frame(engine: Engine) -> pd.DataFrame:
    """Read all hourly rows into a DataFrame sorted by city and time."""
    with engine.connect() as conn:
        rows = conn.execute(select(load.weather_hourly)).mappings().all()
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["observed_at"] = pd.to_datetime(df["observed_at"])
    return df.sort_values(["city", "observed_at"]).reset_index(drop=True)


def plot_temperature(df: pd.DataFrame, path: Path, mode: str, now: datetime) -> None:
    """Line chart of hourly temperature per city, with the forecast window shaded."""
    t = THEMES[mode]
    fig, ax = plt.subplots(figsize=(10, 4.2), dpi=150)
    fig.patch.set_facecolor(t["surface"])
    ax.set_facecolor(t["surface"])

    start, end = df["observed_at"].min(), df["observed_at"].max()
    if start <= now <= end:
        ax.axvspan(now, end, color=t["forecast"], zorder=0, linewidth=0)
        ax.axvline(now, color=t["muted"], linewidth=1, linestyle=(0, (3, 3)), zorder=1)
        ax.text(
            end,
            0.98,
            "Forecast ",
            transform=ax.get_xaxis_transform(),
            color=t["muted"],
            fontsize=8.5,
            ha="right",
            va="top",
            zorder=3,
        )

    for i, city in enumerate(CITY_ORDER):
        data = df[df["city"] == city]
        if data.empty:
            continue
        ax.plot(
            data["observed_at"],
            data["temperature_c"],
            color=t["series"][i],
            linewidth=2,
            label=city,
            solid_capstyle="round",
            zorder=2,
        )

    ax.set_ylabel("Temperature (°C)", color=t["muted"], fontsize=9)
    ax.grid(axis="y", color=t["grid"], linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(t["grid"])
    ax.tick_params(colors=t["muted"], labelsize=8.5, length=0)
    ax.xaxis.set_major_locator(mdates.HourLocator(byhour=[0, 12]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d\n%H:%M"))
    ax.set_xlim(start, end)

    legend = ax.legend(
        loc="lower left",
        bbox_to_anchor=(-0.01, 1.0),
        ncol=len(CITY_ORDER),
        frameon=False,
        fontsize=9,
        handlelength=1.6,
        columnspacing=1.4,
        borderaxespad=0.2,
    )
    for text in legend.get_texts():
        text.set_color(t["text"])
    ax.set_title(
        "Hourly temperature in five Florida cities",
        loc="left",
        pad=30,
        color=t["text"],
        fontsize=12,
        fontweight="bold",
    )
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, facecolor=t["surface"], bbox_inches="tight")
    plt.close(fig)


def summary_table(df: pd.DataFrame, now: datetime) -> str:
    """Markdown table: today's min/max temperature, humidity and rain per city."""
    today = df[df["observed_at"].dt.date == now.date()]
    if today.empty:
        today = df[df["observed_at"].dt.date == df["observed_at"].dt.date.max()]
    stats = (
        today.groupby("city")
        .agg(
            low=("temperature_c", "min"),
            high=("temperature_c", "max"),
            humidity=("humidity_pct", "mean"),
            rain=("precipitation_mm", "sum"),
        )
        .reindex([c for c in CITY_ORDER if c in set(today["city"])])
    )
    lines = [
        "| City | Low (°C) | High (°C) | Avg humidity (%) | Rain (mm) |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for city, row in stats.iterrows():
        lines.append(
            f"| {city} | {row.low:.1f} | {row.high:.1f} | {row.humidity:.0f} | {row.rain:.1f} |"
        )
    return "\n".join(lines)


def update_readme(readme: Path, table: str, now: datetime, rows: int) -> None:
    """Replace the content between the README markers with fresh results."""
    block = "\n".join(
        [
            README_START,
            f"_Last run: {now:%B %d, %Y at %H:%M} ET · {rows:,} hourly rows loaded_",
            "",
            "<picture>",
            '  <source media="(prefers-color-scheme: dark)" '
            'srcset="docs/images/temperature-dark.png"/>',
            '  <img src="docs/images/temperature-light.png" '
            'alt="Hourly temperature in five Florida cities" width="100%"/>',
            "</picture>",
            "",
            f"**Today ({now:%b %d})**",
            "",
            table,
            README_END,
        ]
    )
    text = readme.read_text(encoding="utf-8")
    pattern = re.compile(re.escape(README_START) + ".*?" + re.escape(README_END), re.S)
    if not pattern.search(text):
        raise ValueError("README markers not found")
    readme.write_text(pattern.sub(lambda _: block, text), encoding="utf-8")


def build_report(engine: Engine, out_dir: Path, readme: Path | None, now: datetime) -> int:
    df = load_frame(engine)
    if df.empty:
        logger.warning("No data to report")
        return 0
    for mode in THEMES:
        plot_temperature(df, out_dir / f"temperature-{mode}.png", mode, now)
    if readme is not None:
        update_readme(readme, summary_table(df, now), now, len(df))
    logger.info("Report built from %d rows", len(df))
    return len(df)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build charts and README summary")
    parser.add_argument("--out", type=Path, default=Path("docs/images"))
    parser.add_argument("--readme", type=Path, default=Path("README.md"))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    now = datetime.now(ZoneInfo(config.TIMEZONE)).replace(tzinfo=None)
    build_report(load.get_engine(config.DATABASE_URL), args.out, args.readme, now)


if __name__ == "__main__":
    main()
