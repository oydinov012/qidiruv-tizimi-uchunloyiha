"""
Neyron modellarning holati (yuklanmoqda / tayyor / xato).

Modellar birinchi marta internetdan yuklab olinadi (bge-m3 ~2,3 GB,
reranker ~2,3 GB). Bu bir necha daqiqa davom etadi, shuning uchun
interfeys foydalanuvchiga "modellar yuklanmoqda" deb ko'rsatib turadi.
"""
import threading

_lock = threading.Lock()
_state: dict[str, dict] = {}


def set_state(name: str, status: str, detail: str = "") -> None:
    """status: 'loading' | 'ready' | 'error'."""
    with _lock:
        _state[name] = {"status": status, "detail": detail}


def get_state() -> dict[str, dict]:
    with _lock:
        return {k: dict(v) for k, v in _state.items()}


def is_loading() -> bool:
    return any(v["status"] == "loading" for v in get_state().values())


def get_device() -> str:
    """GPU (CUDA) bo'lsa uni, aks holda CPU'ni tanlaydi."""
    import torch

    return "cuda" if torch.cuda.is_available() else "cpu"
