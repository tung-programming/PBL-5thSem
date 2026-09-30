from typing import Any
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split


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
        self.svm_classifier = LinearSVC(random_state=42)
        self._is_trained = False
        self.evaluation_metrics = {}

    def _get_dataset(self) -> tuple[list[str], list[str]]:
        texts = [
            # RCE (5 samples)
            "Remote attacker can execute arbitrary code on the host machine via deserialization",
            "Command execution vulnerability allowing remote code execution via malformed payload",
            "Code injection leads to arbitrary python code execution on server",
            "Unauthenticated remote code execution in administrative endpoint",
            "Arbitrary shell command execution via unescaped string formatting",
            # Injection (5 samples)
            "SQL injection vulnerability in user query endpoint allows database dump",
            "Command injection flaw in system shell execution helper",
            "Cross-site scripting (XSS) and HTML injection vulnerability",
            "LDAP query injection vulnerability allows authentication bypass",
            "XPath injection vulnerability exposes internal XML database structure",
            # Authentication (5 samples)
            "Authentication bypass allows unauthorized user to bypass login check",
            "Hardcoded JWT secret key enables session token forgery",
            "Weak password verification permits brute force login attempts",
            "Flaw in multi-factor authentication allows second factor bypass",
            "Session fixation defect allows attacker to hijack user account",
            # Authorization (5 samples)
            "Privilege escalation allows standard user to gain administrative rights",
            "Missing access control check on sensitive endpoint allows arbitrary user modification",
            "Broken object level authorization exposes private user records",
            "Horizontal privilege escalation permits accessing peer user data",
            "Insecure direct object reference (IDOR) in invoice document download",
            # Data Exposure (5 samples)
            "Information disclosure vulnerability leaks sensitive environmental credentials",
            "Unintended disclosure of authorization headers in HTTP redirect request",
            "Sensitive data logging writes plain text tokens to system logs",
            "Side channel timing attack reveals cryptographic key bits",
            "Directory traversal vulnerability reveals system configuration files",
            # Denial of Service (5 samples)
            "Regular Expression Denial of Service (ReDoS) leads to high CPU utilization",
            "Unbounded memory allocation causes out-of-memory crash (DoS)",
            "Infinite loop in packet processing causes server hang",
            "Algorithmic complexity attack degrades application throughput",
            "XML Entity Expansion (Billion Laughs attack) causes server resource exhaustion",
            # Memory Safety (5 samples)
            "Buffer overflow in C extension leads to memory corruption crash",
            "Use after free memory safety defect in binary parser",
            "Heap overflow in memory allocation routine",
            "Out of bounds write in image decompression library",
            "Double free vulnerability causes process crash and code execution",
            # Other (5 samples)
            "General configuration issue causes improper CORS policy header return",
            "Outdated dependency version lacks modern cryptographic default settings",
            "Incorrect HTTP response status code generated on error",
            "Deprecation warning issued during startup procedure",
            "Unused utility function exposed in internal package scope"
        ]

        labels = [
            "RCE", "RCE", "RCE", "RCE", "RCE",
            "Injection", "Injection", "Injection", "Injection", "Injection",
            "Authentication", "Authentication", "Authentication", "Authentication", "Authentication",
            "Authorization", "Authorization", "Authorization", "Authorization", "Authorization",
            "Data Exposure", "Data Exposure", "Data Exposure", "Data Exposure", "Data Exposure",
            "Denial of Service", "Denial of Service", "Denial of Service", "Denial of Service", "Denial of Service",
            "Memory Safety", "Memory Safety", "Memory Safety", "Memory Safety", "Memory Safety",
            "Other", "Other", "Other", "Other", "Other"
        ]

        return texts, labels

    def train(self):
        texts, labels = self._get_dataset()
        # 80/20 Holdout Train/Test Split
        text_train, text_test, y_train, y_test = train_test_split(
            texts, labels, test_size=0.2, random_state=42, stratify=labels
        )
        X_train = self.vectorizer.fit_transform(text_train)
        X_test = self.vectorizer.transform(text_test)

        self.classifier.fit(X_train, y_train)
        self.svm_classifier.fit(X_train, y_train)

        # Compute metrics on unseen holdout test set
        preds = self.classifier.predict(X_test)
        svm_preds = self.svm_classifier.predict(X_test)
        self.evaluation_metrics = {
            "logistic_regression": {
                "test_accuracy": round(float(accuracy_score(y_test, preds)), 4),
                "test_precision_macro": round(float(precision_score(y_test, preds, average="macro", zero_division=0)), 4),
                "test_recall_macro": round(float(recall_score(y_test, preds, average="macro", zero_division=0)), 4),
                "test_f1_macro": round(float(f1_score(y_test, preds, average="macro", zero_division=0)), 4),
                "confusion_matrix": confusion_matrix(y_test, preds, labels=self.CATEGORIES).tolist(),
                "class_order": self.CATEGORIES,
            },
            "linear_svm": {
                "test_accuracy": round(float(accuracy_score(y_test, svm_preds)), 4),
                "test_precision_macro": round(float(precision_score(y_test, svm_preds, average="macro", zero_division=0)), 4),
                "test_recall_macro": round(float(recall_score(y_test, svm_preds, average="macro", zero_division=0)), 4),
                "test_f1_macro": round(float(f1_score(y_test, svm_preds, average="macro", zero_division=0)), 4),
                "confusion_matrix": confusion_matrix(y_test, svm_preds, labels=self.CATEGORIES).tolist(),
                "class_order": self.CATEGORIES,
            },
            "vocabulary_size": len(self.vectorizer.vocabulary_),
            "categories_evaluated": self.CATEGORIES,
            # Keep this metric available for clients built against the original
            # response while exposing model-by-model results above.
            "test_f1_score": round(float(f1_score(y_test, preds, average="macro", zero_division=0)), 4),
            "evaluation_dataset": "40 hand-authored synthetic examples (5/category); metrics are not production validation"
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
