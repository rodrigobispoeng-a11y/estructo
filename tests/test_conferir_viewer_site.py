"""G14V.9 (08/12/2026): a ferramenta de conferência do viewer no site não roda sem a senha do computador."""
from tools import conferir_viewer_site as cv


def test_sem_senha_para_antes_de_abrir_o_projeto(tmp_path, monkeypatch):
    from estructo.bim.viewer import publicar as pub
    monkeypatch.delenv(pub.VARIAVEL_TOKEN, raising=False)
    r = cv.conferir(str(tmp_path / "nao-existe.estr"), str(tmp_path / "saida"))
    assert pub.VARIAVEL_TOKEN in r["erro"] and r["etapas"] == {}


def test_baixar_le_o_corpo_e_os_cabecalhos():
    class _R:
        headers = {"X-Robots-Tag": "noindex, nofollow"}

        def read(self):
            return b"<!doctype html>"

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    corpo, cab = cv.baixar("https://site/v/abc", lambda pedido, timeout: _R())
    assert corpo == b"<!doctype html>" and cab["x-robots-tag"].startswith("noindex")
