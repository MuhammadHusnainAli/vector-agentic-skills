from fastmcp import FastMCP

mcp = FastMCP("Local")


@mcp.tool
def add(a: int, b: int) -> int:
    """Add two integers."""
    print("adding", a, b)
    return a + b


if __name__ == "__main__":
    mcp.run()
