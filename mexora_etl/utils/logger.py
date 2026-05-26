"""
Configuration centralisée du logging pour le pipeline ETL Mexora.
Fournit un logger unique utilisé par tous les modules.
"""

import logging
import sys
from config.settings import LOG_FILE, LOG_FORMAT, LOG_DATE_FORMAT


def setup_logger(name: str = "mexora_etl", level: int = logging.INFO) -> logging.Logger:
    """
    Crée et configure le logger principal du pipeline.

    Args:
        name:  Nom du logger.
        level: Niveau de log (INFO par défaut).

    Returns:
        Logger configuré avec handlers fichier + console.
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)

    # Éviter les doublons de handlers si appelé plusieurs fois
    if logger.handlers:
        return logger

    # Formatter unique
    formatter = logging.Formatter(fmt=LOG_FORMAT, datefmt=LOG_DATE_FORMAT)

    # Handler fichier (écrase à chaque run pour un log frais)
    fh = logging.FileHandler(LOG_FILE, mode="w", encoding="utf-8")
    fh.setLevel(level)
    fh.setFormatter(formatter)
    logger.addHandler(fh)

    # Handler console
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(level)
    ch.setFormatter(formatter)
    logger.addHandler(ch)

    return logger


def get_logger(name: str = "mexora_etl") -> logging.Logger:
    """
    Récupère le logger existant ou le crée si absent.

    Args:
        name: Nom du logger.

    Returns:
        Logger configuré.
    """
    logger = logging.getLogger(name)
    if not logger.handlers:
        return setup_logger(name)
    return logger
