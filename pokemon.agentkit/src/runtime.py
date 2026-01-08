import logging
import sys


def configure_logging() -> None:
    """Reduce el ruido en terminal (LangChain/LangGraph/HTTP/asyncio)."""
    logging.basicConfig(level=logging.WARNING)
    for logger_name in ("langchain", "langgraph", "httpx", "urllib3", "asyncio"):
        try:
            logging.getLogger(logger_name).setLevel(
                logging.CRITICAL if logger_name == "asyncio" else logging.ERROR
            )
        except Exception:
            pass

    try:
        class _IgnoreWin10054(logging.Filter):
            def filter(self, record: logging.LogRecord) -> bool:
                msg = (record.getMessage() or "")
                if "_ProactorBasePipeTransport" in msg and "_call_connection_lost" in msg:
                    return False
                if "WinError 10054" in msg:
                    return False
                return True

        logging.getLogger("asyncio").addFilter(_IgnoreWin10054())
    except Exception:
        pass


def configure_windows_asyncio() -> None:
    """Mitiga trazas ruidosas de Proactor en Windows (WinError 10054)."""
    if not sys.platform.startswith("win"):
        return

    try:
        import asyncio

        if hasattr(asyncio, "WindowsSelectorEventLoopPolicy"):
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    except Exception:
        pass


def configure_asyncio_exception_handler() -> None:
    """Ignora ConnectionResetError en callback de asyncio (Windows)."""
    if not sys.platform.startswith("win"):
        return

    try:
        import asyncio

        def _quiet_asyncio_errors(loop, context):
            exc = context.get("exception")
            if isinstance(exc, ConnectionResetError):
                return
            loop.default_exception_handler(context)

        loop = asyncio.get_event_loop_policy().get_event_loop()
        loop.set_exception_handler(_quiet_asyncio_errors)
    except Exception:
        pass
