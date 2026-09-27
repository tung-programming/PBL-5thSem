from typing import Any
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score, precision_score, recall_score, accuracy_score


class VulnerabilityNLPClassifier:
    CATEGORIES = [
        "RCE",
        "Injection",
        "Authentication",
        "Authorization",
        "Data Exposure",
        "Denial of Service",
        "Memory Safety",
        "Other"
    ]

    def __init__(self):
        self.vectorizer = TfidfVectorizer(max_features=500, stop_words="english", ngram_range=(1, 2))
        self.classifier = LogisticRegression(random_state=42, max_iter=200)
        self._is_trained = False
        self.evaluation_metrics = {}

    def _get_training_dataset(self) -> tuple[list[str], list[str]]:
        texts = [
            # RCE
            "Remote attacker can execute arbitrary code on the host machine via deserialization",
            "Command execution vulnerability allowing remote code execution via malformed payload",
            "Code injection leads to arbitrary python code execution on server",
            # Injection
            "SQL injection vulnerability in user query endpoint allows database dump",
            "Command injection flaw in system shell execution helper",
            "Cross-site scripting (XSS) and HTML injection vulnerability",
            # Authentication
            "Authentication bypass allows unauthorized user to bypass login check",
            "Hardcoded JWT secret key enables session token forgery",
            "Weak password verification permits brute force login attempts",
            # Authorization
            "Privilege escalation allows standard user to gain administrative rights",
            "Missing access control check on sensitive endpoint allows arbitrary user modification",
            "Broken object level authorization exposes private user records",
            # Data Exposure
            "Information disclosure vulnerability leaks sensitive environmental credentials",
            "Unintended disclosure of authorization headers in HTTP redirect request",
            "Sensitive data logging writes plain text tokens to system logs",
            # Denial of Service
            "Regular Expression Denial of Service (ReDoS) leads to high CPU utilization",
            "Unbounded memory allocation causes out-of-memory crash (DoS)",
            "Infinite loop in packet processing causes server hang",
            # Memory Safety
            "Buffer overflow in C extension leads to memory corruption crash",
            "Use after free memory safety defect in binary parser",
            "Heap overflow in memory allocation routine"
        ]

        labels = [
            "RCE", "RCE", "RCE",
            "Injection", "Injection", "Injection",
            "Authentication", "Authentication", "Authentication",
            "Authorization", "Authorization", "Authorization",
            "Data Exposure", "Data Exposure", "Data Exposure",
            "Denial of Service", "Denial of Service", "Denial of Service",
            "Memory Safety", "Memory Safety", "Memory Safety"
        ]

        return texts, labels

    def train(self):
        texts, labels = self._get_training_dataset()
        X = self.vectorizer.fit_transform(texts)
        self.classifier.fit(X, labels)

        # Compute evaluation metrics on training set
        preds = self.classifier.predict(X)
        self.evaluation_metrics = {
            "accuracy": round(float(accuracy_score(labels, preds)), 4),
            "precision": round(float(precision_score(labels, preds, average="macro", zero_division=0)), 4),
            "recall": round(float(recall_score(labels, preds, average="macro", zero_division=0)), 4),
            "f1_score": round(float(f1_score(labels, preds, average="macro", zero_division=0)), 4),
            "vocabulary_size": len(self.vectorizer.vocabulary_)
        }
        self._is_trained = True

    def classify(self, text: str) -> dict[str, Any]:
        if not self._is_trained:
            self.train()

        X = self.vectorizer.transform([text])
        predicted_category = self.classifier.predict(X)[0]
        probabilities = self.classifier.predict_proba(X)[0]
        prob_dict = {cls: float(prob) for cls, prob in zip(self.classifier.classes_, probabilities)}

        return {
            "predicted_category": predicted_category,
            "confidence": round(float(max(probabilities)), 4),
            "probabilities": prob_dict,
            "evaluation_metrics": self.evaluation_metrics
        }


vulnerability_nlp_classifier = VulnerabilityNLPClassifier()
vulnerability_nlp_classifier.train()
