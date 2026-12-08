from pathlib import Path
import pathlib
from typing import Iterable, Optional

import sys
from .models import SolvingStep, SatProfError, Benchmark, LogFileError, BenchmarkSuite, ProfilingNode, ProfileMatrix
from .build_tree import compare_log_to_config
from .aggregate import build_matrix
import re

SOLVER_BANNER = re.compile(r"^c\s+(\S+)\s+SAT\s+SOLVER", re.IGNORECASE)


def read_logfile(log: Path) -> list[SolvingStep]:
    """
    function to extract the needed data out of a single logfile
    """

    pattern = re.compile(r"c\s+(\d+\.\d+)\s+(\d+\.\d+)\s*%\s+(\w+)")
    tick_pattern = re.compile(r"c\s+(\d+\.\d+e[+-]\d+)\s+(\d+\.\d+)\s*%\s+\S+\s+(\d+\.\d+)\s+(\d+\.\d+)\s*%\s+(\w+)")
    res: list[SolvingStep] = []

    right_block: bool = False
    is_valid_benchmark: bool = False
    has_ticks: bool = False


    with log.open("r", encoding="utf-8", errors="replace") as file:
        for line in file:
            line = line.strip()


            if " profiling " in line:
                right_block = True
                is_valid_benchmark = True
                continue
            
            if "[ statistics ]" in line:
                right_block = False 
                continue

            if right_block:
                if "and ticks" in line:
                    has_ticks = True
                    continue

                if has_ticks:

                    match = tick_pattern.search(line)

                    if match:
                        res.append(
                            SolvingStep(
                                name=str(match.group(5)),
                                time=float(match.group(3)),
                                percentage=float(match.group(4)),
                                ticks=float(match.group(1)),
                                ticks_percentage=float(match.group(2))
                            )
                        )
                    continue

                match = pattern.search(line)
                if match:

                    time = float(match.group(1))

                    percentage = float(match.group(2))

                    name = str(match.group(3))

                    res.append(SolvingStep(name, time, percentage))

        if not is_valid_benchmark:
            raise LogFileError(f"didnt find profiling block in {log.stem}")

        if res == []:
            raise LogFileError(f"no solvingsteps available {log.stem}")
    return res


def parse_path(folder: Path, config_tree: dict) -> list[Benchmark]:
    """
    this function takes a path and transforms every logfile into a benchmark object
    """
    res: list[Benchmark] = []
    skipped: list[str] = []
    p = pathlib.Path(folder)
    logs = p.glob("*.log")

    for log in logs:
        try:
            benchmark: Benchmark = create_benchmark(log, config_tree, log.stem, config_tree["solver"])
            res.append(benchmark)
        except LogFileError as e:
            skipped.append(str(e))
    for skip in skipped:
        print(f"warning: skipped {skip}", file=sys.stderr)

    if not res:
        raise SatProfError(f"no usable logfile in {p}")

    return res

def create_benchmark(log_path: Path, config: dict, name: str, solver: str, profiling_lvl: int=2):
    """
    function to transform a single logfile to a benchmark object
    """

    steps: list[SolvingStep] = read_logfile(log_path)
    steps_dict = {s.name: s for s in steps}
    root: ProfilingNode = compare_log_to_config(steps, config)
    return Benchmark(name, solver, profiling_lvl, root, steps_dict)


def load_suite(folder: Path, config: dict) -> tuple[BenchmarkSuite, ProfileMatrix]:
    """
    makes a folder of logfiles to a suite of benchmarks
    """

    suite: BenchmarkSuite = BenchmarkSuite(parse_path(folder, config), config)
    return suite, build_matrix(suite)


def detect_solver(log: Path, seen: Iterable[str]) -> Optional[str]:
    """
    detects the wich solver a given benchmark was created with
    """
    
    found = banner_solver(log)
    if found is None:
        return None
    return {name.lower():  name  for name in seen}.get(found)


def pick_first_log(folder: Path) -> Optional[Path]:

    """
    extracts the first logfile to see which solver the suite was created by
    """
    
    if not folder.exists():
        raise SatProfError(f"Path does not exist: {folder}")
    if folder.is_file():
        return folder
    log =  next(folder.glob("*.log"), None)
    if log is None:
        raise SatProfError(f"no .log-file found in: {folder} ")
    return log


def pick_config(configs: dict[str, dict], solver: Optional[str], src: Path, solver_flag: Optional[str] = None) -> tuple[dict, str]:

    """
    picks the right config file based on the detected solver
    """

    known: list[str] = sorted(configs.keys())

    if solver:
        if solver not in configs:
            raise SatProfError(f"no valid config for solver {solver}, know: {', '.join(known)}")

        return configs[solver], solver

    log: Optional[Path] = pick_first_log(src)
    if log is None:
        raise SatProfError(f"no valid logfile found in {src}")

    found: Optional[str] = detect_solver(log, known)
    if found is None: 
        raise SatProfError(f"could not find a solver from {log.stem}""\n"
                           f"use --solver ( known: { ', '.join(known) })")
    return configs[found], found


def banner_solver(log: Path, max_lines: int = 40) -> Optional[str]:
    """
    matches the banner of the solvers with a given string
    """
    with log.open("r", encoding="utf-8", errors="replace") as file:
        for index, line in enumerate(file):
            if index >= max_lines:
                break

            match = SOLVER_BANNER.match(line.strip())

            if match:
                return match.group(1).lower()
        return None

def verify_solver(log: Path, config: dict) -> None:

    """
    checks if the solver of the logfile matches the config solver
    """

    expected: str = config["solver"].lower()
    found: Optional[str] = banner_solver(log)

    if found is None:
        print(f"warning: no solvername in {log.stem}, expected: {expected}")
        return 

    if found != expected:
        raise LogFileError(f"{log.stem} was produced by {found}, but the config is for {expected}")
        
