"""
Tests for ML compatibility layer and Windows Application Control resilience.
Verifies that DecisionTreeClassifier, model training, and prediction succeed
even when Windows Application Control blocks unused C-extensions like _kd_tree.pyd.
"""
import pytest
import numpy as np
from ml.compat import ensure_sklearn_compat, get_decision_tree_classifier_class, CARTDecisionTreeClassifier
from ml.predict import ensure_model_initialized, predict_readiness
from config.settings import TOPICS


def test_ensure_sklearn_compat_active():
    """Verifies that the compatibility layer runs without throwing any error."""
    assert ensure_sklearn_compat() is True


def test_get_decision_tree_classifier_class():
    """Verifies that a valid DecisionTreeClassifier class is returned and can fit data."""
    TreeClf = get_decision_tree_classifier_class()
    clf = TreeClf(criterion="gini", max_depth=6, random_state=42)
    X = np.array([
        [80, 85, 90, 85, 80, 85, 90, 85, 80, 85, 85],
        [30, 35, 40, 35, 30, 35, 40, 35, 30, 35, 35],
        [60, 65, 70, 65, 60, 65, 70, 65, 60, 65, 65],
    ])
    y = np.array(["Interview Ready", "Beginner / Needs Improvement", "Intermediate / Partially Ready"])
    clf.fit(X, y)
    preds = clf.predict(X)
    assert len(preds) == 3
    assert hasattr(clf, "classes_")
    assert hasattr(clf, "predict_proba")


def test_pure_python_cart_decision_tree():
    """Verifies that the native pure-Python CARTDecisionTreeClassifier fits, predicts, and outputs probabilities."""
    clf = CARTDecisionTreeClassifier(max_depth=5, min_samples_split=4, min_samples_leaf=2)
    X = np.array([
        [90, 95, 85, 90, 90, 85, 95, 90, 85, 90, 90],
        [20, 25, 30, 25, 20, 25, 30, 25, 20, 25, 25],
        [65, 60, 70, 65, 60, 65, 70, 65, 60, 65, 65],
        [85, 90, 80, 85, 85, 80, 90, 85, 80, 85, 85],
    ])
    y = np.array(["Interview Ready", "Beginner / Needs Improvement", "Intermediate / Partially Ready", "Interview Ready"])
    clf.fit(X, y)
    preds = clf.predict(X)
    probs = clf.predict_proba(X)
    assert len(preds) == 4
    assert probs.shape == (4, 3)
    assert np.allclose(np.sum(probs, axis=1), 1.0)
    assert clf.score(X, y) >= 0.75


def test_model_initialization_and_prediction_pipeline():
    """Verifies that the complete inference pipeline initializes and predicts readiness cleanly."""
    success, meta, msg = ensure_model_initialized()
    assert success is True
    assert meta is not None
    
    # Test sample prediction
    sample_scores = {topic: 85.0 for topic in TOPICS}
    res = predict_readiness(sample_scores)
    assert "prediction" in res
    assert "confidence" in res
    assert "probabilities" in res
    assert res["prediction"] in ["Interview Ready", "Intermediate / Partially Ready", "Beginner / Needs Improvement"]
