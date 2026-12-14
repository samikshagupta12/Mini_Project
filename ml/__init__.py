"""Machine Learning package initialization with Windows Application Control resilience."""
from .compat import ensure_sklearn_compat, get_decision_tree_classifier_class
ensure_sklearn_compat()


def train_decision_tree_model(*args, **kwargs):
    from .train_model import train_decision_tree_model as _train
    return _train(*args, **kwargs)


def predict_readiness(*args, **kwargs):
    from .predict import predict_readiness as _predict
    return _predict(*args, **kwargs)


def get_model_status(*args, **kwargs):
    from .predict import get_model_status as _status
    return _status(*args, **kwargs)


def ensure_model_initialized(*args, **kwargs):
    from .predict import ensure_model_initialized as _init
    return _init(*args, **kwargs)


def get_evaluation_metrics(*args, **kwargs):
    from .model_evaluation import get_evaluation_metrics as _metrics
    return _metrics(*args, **kwargs)


__all__ = [
    "train_decision_tree_model",
    "predict_readiness",
    "get_model_status",
    "ensure_model_initialized",
    "get_evaluation_metrics",
    "ensure_sklearn_compat",
    "get_decision_tree_classifier_class",
]


