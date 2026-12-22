"""T.10f (OBRA-1, FUNDAC): nomes e grupos dos blocos do TQS na importação. Nada do TQS no repositório: pasta e DWG
sintéticos com o formato lido nos arquivos reais.

- O LDF da fôrma traz a fundação «P8020» com o título «0003»; o NOMBLOF.DAT dá o número 20 ao bloco
  «B20/B21/B25/B26» (o da prancha). O bloco é achado pelo número e fica com o nome da FUNDAC.
- D-1019: «B4=B13 (X2)» na tabela da FUNDAC → o B13 recebe o desenho do B4 (o B13 tem o seu, diferente).
"""
from __future__ import annotations

from types import SimpleNamespace

from test_tqs_dwg_ferros import _dwg, _ferro

from estructo.tqs.armadura_blocos import nomes_por_numero
from estructo.tqs.edificio_pasta import armaduras_dos_blocos


def _fundac(tmp_path):
    f = tmp_path / "FUNDAC"
    f.mkdir()
    (f / "NOMBLOF.DAT").write_text("        1.00000\n   3\n    4\nB4\n   13\nB13\n   20\nB20/B21/B25/B26\n",
                                   encoding="cp1252")
    (f / "0001B004.DWG").write_bytes(_dwg([_ferro(1, 2, 5, 1, 5.0, secao=(70.0, 70.0))], b""))
    (f / "0001B013.DWG").write_bytes(_dwg([_ferro(1, 2, 4, 1, 5.0, secao=(70.0, 70.0))], b""))
    (f / "0001B020.DWG").write_bytes(_dwg([_ferro(1, 2, 3, 1, 6.3, secao=(70.0, 70.0))], b""))
    (f / "004-X_TB.LST").write_text(" ELEM    AÇO   POS     BIT   QUANT                  COMPRIMENTO\n"
                                    " B4=B13   (X2)\n"
                                    "         60B    1        5     10              274             2740\n",
                                    encoding="cp1252")
    return f


def test_nomes_por_numero(tmp_path):
    assert nomes_por_numero(_fundac(tmp_path)) == {4: "B4", 13: "B13", 20: "B20/B21/B25/B26"}


def test_bloco_pelo_numero_e_grupo_pelo_primeiro(tmp_path):
    _fundac(tmp_path)
    blocos = [SimpleNamespace(nome=n, armadura_tqs={}) for n in ("B4", "B13", "0003")]
    edificio = SimpleNamespace(pavimentos=[SimpleNamespace(blocos=blocos)])
    avisos = armaduras_dos_blocos(SimpleNamespace(pasta=tmp_path), edificio, {"0003": 20})
    b4, b13, b20 = blocos
    assert b20.nome == "B20/B21/B25/B26" and b20.armadura_tqs["ferros"][0]["phi"] == 6.3
    assert b4.armadura_tqs["ferros"][0]["qtd"] == 5
    assert b13.armadura_tqs["ferros"][0]["qtd"] == 5 and b13.armadura_tqs["arquivo"] == "0001B004.DWG"
    assert any("igual ao B4" in a and "D-1019" in a for a in avisos)
    assert any("0003" in a and "B20/B21/B25/B26" in a for a in avisos)
