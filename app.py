# ckn_tree_app.py
# pip install dash dash-cytoscape

import json
from collections import defaultdict

from dash import Dash, html, dcc, Input, Output, State
import dash_cytoscape as cyto


TREE_FILES = {
    "anatomy": "ckn_tree_anatomy.json",
    "lineage": "ckn_tree_lineage.json",
}

ROOT_ID = "root"

X_SPACING = 280
Y_SPACING = 64
X_OFFSET = 80
Y_OFFSET = 85
LAYER_LABEL_Y = 25

DEFAULT_LAYER_LABELS = {
    0: "Layer 0",
    1: "Layer 1",
    2: "Layer 2",
    3: "Layer 3",
    4: "Layer 4",
    5: "Layer 5",
    6: "Layer 6",
    7: "Layer 7",
}


def load_tree(path):
    """Load nodes, edges, layer labels, and child lookup from JSON."""
    with open(path, "r", encoding="utf-8") as f:
        tree = json.load(f)

    nodes = {
        node_id: {
            "label": node_data["label"],
            "type": node_data.get("type", ""),
        }
        for node_id, node_data in tree["nodes"].items()
    }

    edges = [tuple(edge) for edge in tree["edges"]]

    layer_labels = {
        int(k): v
        for k, v in tree.get("layer_labels", DEFAULT_LAYER_LABELS).items()
    }

    children = defaultdict(list)
    for parent, child in edges:
        children[parent].append(child)

    return nodes, edges, layer_labels, children


def get_tree_data(tree_name):
    """Return loaded data for the selected tree."""
    return load_tree(TREE_FILES[tree_name])


def visible_nodes(expanded, children, root=ROOT_ID):
    """Return nodes visible under the current expanded/collapsed state."""
    visible = {root}
    stack = [root]

    while stack:
        parent = stack.pop()

        if parent not in expanded:
            continue

        for child in children[parent]:
            visible.add(child)
            stack.append(child)

    return visible


def compute_layout(expanded, children, root=ROOT_ID):
    """
    Compute compact left-to-right positions for visible nodes.

    Hidden descendants are ignored, so collapsed branches do not reserve space.
    """
    visible = visible_nodes(expanded, children, root=root)
    depths = {}
    y_positions = {}
    next_leaf_index = 0

    def place(node_id, depth):
        nonlocal next_leaf_index

        depths[node_id] = depth

        visible_children = [
            child
            for child in children[node_id]
            if child in visible and node_id in expanded
        ]

        if not visible_children:
            y = Y_OFFSET + next_leaf_index * Y_SPACING
            y_positions[node_id] = y
            next_leaf_index += 1
            return y

        child_ys = [place(child, depth + 1) for child in visible_children]
        y = sum(child_ys) / len(child_ys)
        y_positions[node_id] = y
        return y

    place(root, 0)

    positions = {
        node_id: {
            "x": X_OFFSET + depths[node_id] * X_SPACING,
            "y": y_positions[node_id],
        }
        for node_id in visible
    }

    return visible, positions, depths


def make_node(node_id, expanded, nodes, children, positions, depths):
    """Create one Cytoscape node element."""
    label = nodes[node_id]["label"]
    has_children = bool(children[node_id])

    if has_children:
        label = f"{'▾' if node_id in expanded else '▸'} {label}"

    return {
        "data": {
            "id": node_id,
            "label": label,
            "layer": depths[node_id],
        },
        "position": positions[node_id],
        "selectable": False,
        "grabbable": False,
    }


def make_edge(parent, child):
    """Create one Cytoscape edge element."""
    return {
        "data": {
            "source": parent,
            "target": child,
        },
        "selectable": False,
    }


def make_layer_labels(depths, layer_labels):
    """Create fixed column labels for visible layers."""
    if not depths:
        return []

    return [
        {
            "data": {
                "id": f"layer_label_{depth}",
                "label": layer_labels.get(depth, f"Layer {depth}"),
                "layer": depth,
            },
            "position": {
                "x": X_OFFSET + depth * X_SPACING,
                "y": LAYER_LABEL_Y,
            },
            "classes": "layer-label",
            "selectable": False,
            "grabbable": False,
            "locked": True,
        }
        for depth in range(max(depths.values()) + 1)
    ]


def build_elements(tree_name, expanded):
    """Build all visible Cytoscape elements for the selected tree."""
    nodes, edges, layer_labels, children = get_tree_data(tree_name)
    visible, positions, depths = compute_layout(expanded, children)

    labels = make_layer_labels(depths, layer_labels)

    edge_elements = [
        make_edge(parent, child)
        for parent, child in edges
        if parent in visible and child in visible
    ]

    node_elements = [
        make_node(node_id, expanded, nodes, children, positions, depths)
        for node_id in nodes
        if node_id in visible
    ]

    return labels + edge_elements + node_elements


STYLESHEET = [
    {
        "selector": "node",
        "style": {
            "label": "data(label)",
            "font-size": "14px",
            "text-valign": "center",
            "text-halign": "right",
            "width": "16px",
            "height": "16px",
            "border-width": 0,
            "overlay-opacity": 0,
        },
    },
    {
        "selector": ".layer-label",
        "style": {
            "label": "data(label)",
            "font-size": "13px",
            "font-weight": "bold",
            "text-valign": "center",
            "text-halign": "center",
            "background-opacity": 0,
            "border-opacity": 0,
            "events": "no",
        },
    },
    {"selector": "node[layer = 0]", "style": {"background-color": "#666666"}},
    {"selector": "node[layer = 1]", "style": {"background-color": "#0072B2"}},
    {"selector": "node[layer = 2]", "style": {"background-color": "#009E73"}},
    {"selector": "node[layer = 3]", "style": {"background-color": "#E69F00"}},
    {"selector": "node[layer = 4]", "style": {"background-color": "#D55E00"}},
    {"selector": "node[layer = 5]", "style": {"background-color": "#CC79A7"}},
    {"selector": "node[layer = 6]", "style": {"background-color": "#56B4E9"}},
    {"selector": "node[layer = 7]", "style": {"background-color": "#F0E442"}},
    {
        "selector": "edge",
        "style": {
            "curve-style": "bezier",
            "target-arrow-shape": "triangle",
            "line-color": "#BEBEBE",
            "target-arrow-color": "#BEBEBE",
            "width": 1.5,
            "overlay-opacity": 0,
        },
    },
]


app = Dash(__name__)

INITIAL_TREE = "anatomy"
INITIAL_EXPANDED = [ROOT_ID]

app.layout = html.Div(
    [
        html.H3("Cell knowledge network tree"),
        html.P("Click a node to expand or collapse its children."),

        dcc.RadioItems(
            id="tree-selector",
            options=[
                {"label": "Anatomy", "value": "anatomy"},
                {"label": "Lineage", "value": "lineage"},
            ],
            value=INITIAL_TREE,
            inline=True,
            style={"marginBottom": "12px"},
        ),

        dcc.Store(id="expanded-store", data=INITIAL_EXPANDED),

        cyto.Cytoscape(
            id="tree",
            elements=build_elements(INITIAL_TREE, set(INITIAL_EXPANDED)),
            layout={"name": "preset", "fit": False},
            style={
                "width": "100%",
                "height": "850px",
                "border": "1px solid #ddd",
            },
            stylesheet=STYLESHEET,
            autoungrabify=True,
            autounselectify=True,
            boxSelectionEnabled=False,
            minZoom=0.25,
            maxZoom=2.0,
            wheelSensitivity=0.15,
        ),
    ],
    style={
        "font-family": "Arial, sans-serif",
        "margin": "20px",
    },
)


@app.callback(
    Output("expanded-store", "data"),
    Input("tree", "tapNodeData"),
    Input("tree-selector", "value"),
    State("expanded-store", "data"),
    prevent_initial_call=True,
)
def update_expanded_state(tapped_node, tree_name, expanded_data):
    """Toggle clicked branch nodes open/closed; reset expansion when tree changes."""
    ctx = getattr(__import__("dash"), "callback_context")

    if ctx.triggered and ctx.triggered[0]["prop_id"] == "tree-selector.value":
        return [ROOT_ID]

    if not tapped_node:
        return expanded_data

    _, _, _, children = get_tree_data(tree_name)
    node_id = tapped_node["id"]

    if node_id.startswith("layer_label_") or not children[node_id]:
        return expanded_data

    expanded = set(expanded_data or [])

    if node_id in expanded:
        expanded.remove(node_id)
    else:
        expanded.add(node_id)

    return sorted(expanded)


@app.callback(
    Output("tree", "elements"),
    Input("tree-selector", "value"),
    Input("expanded-store", "data"),
)
def update_tree_elements(tree_name, expanded_data):
    """Re-render visible tree after tree selection or expansion state changes."""
    return build_elements(tree_name, set(expanded_data or []))


# Expose server for Render
server = app.server

if __name__ == "__main__":
    app.run(debug=True)