# MarketMerge training pipeline

Marketplace listings describe the same item in different ways. This project converts titles and seller-entered attributes into structured features for the [MarketMerge desktop app](https://github.com/RODIONOLIINYK/MarketMergeReleases).

## Two modeling tasks

| Task | Inputs and output | Evaluation |
|---|---|---|
| [Product extraction](train_ner.py) | A multilingual spaCy pipeline identifies `MODEL` spans in listing titles. | Entity precision, recall and F1 |
| [Price estimation](final%20dataset/training%20CatBoost/CatBoostModel.py) | A CatBoost regressor predicts the numeric `price` using features including condition, type, model and brand. | RMSE and R² |

## Read the pipeline

1. Inspect the [size mapping](final%20dataset/sourses/converting_sizes_to_en.py) and [category normalization](final%20dataset/sourses/normalizing_types.py) to see how different marketplace conventions are reconciled.
2. Compare the [training annotations](NER_learn_dataset/first_learn/dataset.py) with the [validation examples](NER_learn_dataset/first_learn/validate/dataset_validate.py). The [spaCy model metadata](fashion_model/meta.json) describes the exported pipeline.
3. Follow the [price training script](final%20dataset/training%20CatBoost/CatBoostModel.py) from the CSV split through feature importance and export to `MarketMergeAI.cbm`.

## Reproduction limits

The full listing CSV is external. The price script uses a local Windows path and GPU training. To adapt it, point `pd.read_csv` at your prepared CSV, supply the target and categorical fields above (including `brand2`), and select a compatible CatBoost device. Use an isolated environment and your own authorized data.

The script uses a seeded 90/10 random split and monitors the 10% partition for early stopping. Its scores are validation estimates. For a final benchmark, reserve a separate test set and keep duplicates of each listing in the same split.
