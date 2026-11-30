from pathlib import Path

import joblib
import pandas as pd
from sklearn.base import clone
from sklearn.model_selection import GridSearchCV, StratifiedKFold, train_test_split
from sklearn.tree import DecisionTreeClassifier
from sklearn.metrics import accuracy_score, classification_report, f1_score


ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "data.csv"
MODEL_PATH = ROOT / "motor_status_tree.joblib"
FEATURE_COLUMNS = (
    "vib_rms",
    "vib_mean",
    "vib_std",
    "current_rms",
    "current_mean",
    "current_std",
    "temp_C",
)
TARGET_COLUMN = "status"
RANDOM_STATE = 42


def main():
    data = pd.read_csv(DATA_PATH)
    required_columns = set(FEATURE_COLUMNS) | {TARGET_COLUMN}
    missing_columns = required_columns - set(data.columns)
    if missing_columns:
        raise ValueError(f"Missing required columns: {sorted(missing_columns)}")
    if data[list(FEATURE_COLUMNS) + [TARGET_COLUMN]].isna().any().any():
        raise ValueError("Training data contains missing feature or target values.")

    features = data[list(FEATURE_COLUMNS)]
    labels = data[TARGET_COLUMN]
    if labels.value_counts().min() < 5:
        raise ValueError("Each status class needs at least five rows for 5-fold CV.")

    x_train, x_test, y_train, y_test = train_test_split(
        features,
        labels,
        test_size=0.2,
        random_state=RANDOM_STATE,
        stratify=labels,
    )
    cross_validation = StratifiedKFold(
        n_splits=5,
        shuffle=True,
        random_state=RANDOM_STATE,
    )
    search = GridSearchCV(
        DecisionTreeClassifier(
            class_weight="balanced",
            random_state=RANDOM_STATE,
        ),
        param_grid={
            "max_depth": [2, 3, 4, 5, 6, 8, None],
            "min_samples_leaf": [1, 2, 4, 8],
        },
        scoring="f1_macro",
        cv=cross_validation,
        n_jobs=-1,
    )
    search.fit(x_train, y_train)

    predictions = search.predict(x_test)
    accuracy = accuracy_score(y_test, predictions)
    macro_f1 = f1_score(y_test, predictions, average="macro")
    print(f"Best parameters: {search.best_params_}")
    print(f"Cross-validation macro-F1: {search.best_score_:.4f}")
    print(f"Holdout accuracy: {accuracy:.4f}")
    print(f"Holdout macro-F1: {macro_f1:.4f}")
    print(classification_report(y_test, predictions, zero_division=0))

    model = clone(search.best_estimator_)
    model.fit(features, labels)
    joblib.dump(
        {
            "model": model,
            "features": list(FEATURE_COLUMNS),
            "target": TARGET_COLUMN,
        },
        MODEL_PATH,
    )
    print(f"Saved model to {MODEL_PATH}")


if __name__ == "__main__":
    main()
