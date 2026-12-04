from pathlib import Path

from src.infrastructure.adapters.placsp_cache import limpiar_cache_persistente


class CacheConfig:
    def obtener_cache_persistente(self) -> str:
        return "data/cache"


def test_limpia_cache_relativa_a_la_raiz_del_proyecto(tmp_path):
    cache_dir = tmp_path / "data" / "cache"
    cache_dir.mkdir(parents=True)
    (cache_dir / "feed.atom").write_text("<feed />", encoding="utf-8")

    resolved_path, removed = limpiar_cache_persistente(CacheConfig(), tmp_path)

    assert resolved_path == cache_dir
    assert removed
    assert not cache_dir.exists()


def test_informa_cuando_no_hay_cache_que_limpiar(tmp_path):
    resolved_path, removed = limpiar_cache_persistente(CacheConfig(), tmp_path)

    assert resolved_path == Path(tmp_path) / "data" / "cache"
    assert not removed
