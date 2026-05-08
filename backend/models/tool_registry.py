try:
    from models.tool import ToolRegistry
except ImportError:
    from backend.models.tool import ToolRegistry

__all__ = ["ToolRegistry"]
