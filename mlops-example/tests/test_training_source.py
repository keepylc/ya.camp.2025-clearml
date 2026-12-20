import ast
from pathlib import Path

TRAINING_PATH = Path(__file__).resolve().parents[1] / "3.tf_idf.py"
SOURCE = TRAINING_PATH.read_text()
TREE = ast.parse(SOURCE)


def qualified_name(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return ".".join(reversed(parts))


def find_call(name):
    for node in ast.walk(TREE):
        if isinstance(node, ast.Call) and qualified_name(node.func) == name:
            return node
    raise AssertionError(f"Call to {name} not found")


def keyword_value(call, name):
    for keyword in call.keywords:
        if keyword.arg == name:
            return ast.literal_eval(keyword.value)
    raise AssertionError(f"Keyword {name} not found in {qualified_name(call.func)}")


def test_task_init_uses_homework_identity_and_no_reuse():
    task_init = find_call("Task.init")

    assert keyword_value(task_init, "project_name") == "Amazon reviews demo"
    assert keyword_value(task_init, "task_name") == "TF-IDF Vectorize BernoulliNB"
    assert keyword_value(task_init, "output_uri") is True
    assert keyword_value(task_init, "reuse_last_task_id") is False


def test_task_is_enqueued_to_services():
    execute_remotely = find_call("task.execute_remotely")

    assert keyword_value(execute_remotely, "queue_name") == "services"
    assert keyword_value(execute_remotely, "clone") is False
    assert keyword_value(execute_remotely, "exit_process") is True


def test_lineage_dataset_is_not_created():
    assert "1.1.4" not in SOURCE
    assert "Dataset.create(" not in SOURCE
    assert '"dataset_version":' not in SOURCE


def test_train_and_test_are_read_from_their_own_dataset_copies():
    assert (
        'Path(train_dataset.get_local_copy()) / "processed_train.parquet"'
        in SOURCE
    )
    assert (
        'Path(test_dataset.get_local_copy()) / "processed_test.parquet"'
        in SOURCE
    )
    assert '"train_dataset_version": "1.1.2"' in SOURCE
    assert '"test_dataset_version": "1.1.3"' in SOURCE
    assert '"dataset_name": "Amazon reviews demo dataset"' in SOURCE


def test_accuracy_and_macro_f1_are_imported_and_logged():
    metrics_import = next(
        node
        for node in ast.walk(TREE)
        if isinstance(node, ast.ImportFrom) and node.module == "sklearn.metrics"
    )
    imported_names = {alias.name for alias in metrics_import.names}

    assert {"accuracy_score", "f1_score"} <= imported_names
    assert (
        'logger.report_scalar("Metrics", "accuracy", float(accuracy), iteration=0)'
        in SOURCE
    )
    assert (
        'logger.report_scalar("Metrics", "f1_macro", float(f1_macro), iteration=0)'
        in SOURCE
    )


def test_five_row_prediction_sample_is_reported_and_uploaded():
    assert 'test_df.select(["Review", "Polarity"]).head(5)' in SOURCE
    assert 'sample_predictions["Predicted"] = pred_y[:5]' in SOURCE
    assert '"Samples"' in SOURCE
    assert '"Predictions"' in SOURCE
    assert (
        'task.upload_artifact("sample_predictions", sample_predictions)' in SOURCE
    )


def test_task_is_marked_completed_at_end():
    assert SOURCE.rstrip().endswith("task.mark_completed()")