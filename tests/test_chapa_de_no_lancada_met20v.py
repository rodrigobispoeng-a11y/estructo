"""MET.20v: a chapa de nó lançada pelo projetista no pé do pilar solda-se na placa de base lançada e entra na conta da base (D-3757).

Oráculos: a trigonometria da ponta do tubo e as medidas da placa. W 310 × 52,0 com alma de 7,6; a diagonal em tubo de 88,9 vai de (0; 0) a (6,00; 4,00) m.
"""
import copy
import math
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from estructo.aco import base_do_no as bn
from estructo.aco import fabricacao as fb
from estructo.aco import ligacao_guardada as gd
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.aplicacoes import nos_na_base as nb
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import ligacoes_projeto as lgp

sys.path.insert(0, str(Path(__file__).parents[1] / "tools" / "bench"))
from capturar_met21b import galpao  # noqa: E402

RAIO = 88.9 / 2


class _Obra:
    def __init__(self) -> None:
        self.p, self.e = galpao()
        self.h = cm.Historico(self.p)
        self.pilar = self.e.pilares[0]
        self.diagonal = next(b for b in self.e.barras_metalicas if b.nome == "B12")
        self.diagonal.inicio, self.diagonal.fim = (0.0, 0.0, 0.0), (6.0, 0.0, 4.0)

    def fazer(self, dif) -> None:
        self.h.executar(lm.ajustar_ligacoes(self.e, dif))                    # como a janela executa

    def lancar(self, tipo, *pecas, **v) -> None:
        self.fazer(lm.lancar(self.e, lm.LigacaoMetalica(lm.proximo_nome(self.e, tipo), tipo, [self.pilar.id, *pecas], v)))

    def base(self, **v) -> None:
        self.lancar(lm.BASE, **{"espessura": 25.0, "graute": 50.0, **v})

    def no(self, **v) -> None:
        self.lancar(lm.NO, self.diagonal.id, **{"prender": lm.SOLDADA, "medidas": 5.0, **v})

    def a(self, tipo) -> lm.LigacaoMetalica:
        return next(x for x in self.e.ligacoes_metalicas if x.tipo == tipo)

    @property
    def contorno(self) -> list:
        """mm, (x, z) no edifício."""
        c = next(c for c in self.e.chapas_metalicas if c.id == self.a(lm.NO).criadas["CH"])
        return [(round(1000 * q[0], 1), round(1000 * q[2], 1)) for q in (c.ponto(*v) for v in c.contorno)]

    @property
    def na_placa(self) -> list[str]:
        """A que placa a chapa de nó se solda."""
        ids = self.a(lm.NO).criadas
        return [s.principal for s in self.e.soldas_metalicas if s.id == ids.get("SP")]

    def ponta(self) -> float:
        """mm, do ponto de trabalho à ponta do tubo."""
        return 1000 * math.dist((0.0, 0.0, 0.0), next(a for i, a, _b, _n in self.a(lm.NO).cortes if i == self.diagonal.id))


@pytest.mark.parametrize("ordem", ("placa primeiro", "chapa primeiro"))
def test_solda_na_placa_em_qualquer_ordem(ordem):
    """Topo da placa a 50 + 25 = 75 mm. O tubo fica 15 mm acima dela: (75 + 15 + 44,45·cos)/sen, com 4 por 6: 126,98/0,5547 = 228,9 → 230 mm. O centro da arruela, em
    (140; 80; 84,5), está a 163,4 mm ao longo do eixo e a √(7,3² + 80²) = 80,3 dele: da ponta do tubo, √(66,6² + 35,9²) = 75,6, mais que os 61,6 da arruela com a folga."""
    o = _Obra()
    for f in (o.base, o.no) if ordem == "placa primeiro" else (o.no, o.base):
        f()
    assert o.na_placa == [o.a(lm.BASE).criadas["CH"]]
    assert o.ponta() == pytest.approx(230.0, abs=0.1)
    placa = bn.lancada(o.e, o.pilar.id)
    borda = 1000 * max(x for x, _y in placa.contorno)
    no_topo = sorted(x for x, z in o.contorno if z == 75.0)
    assert min(z for _x, z in o.contorno) == 75.0 and no_topo[0] == 3.8 and borda - 15.0 < no_topo[-1] <= borda - 10.0


def test_acompanha_a_placa_e_volta_sem_ela():
    """Placa de 50: o topo sobe para 100 e o tubo para (100 + 15 + 36,98)/0,5547 = 274,0 → 275 mm. Sem a placa, a chapa volta à de antes; o desfazer traz tudo."""
    o = _Obra()
    o.no()
    solta = o.contorno
    assert o.na_placa == [] and min(z for _x, z in solta) < 75.0
    o.base()
    b = o.a(lm.BASE)
    o.fazer(lm.lancar(o.e, replace(b, parametros={**b.parametros, "espessura": 50.0})))
    assert min(z for _x, z in o.contorno) == 100.0 and o.ponta() == pytest.approx(275.0, abs=0.1) and len(o.na_placa) == 1
    ids = [b.id, *b.criadas.values()]
    o.fazer(cm.apagar(o.e, [i for i in ids if i]))
    assert o.contorno == solta and o.na_placa == []
    o.h.desfazer()
    assert min(z for _x, z in o.contorno) == 100.0 and len(o.na_placa) == 1


def test_contorna_o_chumbador_do_meio():
    """Três filas de 1": o do meio fica no plano da chapa, a 140 da alma. O pé vai a 73,8 (140 − 56,6 − 5 = 78,4, de 5 em 5 a partir dos 3,8) e o recorte passa acima de
    75 + 9,5 + 3·25,4 + 20 + 5 = 185,7, como na chapa típica (D-3559)."""
    o = _Obra()
    o.base(no_comprimento=3)
    o.no()
    assert len(o.na_placa) == 1 and max(x for x, z in o.contorno if z < 75.1) == 73.8
    assert min(z for x, z in o.contorno if x > 78.4) >= 185.7
    vista = gl.gerar(o.e, o.a(lm.NO)).vista                  # o desenho do painel também tem o recorte
    assert len(vista.contorno) == len(o.contorno) == 8


def test_a_escolha_e_as_medidas_do_projetista_valem():
    o = _Obra()
    o.base()
    o.no(na_base=False)                                      # MET.20zc: sem a solda, 15 mm ou mais acima do topo da placa, a 75
    assert min(z for _x, z in o.contorno) >= 90.0 and o.na_placa == []
    o = _Obra()
    o.base()
    o.no(recuos="150")                                       # a 150 mm do ponto de trabalho o tubo desceria abaixo do topo da placa
    x = o.a(lm.NO)
    assert o.na_placa == [] and o.ponta() == pytest.approx(150.0, abs=0.1)
    assert any("não se soldou na placa de base" in a for a in gl.gerar(o.e, x).avisos)


def test_a_chapa_no_alto_do_pilar_nao_muda():
    """A diagonal que chega ao topo do P1: igual com e sem a placa no pé."""
    feitas = []
    for com in (False, True):
        o = _Obra()
        o.diagonal.inicio, o.diagonal.fim = (0.0, 0.0, 3.0), (6.0, 0.0, 0.5)
        if com:
            o.base()
        o.no()
        feitas.append((o.contorno, o.na_placa))
    assert feitas[0] == feitas[1] and feitas[0][1] == []


def _na_conta(o):
    lida = lj.Leitura(o.p, o.e, lp.lugares(o.e), None, "")
    x = next(x for x in lida.lugares if x.no == lgp.BASE and x.pecas[0] == o.pilar.id)
    p = replace(gd.ler(lj.nova(lida, [x]).entrada), placa_x=430.0, placa_y=390.0)
    p.furos.posicoes = [(i * 80.0, j * 140.0) for i in (-1, 1) for j in (-1, 1)]
    return nb.do_lugar(o.p, o.e, x, p)


def test_entra_na_conta_da_base():
    """Com a espessura dela, 12,5, no lugar dos 9,5 da típica, e o pé de 3,8 a 185 mm, a 10 da borda da placa de 390. Sem a placa lançada ou sem a escolha, nada se solda."""
    o = _Obra()
    o.base()
    o.no(espessura=12.5)
    (no,), ids = _na_conta(o)
    assert ids == (o.diagonal.id,) and no.t == 12.5
    na_placa = sorted(abs(y) for _x, y, z in no.contorno if abs(z) < 0.05)
    assert na_placa[0] == pytest.approx(3.8, abs=0.1) and 180.0 < na_placa[-1] <= 185.05
    b, = no.barras
    assert (abs(b.direcao[1]), b.direcao[2]) == pytest.approx((6 / math.sqrt(52), 4 / math.sqrt(52)), abs=1e-3)
    for faz in (lambda q: q.no(), lambda q: (q.base(), q.no(na_base=False))):
        o = _Obra()
        faz(o)
        assert _na_conta(o) == ((), ())


def test_a_barra_em_duas_chapas_conta_uma_vez():
    """Duas macros com a mesma diagonal: a força dela é uma só. E a macro que ficou sem peças divide a barra com a típica."""
    o = _Obra()
    o.base()
    o.no()
    o.no()
    (no,), ids = _na_conta(o)
    assert ids == (o.diagonal.id,) and len(no.barras) == 1
    o = _Obra()
    o.base()
    o.no()
    x = o.a(lm.NO)
    x.problema, x.cortes, x.criadas = "não cabe", [], {}
    assert _na_conta(o)[1] == (o.diagonal.id,)


def test_acompanha_a_espessura_mudada_na_propria_placa():
    """A placa passa de 25 para 50 sem a macro, crescendo 12,5 para cada lado: o topo vai de 75 a 87,5, e a chapa de nó com ele."""
    o = _Obra()
    o.base()
    o.no()
    c = next(c for c in o.e.chapas_metalicas if c.id == o.a(lm.BASE).criadas["CH"])
    o.fazer(cm.Diferenca("Placa", o.e.id, (), (cm.Entrada(c.id, "ChapaMetalica", "", antes=copy.deepcopy(c), depois=replace(c, espessura=50.0)),), ()))
    assert min(z for _x, z in o.contorno) == 87.5 and len(o.na_placa) == 1


def test_o_aviso_diz_o_que_impede():
    """Com 228 o tubo entra na folga da placa; com 235 e três filas quem impede é o chumbador do meio."""
    for base, recuo, motivo in (({}, "228", "entra na placa de base"), ({"no_comprimento": 3}, "235", "bate no chumbador")):
        o = _Obra()
        o.base(**base)
        o.no(recuos=recuo)
        assert any(motivo in a for a in gl.gerar(o.e, o.a(lm.NO)).avisos)


def test_diagonais_dos_dois_lados_e_barra_parafusada():
    """Cada lado do pilar tem a sua chapa, soldada na placa, e a cantoneira parafusada também se solda."""
    o = _Obra()
    outra = copy.deepcopy(o.diagonal)
    outra.id, outra.nome, outra.fim = "outra", "B99", (-6.0, 0.0, 4.0)
    o.e.barras_metalicas.append(outra)
    o.base()
    o.lancar(lm.NO, o.diagonal.id, outra.id, prender=lm.SOLDADA)
    placa = o.a(lm.BASE).criadas["CH"]
    assert sum(s.principal == placa and s.id in o.a(lm.NO).criadas.values() for s in o.e.soldas_metalicas) == 2
    o = _Obra()
    o.diagonal.perfil = 'L 4" × 1/4"'
    o.base()
    o.no(prender=lm.PARAFUSADA)
    assert len(o.na_placa) == 1 and min(z for _x, z in o.contorno) == 75.0


def test_a_fabricacao_nao_poe_outra_chapa_no_mesmo_no():
    """A ponta já presa pelo projetista não ganha a chapa típica, e a outra ponta da diagonal ganha a dela."""
    o = _Obra()
    o.base()
    o.no()
    feitas = [no for f in fb.nos_da_fabricacao(o.e, o.p.criterios).contraventamentos for no in f.nos if any(b.ident == o.diagonal.id for b in no.barras)]
    assert [no.apoios[0][0] == o.pilar.id for no in feitas] == [False]


@pytest.mark.parametrize("perfil", ('Ø 3/4"', "Cabo 13 mm"))
def test_o_tirante_flexivel_tambem(perfil):
    """A chapa de ponta do tirante de barra redonda (MET.39b) ou de cabo (MET.39c) não se apara: a de nó desce ao topo da placa, em 75 mm, e a de ponta fica pelo menos os 15 mm da menor folga acima dele."""
    o = _Obra()
    o.diagonal.perfil, o.diagonal.so_tracao = perfil, True
    o.no(prender=lm.PARAFUSADA)
    assert min(z for _x, z in o.contorno) < 75.0
    o.base()
    feito = gl.gerar(o.e, o.a(lm.NO))
    baixo = {k: 1000 * min(c.ponto(*v)[2] for v in c.contorno) for k, c in feito.chapas.items()}
    assert not feito.avisos and o.na_placa == [o.a(lm.BASE).criadas["CH"]]
    assert baixo["CH"] == pytest.approx(75.0, abs=0.01) and baixo["CP1"] >= 90.0 - 0.01 and len(feito.chapas["CP1"].contorno) == 8
