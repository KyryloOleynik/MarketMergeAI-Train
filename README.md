<div align="center">

# MarketMerge ML

Extract product names from listing titles and estimate clothing prices from structured attributes.

[![Multilingual NER · spaCy](https://img.shields.io/badge/Multilingual%20NER-spaCy-345BB5)](train_ner.py#L8-L52) [![Price regression · CatBoost](https://img.shields.io/badge/Price%20regression-CatBoost-7547AD)](final%20dataset/training%20CatBoost/CatBoostModel.py#L17-L36) [![Training · GPU](https://img.shields.io/badge/Training-GPU-087A72)](#training)

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white) ![pandas](https://img.shields.io/badge/pandas-414291?logo=pandas&logoColor=white) ![scikit-learn](https://img.shields.io/badge/scikit--learn-C16810?logo=scikitlearn&logoColor=white)

[Run the model](#try-the-entity-recognizer) · [Training](#training) · [Evaluation](#evaluation) · [Desktop app](https://github.com/RODIONOLIINYK/MarketMergeReleases)

</div>

---

I built two models for [MarketMerge](https://github.com/RODIONOLIINYK/MarketMergeReleases). A multilingual spaCy pipeline finds product names in noisy listing titles. CatBoost uses those names alongside brand, condition, category and size features to estimate asking prices.

| Component | Training setup | Artifact |
|:---|:---|:---|
| Named entity recognition | **58,602 titles**, 26,351 annotated spans and one custom `MODEL` label | [Exported spaCy pipeline](fashion_model/) |
| Price regression | GPU training, depth 8, up to 2,500 boosting iterations and early stopping | [CatBoost training script](final%20dataset/training%20CatBoost/CatBoostModel.py) |

## Try the entity recognizer

From the repository root, use Python 3.12 in a virtual environment. The saved model runs locally without access to the original marketplace feeds.

```sh
python -m pip install spacy==3.8.7 click==8.1.8 typer==0.15.4
```

```python
import spacy

nlp = spacy.load("fashion_model")
titles = [
    "Nike Air Max 90 white running shoes",
    "adidas Originals Gazelle sneakers",
    "New Balance 990v5 grey sneakers",
]
for doc in nlp.pipe(titles):
    print([(entity.text, entity.label_) for entity in doc.ents])
```

```text
[('Air Max 90', 'MODEL')]
[('Gazelle', 'MODEL')]
[('990v5', 'MODEL')]
```

These are examples from the saved model. They illustrate the output format and do not measure accuracy.

## Training

I normalized [sizes](final%20dataset/sourses/converting_sizes_to_en.py) and [product categories](final%20dataset/sourses/normalizing_types.py) before modeling. The [NER trainer](train_ner.py) starts with a blank multilingual spaCy pipeline and updates it over 25 epochs with dropout of 0.15.

The [regressor](final%20dataset/training%20CatBoost/CatBoostModel.py) uses `price` as the target and treats `condition`, `type`, `model`, `brand` and `brand2` as categorical features. It reports RMSE and R², prints feature importance and saves `MarketMergeAI.cbm`. The full CSV is external. To retrain, update the local path and configure a compatible CatBoost device.

## Evaluation

- **Entity extraction.** The [validation file](NER_learn_dataset/first_learn/validate/dataset_validate.py) contains 208 titles. Of these, 123 also occur verbatim in the [training file](NER_learn_dataset/first_learn/dataset.py). I treat that file as a development check. Estimating generalization requires a separate, deduplicated sample with consistent span labels.
- **Price estimation.** The 10% validation partition also controls early stopping. A final evaluation should keep duplicate listings together and reserve a separate test period.
