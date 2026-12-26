"""MET.37: o desenho de fabricação do chumbador, com a rosca, o embutimento, o gancho e o desenvolvimento.

Oráculo, na mão, para o ø1" (25,4 mm) dos critérios: rosca = 50 (argamassa) + 25 (chapa) + 9,5 (arruela) + 3 × 25,4 + 10 = 170,7 → 180 mm; embutimento
500 mm; total 680 mm. Volta de raio 2d = 50,8 mm no eixo: haste 680 − 12,7 − 50,8 = 616,5; volta π × 50,8 = 159,6; ponta 2d = 50,8; soma 826,9 → 830 mm.
Por fora, o gancho tem 4d + d = 127 mm e sobe 12,7 + 50,8 + 50,8 = 114,3 mm. Peso: 0,830 × π × 25,4²/4 × 7,85e-3 = 3,30 kg.
"""
import math

import numpy as np
import pytest

from estructo.aplicacoes import metalica_chumbador as mcb
from estructo.aplicacoes import metalica_desenho as md
from tests.test_macros_metalicas_met20d import _completo


@pytest.fixture(scope="module")
def obra():
    p, e, *_ = _completo()
    return p, e, md.montar(e, p.criterios)


def _textos(d):
    return [x.texto for o in d.objetos for x in (o.anotacao, o.primitiva) if x is not None and getattr(x, "texto", "")]


def test_forma_do_chumbador(obra):
    (c,) = obra[2].chumbadores
    assert (c.marca, c.nome, c.aco, c.gancho) == ("CB1", '1"', "ASTM A36", True)
    assert (c.ponta, c.fundo, c.corte) == pytest.approx((180.0, -500.0, 830.0), abs=0.1)
    assert c.peso == pytest.approx(3.30, abs=0.01)
    assert c.quantidade == 4 * sum(m.quantidade for m in obra[2].o.f.pilares)
    assert len(c.porcas) == 3 and len(c.arruelas) == 1


def test_desenvolvimento_pelo_arco():
    a = np.linspace(0, math.pi, 11)
    r = 100.0
    volta = np.column_stack([r - r * np.cos(a), -r * np.sin(a)])
    eixo = np.vstack([(0.0, 400.0), volta, (2 * r, 60.0)])
    # 400 + π × 100 + 60 = 774,2 → 780; reta, 500 → 500
    assert mcb.desenvolvimento(eixo) == 780.0
    assert mcb.desenvolvimento(np.array([(0.0, 0.0), (0.0, -500.0)])) == 500.0


def test_folha_do_chumbador(obra):
    p, e, _o = obra
    docs = {d.nome: d for d in md.documentos(e, p.criterios)[0]}
    t = _textos(docs["Chumbador CB1"])
    assert {"180", "500", "680", "127", "114", "R38", "ROSCA", "EMBUTIMENTO", "PORCA E CONTRAPORCA", "PORCA DE NIVELAMENTO", "TOPO DO CONCRETO"} <= set(t)
    assert any("Desenvolvimento 830 mm" in x and "3,30 kg/pç" in x for x in t)
    lista = _textos(docs[md.LISTA])
    assert "Chumbador CB1" in lista and "830 mm" in lista


def test_pedido_sozinho_e_noutra_escala(obra):
    from estructo.aplicacoes import metalica_escala as ms
    p, e, o = obra
    assert [x.nome for x in md.inventario(o) if x.grupo == md.GRUPO_CHUMBADORES] == ["Chumbador CB1"]
    (d,) = md.documentos(e, p.criterios, md.Escolha(desenhos=frozenset({"Chumbador CB1"})))[0]
    assert ms.tem_escala(d)
    assert ms.na_escala(e, p.criterios, d, 10).escala == 10


def test_reto_com_placa_no_fundo():
    c = mcb.Forma("CB1", '1"', 25.4, "ASTM A36", 680.0, np.array([(0.0, 180.0), (0.0, -500.0)]), ancoras=[(-474.6, -465.1, 50.8), (-497.5, -474.6, 23.4)], quantidade=4)
    assert not c.gancho and c.fundo == -500.0

    class O:
        def escala(self, _n, padrao):
            return padrao
    d = mcb.chumbador(O(), c, 0, md._cabecalho)
    t = _textos(d)
    assert {"500", "180", "680", "PLACA E PORCA"} <= set(t) and not any(x.startswith("R3") for x in t)
