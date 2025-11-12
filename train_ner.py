import spacy, random
from spacy.training.example import Example
from spacy.util import minibatch, compounding
from spacy.scorer import Scorer

labels = ['MODEL']

nlp = spacy.blank("xx")

from NER_learn_dataset.first_learn.dataset import dataset
from NER_learn_dataset.first_learn.validate.dataset_validate import dataset_validate

def test_model(train_data, nlp):
    examples = []
    for text, ann in train_data:
        doc = nlp.make_doc(text)
        if isinstance(ann, list):
            ann = {"entities": ann}
        examples.append(Example.from_dict(doc, ann))
    
    scorer = Scorer()
    scores = scorer.score(examples)

    print("Precision:", scores["ents_p"])
    print("Recall:", scores["ents_r"])
    print("F1:", scores["ents_f"])

def train_model(dataset):
    ner = nlp.add_pipe('ner')
    train_data = dataset
    for label in labels:
        ner.add_label(label)
    pre_tokenized = [(nlp.make_doc(text), ann) for text, ann in train_data]
    optimizer = nlp.begin_training()
    for epoch in range(25):
        random.shuffle(pre_tokenized)
        losses = {}
        batches = minibatch(pre_tokenized, size=compounding(4.0, 32.0, 1.01))
        for batch in batches:
            try:
                examples = []
                for doc, ann in batch:
                    try:
                        example = Example.from_dict(doc, ann)
                        examples.append(example)
                    except Exception as e:
                        continue
            except Exception as e:
                print(f'Проблема в {[[doc, ann] for doc, ann in batch]}. Error: {e}')
            nlp.update(examples, drop=0.15, losses=losses)
        print(f"Epoch {epoch+1} - Losses: {losses}")
    nlp.to_disk('fashion_model')

    test_model(dataset_validate, nlp)

# Дотренировка модели потому что не доволен результатом (первая)

# from NER_learn_dataset.second_learn.dataset import dataset
# from NER_learn_dataset.second_learn.validate.dataset_validate import dataset_validate

# def train_model(example_text):
#     nlp = spacy.load('fashion_model')

#     if "ner" not in nlp.pipe_names:
#         ner = nlp.add_pipe("ner")
#     else:
#         ner = nlp.get_pipe("ner")

#     for label in labels:
#         ner.add_label(label)

#     other_pipes = [name for name in nlp.pipe_names if name != 'ner']
#     with nlp.select_pipes(disable=other_pipes):
#         pre_tokenized = [(nlp.make_doc(text), ann) for text, ann in example_text]
#         optimizer = nlp.resume_training()
#         for epoch in range(20):
#             random.shuffle(pre_tokenized)
#             losses = {}
#             batches = minibatch(pre_tokenized, size=compounding(4.0, 32.0, 1.01))
#             for batch in batches:
#                 examples = [Example.from_dict(doc, ann) for doc, ann in batch]
#                 nlp.update(examples, drop=0.15, losses=losses)
#             print(f"Epoch {epoch+1} - Losses: {losses}")
#     nlp.to_disk('fashion_model')

#     test_model(dataset_validate, nlp)

if __name__ == "__main__":

    train_model(dataset)

    # cur_nlp = spacy.load('fashion_model')
    # test_model(dataset_validate, cur_nlp)
