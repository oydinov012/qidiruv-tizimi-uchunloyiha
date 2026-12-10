"""
Cross-encoder reranker (standart: BAAI/bge-reranker-v2-m3).

Embedding modeli so'rov va matnni ALOHIDA vektorga aylantiradi, keyin ularni
solishtiradi — bu tez, lekin taxminiy. Cross-encoder esa so'rov va matnni
BIRGA o'qiydi va "bu matn so'rovga javob bo'ladimi?" degan savolga bitta
son (logit) qaytaradi. Bu ancha aniq, lekin sekin, shuning uchun faqat
oldingi bosqichdan o'tgan 30 ta nomzodga qo'llanadi.

O'xshashlik foizi = sigmoid(logit) * 100:
  logit 0 -> 50%, logit +4 -> 98%, logit -4 -> 2%.
"""
import logging
import threading

import numpy as np
from django.conf import settings

from . import models_state

logger = logging.getLogger(__name__)

_tokenizer = None
_model = None
_lock = threading.Lock()


def _load():
    """Tokenizer va modelni bir marta yuklaydi."""
    global _tokenizer, _model
    if _model is not None:
        return _tokenizer, _model
    with _lock:
        if _model is None:
            from transformers import AutoModelForSequenceClassification, AutoTokenizer

            name = settings.RERANKER_MODEL
            device = models_state.get_device()
            models_state.set_state("reranker", "loading", name)
            logger.info("Reranker yuklanmoqda: %s (%s)", name, device)
            try:
                tokenizer = AutoTokenizer.from_pretrained(name)
                model = AutoModelForSequenceClassification.from_pretrained(name)
                model.to(device).eval()  # eval(): dropout o'chadi, natija barqaror bo'ladi
            except Exception as exc:
                models_state.set_state("reranker", "error", str(exc))
                raise
            _tokenizer, _model = tokenizer, model
            models_state.set_state("reranker", "ready", name)
            logger.info("Reranker tayyor.")
    return _tokenizer, _model


def get_model():
    return _load()


def sigmoid(x: np.ndarray) -> np.ndarray:
    """Istalgan sonni 0..1 oralig'iga o'tkazadi."""
    return 1.0 / (1.0 + np.exp(-x))


def score(query: str, passages: list[str]) -> np.ndarray:
    """Har bir (so'rov, matn) jufti uchun xom logit qaytaradi."""
    import torch

    tokenizer, model = _load()
    logits = []
    batch = settings.RERANK_BATCH_SIZE
    with torch.inference_mode():
        for i in range(0, len(passages), batch):
            pairs = [[query, p] for p in passages[i : i + batch]]
            inputs = tokenizer(
                pairs,
                padding=True,
                truncation=True,
                max_length=settings.MAX_SEQ_LENGTH,
                return_tensors="pt",
            ).to(model.device)
            out = model(**inputs).logits.view(-1).float()
            logits.append(out.cpu().numpy())
    return np.concatenate(logits) if logits else np.zeros(0, dtype=np.float32)
