"""D-2055 (VI.10f4, 12/12/2026): o REDMOL e o LEPMOL que a grelha do TQS usou vêm do GREFOR.LST das plantas, não do
CRITGRE.DAT. No Modelo VI o TQS troca os da grelha (CRITGRE 4 e 1) pelos da ligação viga–pilar do pórtico (CRITPOR 1 e
3 na OBRA-7); conferido em 9 pacotes de obras reais (3 em Modelo VI, 6 em Modelo IV, onde o GREFOR repete o CRITGRE).

Oráculo: as linhas abaixo são as do GREFOR.LST do TQS V26 (forma: descrição, pontos, valor e a etiqueta entre
parênteses), copiadas de uma planta da OBRA-7; o valor lido tem de ser o da etiqueta."""
from __future__ import annotations

from estructo.tqs.criterios_pasta import ler_criterios_modelo
from test_c3_ligacao_viga_pilar import CRITGRE, _grava


def _grefor(redmol, lepmol):
    return ("Redutor de mola XY para pilares elásticos .......           %.2f         ( REDMOL)\r\n"
            "Redutor de mola Z para pilares elásticos ........           1.00         ( REDMOZ)\r\n"
            "Multip. da largura equiv de pilares elásticos ...           %.2f         ( LEPMOL)\r\n" % (redmol, lepmol))


def test_grefor_vale_sobre_o_critgre(tmp_path):
    _grava(tmp_path, "CRITGRE.DAT", CRITGRE)
    _grava(tmp_path, "08-TIPO-03/GREFOR.LST", _grefor(1.0, 3.0))
    _grava(tmp_path, "09-COBERTURA/GREFOR.LST", _grefor(1.0, 3.0))
    r = ler_criterios_modelo(tmp_path)
    assert r.avisos == []
    assert r.valores["grelha_redmol"] == (1.0, "08-TIPO-03/GREFOR.LST")
    assert r.valores["grelha_lepmol"] == (3.0, "08-TIPO-03/GREFOR.LST")


def test_sem_grefor_fica_o_critgre(tmp_path):
    _grava(tmp_path, "CRITGRE.DAT", CRITGRE)
    (tmp_path / "08-TIPO-03").mkdir()
    r = ler_criterios_modelo(tmp_path)
    assert r.valores["grelha_redmol"] == (4.0, "CRITGRE.DAT")
    assert r.valores["grelha_lepmol"] == (1.0, "CRITGRE.DAT")


def test_plantas_divergentes_fica_o_mais_frequente_com_aviso(tmp_path):
    _grava(tmp_path, "A/GREFOR.LST", _grefor(1.0, 3.0))
    _grava(tmp_path, "B/GREFOR.LST", _grefor(1.0, 3.0))
    _grava(tmp_path, "C/GREFOR.LST", _grefor(4.0, 3.0))
    r = ler_criterios_modelo(tmp_path)
    assert r.valores["grelha_redmol"][0] == 1.0
    assert len([a for a in r.avisos if "REDMOL" in a]) == 1
    assert not [a for a in r.avisos if "LEPMOL" in a]
