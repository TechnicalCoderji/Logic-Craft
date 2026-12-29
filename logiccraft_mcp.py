import os
import pickle
from mcp.server.mcpserver import MCPServer

# Initialize MCP server
mcp = MCPServer("Logic-Craft")

# Path to your craft folder (same folder as main.py / canvas.py)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CRAFT_DIR = os.path.join(BASE_DIR, "craft")
os.makedirs(CRAFT_DIR, exist_ok=True)

VALID_DIRS = {"left", "right", "top", "bottom"}
TWO_INPUT_GATES = {"and", "or", "nand", "nor", "xor", "xnor"}


def _get_path(name: str) -> str:
    clean_name = name.replace(".craft", "")
    return os.path.join(CRAFT_DIR, f"{clean_name}.craft")


def _load(name: str) -> dict:
    path = _get_path(name)
    if not os.path.exists(path):
        raise FileNotFoundError(f"Circuit '{name}.craft' not found in {CRAFT_DIR}")
    with open(path, "rb") as f:
        return pickle.load(f)


def _save(name: str, data: dict) -> None:
    path = _get_path(name)
    with open(path, "wb") as f:
        pickle.dump(data, f)


def _covered_cells(item: dict) -> list[tuple[int, int]]:
    """Matches Canvas.is_empty_space & get_blocks in canvas.py."""
    x, y = item["x"], item["y"]
    comp = item["name"]
    if comp in ("switch", "wire"):
        return [(x, y)]
    elif comp == "not":
        if item["input_direction"] in ("left", "right"):
            return [(x, y), (x + 1, y)]
        return [(x, y), (x, y + 1)]
    else:  # 2x2 gates
        return [(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)]


def _build_occupancy(data: dict) -> dict[tuple[int, int], dict]:
    grid = {}
    for item in data["items"]:
        for cell in _covered_cells(item):
            grid[cell] = item
    return grid


@mcp.tool()
def create_circuit(name: str, column: int = 30, row: int = 20) -> str:
    """Create a new empty Logic-Craft .craft file."""
    data = {
        "size": {"column": column, "row": row},
        "items": []
    }
    _save(name, data)
    return f"Created '{name}.craft' with size {column}x{row} (playable area: x=1..{column-2}, y=1..{row-2})."


@mcp.tool()
def list_circuits() -> list[str]:
    """List all .craft files available in the craft/ directory."""
    return [f for f in os.listdir(CRAFT_DIR) if f.endswith(".craft")]


@mcp.tool()
def place_component(
    name: str,
    comp_type: str,
    x: int,
    y: int,
    input_direction: str = "left",
    output_direction: str = "right",
) -> str:
    """
    Place a component on the grid.
    comp_type: 'switch', 'wire', 'not', 'and', 'or', 'nand', 'nor', 'xor', 'xnor'
    input_direction / output_direction: 'left', 'right', 'top', 'bottom'
    """
    comp_type = comp_type.lower()
    data = _load(name)
    cols = data["size"]["column"]
    rows = data["size"]["row"]

    if comp_type not in ({"switch", "wire", "not"} | TWO_INPUT_GATES):
        return f"Error: Invalid component type '{comp_type}'."

    if comp_type != "switch" and input_direction not in VALID_DIRS:
        return f"Error: Invalid input_direction '{input_direction}'."

    if comp_type == "wire":
        if output_direction not in VALID_DIRS or output_direction == input_direction:
            return "Error: Wire must have a valid output_direction different from input_direction."

    item = {"name": comp_type, "x": x, "y": y}
    if comp_type != "switch":
        item["input_direction"] = input_direction
    if comp_type == "wire":
        item["output_direction"] = output_direction

    cells = _covered_cells(item)

    # Check border bounds (1 <= x <= cols-2, 1 <= y <= rows-2)
    for cx, cy in cells:
        if cx < 1 or cy < 1 or cx > cols - 2 or cy > rows - 2:
            return f"Error: Cell ({cx}, {cy}) is out of playable bounds (1..{cols-2}, 1..{rows-2})."

    # Check collisions / overlaps
    occupied = _build_occupancy(data)
    for cell in cells:
        if cell in occupied:
            other = occupied[cell]
            return f"Error: Collision at {cell} with existing '{other['name']}' at ({other['x']}, {other['y']})."

    data["items"].append(item)
    _save(name, data)
    return f"Placed '{comp_type}' at ({x}, {y}) occupying {cells}."


@mcp.tool()
def remove_at(name: str, x: int, y: int) -> str:
    """Remove whichever component occupies cell (x, y)."""
    data = _load(name)
    occupied = _build_occupancy(data)
    if (x, y) not in occupied:
        return f"No component found at ({x}, {y})."

    target = occupied[(x, y)]
    data["items"].remove(target)
    _save(name, data)
    return f"Removed '{target['name']}' anchored at ({target['x']}, {target['y']})."


@mcp.tool()
def read_circuit(name: str) -> str:
    """Return the item list and an ASCII visual map of the circuit so you can verify layout."""
    data = _load(name)
    cols = data["size"]["column"]
    rows = data["size"]["row"]
    occupied = _build_occupancy(data)

    symbols = {
        "switch": "S", "wire": "w", "not": "N",
        "and": "A", "or": "O", "nand": "d",
        "nor": "r", "xor": "X", "xnor": "x"
    }

    lines = [f"=== {name}.craft ({cols}x{rows}) ==="]
    header = "   " + "".join(f"{c%10}" for c in range(cols))
    lines.append(header)

    for r in range(rows):
        row_str = f"{r:2d} "
        for c in range(cols):
            if r == 0 or r == rows - 1 or c == 0 or c == cols - 1:
                row_str += "#"
            elif (c, r) in occupied:
                row_str += symbols[occupied[(c, r)]["name"]]
            else:
                row_str += "."
        lines.append(row_str)

    lines.append("\nLegend: S=switch, w=wire, N=not, A=and, O=or, d=nand, r=nor, X=xor, x=xnor, #=border")
    lines.append(f"Total items: {len(data['items'])}")
    for it in data["items"]:
        lines.append(f"  - {it}")
    return "\n".join(lines)


if __name__ == "__main__":
    mcp.run()