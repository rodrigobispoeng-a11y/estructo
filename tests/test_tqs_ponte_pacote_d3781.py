"""D-3781: a ponte usa o pacote `TQS` da instalação quando o deste Python é de outra versão.

Conferência no TQS (26/12/2026): com o pacote trocado, a EST-OP-LAJES, que passava em 21/12, parava no FXEXTME da planta
treliçada (HN 0 e nomes do enchimento ilegíveis no LDF); com o do tqs-*.whl da instalação, passou.
"""
import sys
import zipfile

import pytest

from tools.tqs_ponte import montar_no_tqs as mt

NOVO, VELHO = b"VERSAO = 3\n", b"VERSAO = 2\n"


@pytest.fixture
def instalacao(tmp_path, monkeypatch):
    raiz = tmp_path / "TQSW"
    (raiz / "EXEC" / "Python").mkdir(parents=True)
    with zipfile.ZipFile(raiz / "EXEC" / "Python" / "tqs-3.0.23-py3-none-any.whl", "w") as z:
        z.writestr("TQS/__init__.py", b"")
        z.writestr("TQS/TQSModel.py", NOVO)
        z.writestr("tqs-3.0.23.dist-info/METADATA", b"Version: 3.0.23")
    monkeypatch.setattr(sys, "path", [str(tmp_path / "site"), *sys.path])
    monkeypatch.delitem(sys.modules, "TQS", raising=False)
    return raiz


def _instalar(tmp_path, conteudo):
    pasta = tmp_path / "site" / "TQS"
    pasta.mkdir(parents=True)
    (pasta / "__init__.py").write_bytes(b"")
    (pasta / "TQSModel.py").write_bytes(conteudo)


def test_pacote_igual_ao_da_instalacao_fica(tmp_path, instalacao):
    _instalar(tmp_path, NOVO)
    assert mt.usar_pacote_da_instalacao(instalacao, tmp_path / "copia") is None
    assert not (tmp_path / "copia").exists()


@pytest.mark.parametrize("instalado", [VELHO, None])
def test_pacote_diferente_ou_ausente_vem_do_whl(tmp_path, instalacao, instalado):
    if instalado is not None:
        _instalar(tmp_path, instalado)
    pasta = mt.usar_pacote_da_instalacao(instalacao, tmp_path / "copia")
    assert sys.path[0] == str(pasta) and (pasta / "TQS" / "TQSModel.py").read_bytes() == NOVO
    if instalado is not None:                      # o pacote do usuário não muda
        assert (tmp_path / "site" / "TQS" / "TQSModel.py").read_bytes() == VELHO


def test_sem_tqs_na_maquina(tmp_path):
    assert mt.usar_pacote_da_instalacao(tmp_path / "nada") is None
