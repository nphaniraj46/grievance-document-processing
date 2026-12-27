"""Rebuild the small demo model in memory, without loading pickle files."""
import csv
import json
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline

from processing import clean

ROOT = Path(__file__).resolve().parent
SEED = 42


def dataset():
    with (ROOT / "data/grievances.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return [clean(r["text"]) for r in rows], [r["label"] for r in rows]


def fit(x, y):
    return make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2), stop_words="english", sublinear_tf=True),
        LogisticRegression(C=5, max_iter=1000, random_state=SEED),
    ).fit(x, y)


def evaluate():
    x, y = dataset()
    a, b, c, d = train_test_split(x, y, stratify=y, test_size=0.25, random_state=SEED)
    model = fit(a, c)
    predicted = model.predict(b)
    labels = model.classes_.tolist()
    return dict(seed=SEED, training=len(a), held_out=len(b), labels=labels,
                metrics=classification_report(d, predicted, output_dict=True, zero_division=0),
                confusion=confusion_matrix(d, predicted, labels=labels).tolist())


def classify(model, text):
    x = model[0].transform([clean(text)])
    if not x.nnz:
        return "Unclassified", 0.0
    scores = model[1].predict_proba(x)[0]
    return str(model.classes_[scores.argmax()]), float(scores.max())


if __name__ == "__main__":
    report = json.dumps(evaluate(), indent=2)
    (ROOT / "runtime").mkdir(exist_ok=True)
    (ROOT / "runtime/evaluation.json").write_text(report, encoding="utf-8")
    print(report)
