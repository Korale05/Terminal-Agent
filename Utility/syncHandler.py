import functools
import traceback

def sync_handler(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception as error:
            print("FULL ERROR:")
            traceback.print_exc()
            return {
                "success": False,
                "message": str(error),
                "errors": getattr(error, "errors", []),
            }
    return wrapper