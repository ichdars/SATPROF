from typing import TypeAlias
from .models import ProfilingNode, AggregationNode, Outlier
import math


node: TypeAlias = ProfilingNode | AggregationNode


def node_share(node: node, metric: str = "time") -> float:
    if metric == "ticks":
        if node.ticks_percentage is not None: # type: ignore
            return node.ticks_precentage # type: ignore
        else:
            return 0.0
    return node.percentage


def label_node(node: node, min: float = 0, max: float = 0, metric: str = "time") -> str:
    """"
    function to give the nodes thei necessary information
    """
    if isinstance(node, ProfilingNode):
        if metric == "ticks":
            ticks: str = f"{node.ticks:1.e}" if node.ticks is not None else "n/a"
            return f"{node.name}\n{ticks} ticks \n{node_share(node, metric):.2f}%"
        return f"{node.name}\n{node.time:.2f}s \n{node.percentage:.2f}%"
    if isinstance(node, AggregationNode):
        return f"{node.name}\n{node_share(node, metric):.2f}%\n ({min}, {max}) \n{(node.present_count)} / {node.total_count}" 
    return ""


def calc_node_size(node: node, root: node, metric: str = "time ") -> tuple[float, float]:
    """
    function to calculate each nodes size relative to the solving percentage
    """

    root_share: float = node_share(root, metric)
    frac: float = node_share(node, metric) / root_share if root_share > 0 else 0.0
    size: float = math.sqrt(3 * frac)
    node_size: float = max(0.6, min(size, 3.5))
    font_size: float = max(10.0, min(25.0, 45.0 * frac))
    return node_size, font_size


def calc_edge_width(child: node, root: node, metric: str = "time") -> float:
    """
    function to calculate each edges width relative to the solving percentage
    """

    root_share: float = node_share(root, metric)
    frac: float = node_share(child, metric) / root_share if root_share > 0 else 0.0
    width: float = math.sqrt(3 * frac)
    return max(0.5, min(width, 5.0))


def shared_nodes(root: node) -> set[str]:
    """
    function to evaluate which nodes have more then one parent node
    """

    inner_degrees: dict[str, int] = {}
    visited_edges: set[tuple[str, str]] = set()
    seen: set[str] = set()
    stack = [root]
    res: set[str] = set()

    # perform a depth first search to find the nodes with multiple parents
    while stack:
        current_node = stack.pop()
        if current_node.name in seen:
            continue
        seen.add(current_node.name)
        for child in current_node.children:
            current_edge = (current_node.name, child.name)
            if current_edge not in visited_edges:
                visited_edges.add(current_edge)
                inner_degrees[child.name] = inner_degrees.get(child.name, 0) + 1
            stack.append(child)

    for name, degree in inner_degrees.items():
        if degree > 1:
            res.add(name)
    return res


def draw_tree(dot, node, outliers: dict[str, Outlier] = {}, parent_id=None, drawn=None, shared=None, root: node | None = None, metric: str = "time"):
    """
    function to draw the actual DAG, by identifieng which
    node has a single parent and which one has multiple
    """

    if node is None:
        return

    if drawn is None:
        drawn = set()
        shared = shared_nodes(node)

    node_id = node.name

    root_node = node if root is None else root

    if node_id not in drawn:
        drawn.add(node_id)

        node_size, font_size = calc_node_size(node, root_node, metric)

        if isinstance(node, AggregationNode):
            outlier_data = outliers[node.name]

            dot.node(node_id,
                     label=label_node(node, outlier_data.min_val, outlier_data.max_val, metric),
                     color=node.color,
                     fontcolor="black",
                     shape="rectangle",
                     fixedsize="shape",
                     height=f"{node_size:.2f}",
                     width=f"{node_size * 1.75:.2f}",
                     fontsize=f"{font_size:.0f}"
                     )
        else:
            dot.node(node_id,
                     label=label_node(node, metric=metric),
                     color=node.color,
                     fontcolor="black",
                     shape="rectangle",
                     fixedsize="shape",
                     height=f"{node_size:.2f}",
                     width=f"{node_size * 1.75:.2f}",
                     fontsize=f"{font_size:.0f}"
                     )

        for child in node.children:

            draw_tree(
                dot,
                child,
                outliers=outliers,
                parent_id=node_id,
                drawn=drawn,
                shared=shared,
                root=root_node,
                metric=metric
            )

    if parent_id is not None:
        edge_width = calc_edge_width(node, root_node, metric)
        dot.edge(parent_id, node_id, penwidth=f"{edge_width:.2f}")
