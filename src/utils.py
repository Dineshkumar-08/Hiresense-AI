"""
Utility Helpers Module
Provides shared utilities for logging, path management, and resource monitoring.
"""

import os
import sys
import logging
from typing import Optional

def setup_logger(name: str, log_level: str = "INFO") -> logging.Logger:
    """
    Sets up a standard console logger for unified pipeline logging.
    
    Args:
        name: Name of the logger module.
        log_level: Level of logging (INFO, DEBUG, WARNING, ERROR).
        
    Returns:
        Configured logger instance.
    """
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))
    
    # Check if handlers already exist to avoid duplicates
    if not logger.handlers:
        formatter = logging.Formatter(
            fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
        
    return logger

def check_memory_usage() -> float:
    """
    Checks the current memory usage of the process.
    
    Returns:
        Memory usage in Megabytes (MB).
    """
    try:
        import psutil
        process = psutil.Process(os.getpid())
        return process.memory_info().rss / (1024 ** 2)
    except ImportError:
        # psutil not installed fallback
        return 0.0
