from dataclasses import dataclass, field


@dataclass
class ProfilingNode:
    name: str
    lvl: int
    time: float = 0.0
    percentage: float = 0.0
    color: str = "blue"
    children: list["ProfilingNode"] = field(default_factory=list)
    ticks: float | None = None
    ticks_percentage: float | None = None

@dataclass
class AggregationNode:
    name: str
    lvl: int
    spread: float
    present_count: int
    total_count: int
    color: str
    time: float = 0.0
    percentage: float = 0.0
    children: list["AggregationNode"] = field(default_factory=list)
    ticks: float | None = None
    ticks_precentage: float | None = None
    ticks_spread: float | None = None


@dataclass
class SolvingStep:
    name: str
    time: float
    percentage: float
    ticks: float | None = None
    ticks_percentage: float | None = None


@dataclass
class Benchmark:
    name: str
    solver: str
    profiling_level: int
    root: ProfilingNode
    steps: dict[str, SolvingStep]

@dataclass
class BenchmarkSuite:
    benchmarks: list[Benchmark]
    config: dict


@dataclass
class Outlier:
    min_run: str
    max_run: str
    min_val: float = 0.0
    max_val: float = 0.0


@dataclass
class ProfileMatrix:
    node_order: list[str]
    benchmarks: list[str]
    percent: dict[str, list[float]]
    time: dict[str, list[float]]
    present: dict[str, list[bool]]
    ticks: dict[str, list[float]] = field(default_factory=dict)
    ticks_percentage: dict[str, list[float]] = field(default_factory=dict)


    def column(self, name: str, metric: str = "precent") -> list[float]:

        if metric == "ticks":
            return self.ticks[name]
        if metric == "ticks_percent":
            return self.ticks_percentage[name]
        return self.percent[name] if metric == "percent" else self.time[name]


    def filter_absents(self, name: str, metric: str = "percent") -> list[float]:
        """ method to filter out all absent values """

        column: list[float] = self.column(name, metric) 
        return [val for val, present in zip(column, self.present[name]) if present]


class SatProfError(Exception):
    pass

class LogFileError(SatProfError):
    pass
