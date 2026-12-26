
import functools
import traceback

def async_handler(fn):
    @functools.wraps(fn)
    async def wrapper(*args, **kwargs):
        try:
            return await fn(*args, **kwargs)
        except Exception as error:
            print("FULL ERROR:")
            traceback.print_exc()
            return {
                "success": False,
                "message": str(error),
                "errors": getattr(error, "errors", []),
            }
    return wrapper