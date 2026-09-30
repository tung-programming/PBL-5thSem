from decimal import Decimal
from typing import Any
from uuid import UUID

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Package, PackageVersion, Project, ProjectDependency, SecurityAlert, Vulnerability
)
from app.services.graph import dependency_graph

SEVERITY_WEIGHTS = {
    "NONE": 0.0,
    "UNKNOWN": 1.0,
    "LOW": 1.0,
    "MEDIUM": 2.5,
    "HIGH": 4.0,
    "CRITICAL": 5.0
}


class RiskMLModel:
    def __init__(self):
        self.rf_classifier = RandomForestClassifier(n_estimators=50, random_state=42)
        self.log_reg = LogisticRegression(random_state=42, max_iter=200)
        self._is_trained = False
        self.evaluation_metrics = {}

    def _generate_synthetic_training_data(self):
        """
        Generates structured dataset matching project dependency risk characteristics.
        Features: [vuln_count, max_sev_weight, avg_sev_weight, depth, is_transitive, dependent_count]
        """
        X = []
        y = []

        np.random.seed(42)

        # LOW risk samples (0)
        for _ in range(250):
            vuln_count = np.random.choice([0, 1], p=[0.8, 0.2])
            max_sev = 1.0 if vuln_count > 0 else 0.0
            avg_sev = max_sev
            depth = np.random.randint(1, 4)
            is_transitive = np.random.choice([0, 1])
            dep_count = np.random.randint(0, 5)
            X.append([vuln_count, max_sev, avg_sev, depth, is_transitive, dep_count])
            y.append("LOW")

        # MEDIUM risk samples (1)
        for _ in range(250):
            vuln_count = np.random.randint(1, 3)
            max_sev = np.random.choice([2.5, 4.0], p=[0.7, 0.3])
            avg_sev = (max_sev + 1.0) / 2
            depth = np.random.randint(1, 5)
            is_transitive = np.random.choice([0, 1])
            dep_count = np.random.randint(1, 10)
            X.append([vuln_count, max_sev, avg_sev, depth, is_transitive, dep_count])
            y.append("MEDIUM")

        # HIGH risk samples (2)
        for _ in range(250):
            vuln_count = np.random.randint(2, 6)
            max_sev = np.random.choice([4.0, 5.0], p=[0.4, 0.6])
            avg_sev = (max_sev + 2.5) / 2
            depth = np.random.randint(1, 6)
            is_transitive = np.random.choice([0, 1])
            dep_count = np.random.randint(2, 15)
            X.append([vuln_count, max_sev, avg_sev, depth, is_transitive, dep_count])
            y.append("HIGH")

        return np.array(X), np.array(y)

    def train(self):
        X, y = self._generate_synthetic_training_data()
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)

        # Train both models
        self.rf_classifier.fit(X_train, y_train)
        self.log_reg.fit(X_train, y_train)

        # Evaluate on held-out test split
        rf_preds = self.rf_classifier.predict(X_test)
        lr_preds = self.log_reg.predict(X_test)

        self.evaluation_metrics = {
            "random_forest": {
                "accuracy": round(float(accuracy_score(y_test, rf_preds)), 4),
                "f1_score": round(float(f1_score(y_test, rf_preds, average="macro")), 4),
                "precision": round(float(precision_score(y_test, rf_preds, average="macro")), 4),
                "recall": round(float(recall_score(y_test, rf_preds, average="macro")), 4),
                "confusion_matrix": confusion_matrix(y_test, rf_preds, labels=["LOW", "MEDIUM", "HIGH"]).tolist(),
                "class_order": ["LOW", "MEDIUM", "HIGH"],
                "roc_auc_ovr": round(float(roc_auc_score(y_test, self.rf_classifier.predict_proba(X_test), labels=self.rf_classifier.classes_, multi_class="ovr", average="macro")), 4)
            },
            "logistic_regression": {
                "accuracy": round(float(accuracy_score(y_test, lr_preds)), 4),
                "f1_score": round(float(f1_score(y_test, lr_preds, average="macro")), 4),
                "precision": round(float(precision_score(y_test, lr_preds, average="macro")), 4),
                "recall": round(float(recall_score(y_test, lr_preds, average="macro")), 4),
                "confusion_matrix": confusion_matrix(y_test, lr_preds, labels=["LOW", "MEDIUM", "HIGH"]).tolist(),
                "class_order": ["LOW", "MEDIUM", "HIGH"],
                "roc_auc_ovr": round(float(roc_auc_score(y_test, self.log_reg.predict_proba(X_test), labels=self.log_reg.classes_, multi_class="ovr", average="macro")), 4)
            },
            "evaluation_dataset": "deterministic synthetic ruleset; metrics are not production validation"
        }
        self._is_trained = True

    def predict_risk(self, features: list[float]) -> dict[str, Any]:
        if not self._is_trained:
            self.train()

        X_input = np.array([features])

        rf_probs = self.rf_classifier.predict_proba(X_input)[0]
        lr_probs = self.log_reg.predict_proba(X_input)[0]

        # Ensemble average probabilities
        ensemble_probs = (rf_probs + lr_probs) / 2.0
        classes = self.rf_classifier.classes_

        best_idx = np.argmax(ensemble_probs)
        predicted_tier = classes[best_idx]
        prob_dict = {cls: float(prob) for cls, prob in zip(classes, ensemble_probs)}

        # Continuous risk score calculation (0.0 to 1.0)
        risk_score = prob_dict.get("HIGH", 0.0) * 1.0 + prob_dict.get("MEDIUM", 0.0) * 0.5 + prob_dict.get("LOW", 0.0) * 0.1

        return {
            "predicted_risk_tier": predicted_tier,
            "risk_score": round(float(risk_score), 4),
            "class_probabilities": prob_dict,
            "model_comparison": self.evaluation_metrics
        }


risk_model = RiskMLModel()
risk_model.train()


def assess_project_risk(db: Session, project_id: UUID) -> dict[str, Any]:
    """
    Extracts features for a given project from PostgreSQL and runs ML inference.
    """
    # 1. Fetch project security alerts
    alerts = db.scalars(select(SecurityAlert).where(
        SecurityAlert.project_id == project_id,
        SecurityAlert.status == "OPEN"
    )).all()

    vuln_count = len(alerts)
    severities = [SEVERITY_WEIGHTS.get(a.severity, 1.0) for a in alerts]
    max_sev = max(severities) if severities else 0.0
    avg_sev = sum(severities) / len(severities) if severities else 0.0

    # 2. Fetch dependency graph metrics
    nodes, edges = dependency_graph(db, project_id)
    depth = max([n.get("depth", 1) for n in nodes], default=1)
    dep_count = len(nodes)
    has_transitive = 1 if any(n.get("dependency_type") == "TRANSITIVE" for n in nodes) else 0

    features = [float(vuln_count), float(max_sev), float(avg_sev), float(depth), float(has_transitive), float(dep_count)]

    prediction = risk_model.predict_risk(features)

    return {
        "project_id": str(project_id),
        "overall_risk_tier": prediction["predicted_risk_tier"],
        "risk_score": prediction["risk_score"],
        "features": {
            "open_vulnerabilities": vuln_count,
            "max_severity_weight": max_sev,
            "average_severity_weight": avg_sev,
            "max_dependency_depth": depth,
            "total_dependencies": dep_count,
            "has_transitive": bool(has_transitive)
        },
        "ml_inference": prediction
    }
