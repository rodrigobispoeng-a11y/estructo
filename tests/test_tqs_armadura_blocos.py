"""T.5N3b — as posições do desenho do bloco do TQS viram a armação do bloco (`tqs.armadura_blocos`).

Dados sintéticos com os números do B1 do Mod-Padrão (2 estacas ø30 a 75 cm, bloco 135 × 60 × 50, c = 2,5 no desenho
do TQS; nenhum arquivo do TQS no repositório). Oráculo à mão:
- N1 estribo 4 ø6,3 c/12,5 de seção 135/60 → anel da pele (135 − 5) × (60 − 5) = 130 × 55;
- N2 5 ø12,5 reto 128,74 com dobras 32 para cima → tirante (32, 129, 32), C = 193 (o C=193 do TQS);
- N3 3 ø6,3 c/20 reto 128,63 com dobras 7 para baixo → superior (7, 129, 7), C = 143;
- N4 estribo 7 ø6,3 c/20 de seção 57/45 → estribo vertical (57 − 5) × (45 − 5) = 52 × 40;
- C dos fechados pela regra do Estructo (ganchos de 135°, mantida pelo Eng. Rodrigo em 24/11/2026, D-525).
"""
from __future__ import annotations

import pytest

from estructo.aplicacoes.sapata import gancho_estribo_cm
from estructo.fundacoes.blocos import arranjos as ar
from estructo.fundacoes.blocos.reacoes import ForaDoDominio
from estructo.tqs import armadura_blocos as tb


def _f(n, codigo, qtd, phi, reto=0.0, dobras=(0.0, 0.0), superior=False, b=None, h=None, esp=None):
    return {"n": n, "tipo": "", "codigo": codigo, "qtd": qtd, "mult": 1, "phi": phi, "reto": reto,
            "dobra_ini": dobras[0], "dobra_fim": dobras[1], "superior": superior, "b": b, "h": h,
            "cobrimento": 2.5, "esp": esp, "variaveis": [], "poligono": []}


DADOS = {"origem": "TQS", "arquivo": "0001B001.DWG", "avisos": [], "ferros": [
    _f(1, 2, 4, 6.3, b=135.0, h=60.0, esp=12.5), _f(2, 0, 5, 12.5, 128.74, (32.0, 32.0)),
    _f(3, 0, 3, 6.3, 128.63, (7.0, 7.0), superior=True, esp=20.0), _f(4, 2, 7, 6.3, b=57.0, h=45.0, esp=20.0)]}


def _contrato(n=2):
    arr = ar.CATALOGO[n][0]
    return ar.bloco_padrao(arr, 0.30, 0.50, 0.50, 0.20, fator=2.5, folga=0.15)


def test_bloco_de_2_estacas_nas_familias_do_estructo():
    arm, avisos = tb.armacao_importada(_contrato(), DADOS)
    por = {p.marca: p for p in arm.pecas}
    assert [(p.familia, p.marca) for p in arm.pecas] == [("anel pele", 1), ("faixa x", 2), ("superior x", 3),
                                                         ("estribo transversal", 4)]
    assert (por[1].trechos, por[1].quantidade, por[1].espacamento_cm) == ((130, 55), 4, 12.5)
    # 370 + 2 · 7,97 = 385,9 → 386 (ao cm, meio para cima)
    assert por[1].comprimento == round(2 * (130 + 55) + 2 * gancho_estribo_cm(6.3, "50A")) == 386
    assert (por[2].trechos, por[2].quantidade, por[2].comprimento_cm, por[2].bitola) == ((32, 129, 32), 5, 193, 12.5)
    assert (por[3].trechos, por[3].comprimento_cm, por[3].espacamento_cm) == ((7, 129, 7), 143, 20)
    assert (por[4].trechos, por[4].quantidade) == ((52, 40), 7)
    assert avisos[0] == "armadura importada do TQS (0001B001.DWG)"


def test_bloco_de_4_estacas_fica_com_a_armacao_do_estructo():
    with pytest.raises(ForaDoDominio, match="4 estacas"):
        tb.armacao_importada(_contrato(4), DADOS)


def test_mapa_pelo_nomblof(tmp_path):
    (tmp_path / "NOMBLOF.DAT").write_bytes(b"        1.00000\r\n   2\r\n    1\r\nB1\r\n    2\r\nB2\r\n")
    for nome in ("0001B001.DWG", "0001B002.DWG", "0001B003.DWG"):
        (tmp_path / nome).write_bytes(b"")
    assert {k: v.name for k, v in tb.mapa_de_blocos(tmp_path).items()} == {"B1": "0001B001.DWG",
                                                                          "B2": "0001B002.DWG"}


def test_bloco_importado_sai_com_os_numeros_do_tqs(tmp_path):
    from test_tqs_blocos_ldf import _edificio

    from estructo.aplicacoes import blocos_do_modelo as bm
    from estructo.modelo import Obra, Projeto
    from estructo.modelo import arquivo as arq
    e, _ = _edificio()
    pav = e.pavimentos[0]
    b1 = next(b for b in pav.blocos if b.nome == "B1")
    b1.armadura_tqs = DADOS
    feitos, _avisos = bm._armados(e, pav)
    arm = next(a for b, _c, a, _d in feitos if b.nome == "B1")
    assert [p.marca for p in arm.pecas] == [1, 2, 3, 4]
    lido = arq.abrir(arq.salvar(Projeto(obra=Obra("x"), edificios=[e]), tmp_path / ("obra" + arq.EXTENSAO)))
    assert next(b for b in lido.edificios[0].pavimentos[0].blocos if b.nome == "B1").armadura_tqs == DADOS
