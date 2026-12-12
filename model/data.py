"""Load and clean the SMS phishing dataset (Mishra & Soni, 2022)."""

from pathlib import Path

import pandas as pd

DEFAULT_PATH = Path("data/raw/Dataset_5971.csv")

LABEL_MAP = {
    "ham": "legitimate",
    "spam": "suspicious",
    "smishing": "suspicious",
}


def _find_column(columns, name):
    """Return the column whose name matches `name`, ignoring case and spaces."""
    for column in columns:
        if str(column).strip().lower() == name:
            return column
    raise KeyError(f"Column '{name}' not found. Available columns: {list(columns)}")


def load_dataset(path=DEFAULT_PATH):
    """Read the CSV and return a DataFrame with columns "text" and "label".

    Labels are mapped case-insensitively: spam and smishing become
    "suspicious", ham becomes "legitimate". Rows with empty text and
    exact duplicate texts are dropped.
    """
    try:
        df = pd.read_csv(path)
    except UnicodeDecodeError:
        df = pd.read_csv(path, encoding="latin-1")

    text_col = _find_column(df.columns, "text")
    label_col = _find_column(df.columns, "label")
    df = df[[text_col, label_col]].rename(columns={text_col: "text", label_col: "label"})

    raw_labels = df["label"].astype(str).str.strip().str.lower()
    unknown = sorted(set(raw_labels) - set(LABEL_MAP))
    if unknown:
        raise ValueError(f"Unknown labels in dataset: {unknown}")
    df["label"] = raw_labels.map(LABEL_MAP)

    df["text"] = df["text"].fillna("").astype(str).str.strip()
    df = df[df["text"] != ""]
    df = df.drop_duplicates(subset="text")

    return df.reset_index(drop=True)


if __name__ == "__main__":
    data = load_dataset()
    counts = data["label"].value_counts()
    percentages = data["label"].value_counts(normalize=True) * 100

    print(f"Rows: {len(data)}")
    print("Class distribution:")
    for label, count in counts.items():
        print(f"  {label:<11} {count:>5}  ({percentages[label]:.1f}%)")
