from .base import Detector
from .rules.email import EmailDetector
from .rules.phone import PhoneDetector
from .rules.rut import RutDetector

__all__ = ["Detector", "EmailDetector", "PhoneDetector", "RutDetector"]
