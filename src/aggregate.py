from typing import Iterable, Optional
from pathlib import Path
from math import inf

from .models import BenchmarkSuite, ProfileMatrix, Outlier, AggregationNode, SolvingStep
import statistics


def has_ticks(steps: Iterable[SolvingStep]) -> bool:
    return all(step.ticks is not None for step in steps)


def dfs_node_name(config: dict) -> list[str]:

    """
    loads all nodes from config file
    """

    res: list[str] = []
    seen: set[str] = set()
    def step(node: dict):
        current_name = node["name"]
        if current_name in seen:
            return

        seen.add(current_name)
        res.append(current_name)
        
        for child in node.get("children", []):
            step(child)
    step(config)
    return res


def calc_spreading(column: list[float]) -> float:

    """
    calculates the average spreading from the median for the total runtime
    """

    if len(column) < 2:
        return 0.0
    s: list[float] = sorted(column)
    quantile_1: float = statistics.median(s[:len(s)//2])
    quantile_3: float = statistics.median(s[(len(s) + 1) // 2:])
    return quantile_3 - quantile_1


def filter_outliers(matrix: ProfileMatrix, metric: str = "percent") -> dict[str, Outlier]:

    """
    gives back the minimum and maximum benchmark for percentual runtime
    """

    res: dict[str, Outlier] = {}

    for node in matrix.node_order:

        minimum, maximum = inf, -inf
        min_run, max_run = "", ""
        found: bool = False

        for val, present, benchmark in zip(matrix.column(node, metric),
                                            matrix.present[node],
                                            matrix.benchmarks
                                            ):
            if not present:
                continue

            found = True

            if val < minimum:
                minimum = val
                min_run = benchmark
            if val > maximum:
                maximum = val
                max_run = benchmark
            
        if not found:
            minimum, maximum = 0.0, 0.0

        res[node] = Outlier(min_run, max_run, minimum, maximum)

    return res


def write_outliers(outliers: dict[str, Outlier], path: Path = Path("outliers.txt"), metric: str = "time") -> None:

    """
    writes outliers into a text file
    """

    with path.open("w", encoding="utf-8") as file:
        for node, outlier in outliers.items():
            if node != "total":
                file.write(f"{node}: min={outlier.min_val:.2f}% ({outlier.min_run}), max={outlier.max_val:.2f}% ({outlier.max_run})\n")
    return



def build_matrix(suite: BenchmarkSuite) -> ProfileMatrix:

    """
    builds a Profilemarix with the benchmarks as columns and the percentual and total runtime as rows as well 
    as the presence of the solvingsteps 
    """

    node_order: list[str] = dfs_node_name(suite.config)
    percent, time, is_present = {}, {}, {}
    ticks, ticks_percentage = {}, {}
    with_ticks: bool = all(has_ticks(benchmark.steps.values()) for benchmark in suite.benchmarks)
    for name in node_order:
        percent[name], time[name], is_present[name] = [], [], []

        if with_ticks:
            ticks[name], ticks_percentage[name] = [], []

        for benchmark in suite.benchmarks:
            step = benchmark.steps.get(name)
            percent[name].append(step.percentage if step else 0.0)
            time[name].append(step.time if step else 0.0)
            is_present[name].append(step is not None)

            if with_ticks:
                ticks[name].append(step.ticks if step else 0.0)
                ticks_percentage[name].append(step.ticks_percentage if step else 0.0)

    return ProfileMatrix(node_order, [benchmark.name for benchmark in suite.benchmarks], percent, time, is_present, ticks, ticks_percentage)


def matrix_to_tree(matrix: ProfileMatrix, config: dict) -> AggregationNode:

    """
    builds an aggregated tree from the Profilematrix
    """

    def build(config_node: dict):
        name: str = config_node["name"]

        median_ticks: float | None = None
        median_ticks_percentage: float | None = None
        ticks_spread: float | None = None
        time_column: list[float] = matrix.filter_absents(name, "time")
        percentage_column: list[float] = matrix.filter_absents(name, "percent")
        median_time: float = statistics.median(time_column) if time_column else 0.0
        median_percentage: float = statistics.median(percentage_column) if percentage_column else 0.0
        spreading: float = calc_spreading(percentage_column)
        children: list[Optional[AggregationNode]] = [build(child) for child in config_node.get("children", [])]


        if matrix.ticks:
            ticks_col = matrix.filter_absents(name, "ticks")
            ticks_percentage_col = matrix.filter_absents(name, "ticks_percent")
            median_ticks = statistics.median(ticks_col) if ticks_col else 0.0
            median_ticks_percentage = statistics.median(ticks_percentage_col) if ticks_percentage_col else 0.0
            ticks_spread = calc_spreading(ticks_percentage_col)
        

        return AggregationNode(
            name=name,
            lvl=config_node["profiling_lvl"],
            spread=spreading,
            present_count=len([tmp for tmp in matrix.present[name] if tmp]),
            total_count=len(matrix.present[name]),
            color=config_node.get("color", "blue"),
            time=median_time, 
            percentage=median_percentage,
            children=children if children is not None else [], # type: ignore
            ticks=median_ticks,
            ticks_percentage=median_ticks_percentage,
            ticks_spread=ticks_spread
            )
    return build(config)
