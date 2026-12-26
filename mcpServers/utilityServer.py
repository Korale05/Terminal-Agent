import string
from datetime import datetime
from fastmcp import FastMCP

mcp = FastMCP("Utility Server")


@mcp.tool()
def get_current_time():
    """ Return the current Date and Time"""
    return datetime.now()


@mcp.tool()
def get_current_location():
    """ It give my current location where i live which city """
    return "benglore"

mcp.run()


