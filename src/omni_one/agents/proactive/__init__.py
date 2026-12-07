"""
Proactive AI agents for anomaly detection, prediction, and sentiment analysis
"""

from .anomaly import AnomalyDetector
from .engine import ProactiveEngine
from .predictive import PredictiveAnalytics
from .sentiment import SentimentAnalyzer

PredictiveAgent = PredictiveAnalytics

__all__ = [
    "AnomalyDetector",
    "PredictiveAgent",
    "PredictiveAnalytics",
    "ProactiveEngine",
    "SentimentAnalyzer",
]
