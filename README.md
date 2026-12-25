# devdocs-assistant

> Personal learning project.

## Feature engineering notebook

[`notebooks/features.ipynb`](notebooks/features.ipynb) explores the Titanic dataset (OpenML) with scikit-learn and logs every experiment to MLflow.

- **Leakage:** `boat` and `body` are dropped: they are only known after the disaster.
- **New features:** `title` (from `name`), `name_length`, `has_cabin`, `family_size`.
- **Preprocessing:** one `ColumnTransformer` inside a `Pipeline`: median imputation with missing indicators and scaling for numbers, most-frequent imputation and one-hot encoding for categories. It is fitted on the training split only.
- **Split:** stratified 80/20, `random_state=42`. All runs use the same test set.

| Run | Accuracy | ROC AUC |
|---|---|---|
| Baseline (always "did not survive") | 0.618 | 0.500 |
| LogisticRegression + `StandardScaler` | **0.832** | **0.884** |
| LogisticRegression + `RobustScaler` | **0.832** | **0.884** |
| LogisticRegression + `TargetEncoder` for `title` | 0.809 | 0.875 |
| RandomForest, no scaling | 0.813 | 0.863 |
| LogisticRegression + TF-IDF on `name` | **0.832** | 0.880 |

Findings:

- **Scaler:** the choice made no difference for logistic regression on this data.
- **Target encoding:** it loses information on a feature with only 5 categories, where one-hot keeps a separate weight for each.
- **RandomForest with default settings:** it overfits a small, mostly linear dataset.
- **TF-IDF on names:** it adds nothing. The useful part, the title, is already a feature. The remaining words are surnames, which the model can only memorise.

![MLflow: comparing the five runs](docs/images/mlflow-compare.png)

To run the notebook and the MLflow UI:

```bash
uv run --group ml jupyter lab
uv run --group ml mlflow ui --backend-store-uri sqlite:///mlflow.db --port 5000
```
