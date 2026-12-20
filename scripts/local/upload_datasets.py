"""Upload the first 100k Amazon Reviews rows as ClearML dataset versions."""
from pathlib import Path

import polars as pl
from clearml import Dataset

PROJECT_NAME = "Amazon reviews demo"
DATASET_NAME = "Amazon reviews demo dataset"
TOTAL_ROWS = 100_000
ROWS_PER_VERSION = 50_000


def main() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    data_dir = repo_root / "mlops-example" / "data"
    train_path = data_dir / "train.csv"
    raw_dir = data_dir / "raw"

    if not train_path.is_file():
        raise SystemExit(
            f"Dataset source not found: {train_path}\n"
            "Download the Amazon Reviews dataset and place train.csv in "
            "mlops-example/data/ before running this script."
        )

    frame = pl.read_csv(
        train_path,
        has_header=False,
        new_columns=["Polarity", "Title", "Review"],
        n_rows=TOTAL_ROWS,
    ).with_row_index()

    raw_dir.mkdir(parents=True, exist_ok=True)

    parent = None
    for version, offset in (
        ("1.0", 0),
        ("1.1", ROWS_PER_VERSION),
    ):
        batch = frame.slice(offset, ROWS_PER_VERSION)
        csv_path = raw_dir / f"batch_{offset // ROWS_PER_VERSION}.csv"
        batch.write_csv(csv_path)

        dataset = Dataset.create(
            dataset_name=DATASET_NAME,
            dataset_project=PROJECT_NAME,
            dataset_version=version,
            parent_datasets=[parent] if parent is not None else None,
            description="Amazon Reviews polarity data",
        )
        dataset.add_files(str(csv_path))
        dataset.get_logger().report_table(
            "Dataset Preview",
            "head",
            table_plot=batch.head(5).to_pandas(),
        )
        dataset.upload()
        dataset.finalize()
        print(f"Dataset version {version}: {dataset.id}")
        parent = dataset


if __name__ == "__main__":
    main()