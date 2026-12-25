"""Обучение: DistilBERT учится по разметке находить в тексте отзыва жалобы 16 видов."""

import torch
from datasets import Dataset
from sklearn.metrics import f1_score
from transformers import AutoModelForSequenceClassification, AutoTokenizer, Trainer, TrainingArguments

from common import ASPECTS, MODEL, connect

BASE = "distilbert-base-uncased"


def f1(result):
    predicted = result.predictions > 0  # логит больше нуля — вероятность больше 0,5
    return {"f1_micro": f1_score(result.label_ids, predicted, average="micro", zero_division=0),
            "f1_macro": f1_score(result.label_ids, predicted, average="macro", zero_division=0)}


rows = connect().execute("""
    select distinct on (id) text, complaints
    from source join read_json('data/labels.jsonl', columns = {id: 'VARCHAR', complaints: 'VARCHAR[]'}) using (id)
    order by id""").fetchall()
tokenizer = AutoTokenizer.from_pretrained(BASE)
data = Dataset.from_dict({"text": [text for text, _ in rows],
                          "label": [[float(a in complaints) for a in ASPECTS] for _, complaints in rows]})
data = data.map(lambda batch: tokenizer(batch["text"], truncation=True, max_length=256), batched=True)
data = data.train_test_split(test_size=0.1, seed=42)
print(data)

model = AutoModelForSequenceClassification.from_pretrained(
    BASE, num_labels=len(ASPECTS), problem_type="multi_label_classification",
    id2label=dict(enumerate(a["ru"] for a in ASPECTS.values())))
settings = TrainingArguments("data/run", num_train_epochs=4, per_device_train_batch_size=32, learning_rate=5e-5,
                             bf16=torch.cuda.is_available(), save_strategy="no", report_to="none")
trainer = Trainer(model, settings, train_dataset=data["train"], eval_dataset=data["test"],
                  processing_class=tokenizer, compute_metrics=f1)
trainer.train()
print(trainer.evaluate())
trainer.save_model(MODEL)
