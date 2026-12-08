import json

from .models import SolvingStep, ProfilingNode, SatProfError
import pathlib

def config_to_profiling(config_node: dict, steps: dict[str, SolvingStep], metric: str="time") -> ProfilingNode:

    """
    checks which step from the config file is present in the solving steps in the logfile
    """

    name: str = config_node["name"]
    children: list[ProfilingNode] = []
    ellapsed_time: float = 0.0
    percentage: float = 0.0
    ticks: float | None = None
    ticks_percentage: float | None = None



    if name in steps:
        ellapsed_time = steps[name].time
        percentage = steps[name].percentage
        ticks = steps[name].ticks
        ticks_percentage = steps[name].ticks_percentage

    for child in config_node.get("children", []):
        if child["name"] in steps:  
            children.append(config_to_profiling(child, steps))
    
    color = config_node.get("color", "blue")
    
    return ProfilingNode(name,lvl=config_node["profiling_lvl"], time=ellapsed_time, percentage=percentage, ticks=ticks, ticks_percentage=ticks_percentage, color=color ,children=children)
 

def compare_log_to_config(steps: list[SolvingStep], config: dict):
    steps_dict = {step.name: step for step in steps}
    return  config_to_profiling(config, steps_dict)


def load_configs(configs: pathlib.Path) -> dict[str, dict]:

    """
    loads the given config from /configs folder
    """

    res: dict[str, dict] = {}
    p: pathlib.Path = pathlib.Path(configs)
    for config_path in p.glob("*.json"):
        with config_path.open(encoding="utf-8") as file:
            config = json.load(file)
            name = config.get("solver") if config.get("solver") else ""
            if name is None:
                raise SatProfError("Could not detect a Solver")
            if name in res:
                raise SatProfError("Solver is already configurated")
            res[name] = config
    return res
