"""Documento de bloco gravado antes da D-698 (28/11/2026): a peça tinha `centro`/`zona` (estribo do fendilhamento,
D-666) e a `Peca` atual não tem mais esses campos. Oráculo: das 3 peças gravadas, a do fendilhamento (centro ≠ None)
sai e as outras 2 voltam iguais, com os campos extras ignorados (antes: TypeError «unexpected keyword 'centro'»)."""
from estructo.colisao.colocacao import pecas_de_documento_antigo


def test_campos_removidos_e_fendilhamento_ignorados():
    gravadas = [
        {"familia": "inferior x", "bitola": 12.5, "quantidade": 6, "espacamento_cm": 10, "trechos": [30, 180, 30],
         "marca": 1, "centro": None, "zona": None},
        {"familia": "pele", "bitola": 8.0, "quantidade": 3, "espacamento_cm": None, "trechos": [150, 150],
         "marca": 2, "centro": None, "zona": None},
        {"familia": "estribo", "bitola": 6.3, "quantidade": 4, "espacamento_cm": 10, "trechos": [40, 40],
         "marca": 3, "centro": [1.0, 2.0], "zona": 0.3},
    ]
    pecas = pecas_de_documento_antigo(gravadas)
    assert [p.marca for p in pecas] == [1, 2]
    assert pecas[0].trechos == (30, 180, 30) and pecas[1].familia == "pele"
