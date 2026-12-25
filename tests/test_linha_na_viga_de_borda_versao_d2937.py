"""D-2937 (VI.11f6): a linha da nervurada dentro da viga de borda segue a versão do TQS que calculou a obra.

Medido no FOR<n>M.GRE: V22.13.2 (OBRA-7) sem a linha, V26.8.42 (OBRA-8) com ela, mesmo CRITGRE.DAT. V23 a V25 não medidos:
nada se lê e vale o padrão do Estructo (o do V26).
"""
import pytest

from estructo.criterios import POR_CHAVE
from estructo.tqs.criterios_pasta import ler_criterios_modelo

CHAVE = "grelha_nervurada_linha_na_viga_de_borda"


@pytest.mark.parametrize("cabecalho, valor", [("TQS Pórtico V22.13.2", 0.0), ("TQS Pórtico V24.2.1", None),
                                              ("TQS Pórtico V26.8.42", None), ("", None)])
def test_le_a_versao_do_cabecalho(tmp_path, cabecalho, valor):
    (tmp_path / "ESPACIAL").mkdir()
    (tmp_path / "ESPACIAL" / "PORFOR.LST").write_text(cabecalho + "\n", encoding="latin-1")
    lido = ler_criterios_modelo(tmp_path).valores.get(CHAVE)
    assert lido == (None if valor is None else (valor, "ESPACIAL/PORFOR.LST"))


def test_sem_o_arquivo_fica_o_padrao(tmp_path):
    assert CHAVE not in ler_criterios_modelo(tmp_path).valores
    assert POR_CHAVE[CHAVE].padrao == 1.0
