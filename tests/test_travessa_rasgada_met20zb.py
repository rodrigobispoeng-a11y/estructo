"""MET.20zb: a placa de base com a chapa de nó do contraventamento junto das nervuras ou da travessa rasgada, no cálculo (D-4501).

Oráculos: as medidas do rasgo à mão, o equilíbrio da chapa de nó, de cada parte da travessa e da base inteira, pelo trabalho num movimento rígido (`Conta`, que não usa
as contas de solda do módulo).
A comparação com as chapas do 3D é de coerência: as duas usam a mesma geometria do rasgo."""
import math
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_reforcos as rf
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import ligacoes_modelo as lgm

sys.path.insert(0, str(Path(__file__).parent))
from test_base_nao_verificada_met20z import _dimensionada, _situacao  # noqa: E402
from test_calculo_dos_reforcos_met38e import Conta  # noqa: E402
from test_no_na_base_met20r import _leitura, _p  # noqa: E402

REACAO = (60.0, -80.0, 0.0, 0.0, 0.0, 4.0)                   # só a barra puxa, com 100 kN: 60 para cima e 80 na horizontal, a 50 mm da face de baixo


def _base(nervuras, altura=None, **k) -> lt.Parametros:
    """A da MET.20r: W 310 × 52,0, com a chapa de nó de 12,5 mm no plano da alma da nervura, do lado +Y, a 200 mm de altura, e a barra 3-4-5."""
    p = _p(100.0, REACAO, **k)
    rf.sugerir_na_base(p, nervuras)
    if altura:
        p.reforcos.h_nervura = altura
    return p


def _travessas(g) -> dict:
    """nome → contorno (x, z acima da placa) em mm."""
    return {q.nome: [(round(1000 * a, 1), round(1000 * (c - 0.038), 1)) for a, _b, c in q.poligonos[0]] for q in g.pecas if q.nome.startswith(rf.TRAVESSA)}


def test_medidas_do_rasgo_a_mao():
    """A chapa de nó tem 12,5 mm e vai a 200 de altura onde cruza a travessa, a 83,5 + 12,5 = 96 mm do eixo. Rasgo de 12,5 + 3 = 15,5 mm por 200 + 3 → 205. Na de 300, sobram 95 mm por
    cima, e ela fica inteira; a de 200 vai em duas. Cada borda do rasgo leva dois cordões, nos 200 mm em que há chapa de nó."""
    g = lt.montar(_base(rf.TRAVESSAS, 300.0))
    t = _travessas(g)
    assert len(t) == 2
    do_rasgo = [q for q in t[f"{rf.TRAVESSA}, de um lado"] if abs(q[0]) < 20]
    assert sorted((math.copysign(1, a), c) for a, c in do_rasgo) == [(-1, 0.0), (-1, 205.0), (1, 0.0), (1, 205.0)] and {abs(a) for a, _c in do_rasgo} <= {7.7, 7.8}
    assert len(t[f"{rf.TRAVESSA}, do outro"]) == 6
    no_rasgo = [s for s in g.soldas if s.de.startswith(rf.TRAVESSA) and s.na.startswith(lt.NO_DO_PE)]
    assert [round(1000 * math.dist(s.a, s.b)) for s in no_rasgo] == [200] * 4 and {s.garganta for s in no_rasgo} == {_base(rf.TRAVESSAS).reforcos.solda}
    # na placa, cada lado do rasgo: (500 − 15,5)/2 = 242,25 mm
    na_placa = [round(1000 * math.dist(s.a, s.b), 1) for s in g.soldas if s.de == f"{rf.TRAVESSA}, de um lado" and s.na == g.base.placa]
    assert na_placa == pytest.approx([242.25] * 4, abs=0.1)
    assert "tem o rasgo" in rf.nota_do_no(_base(rf.TRAVESSAS, 300.0), g)
    baixa = _travessas(lt.montar(_base(rf.TRAVESSAS, 200.0)))
    assert set(baixa) == {f"{rf.TRAVESSA}, do outro", f"{rf.TRAVESSA}, de um lado, parte 1", f"{rf.TRAVESSA}, de um lado, parte 2"}


@pytest.mark.parametrize(("nervuras", "ficam"), ((rf.NA_ALMA, {"alma, do outro"}), (rf.NAS_DUAS, {"alma, do outro", "mesa direita", "mesa esquerda"}), (rf.NAS_MESAS, {"mesa direita", "mesa esquerda"})))
def test_a_nervura_no_lugar_da_chapa_de_no_sai_da_conta(nervuras, ficam):
    g = lt.montar(_base(nervuras))
    assert {q.nome.removeprefix(f"{rf.NERVURA}, ") for q in g.pecas if q.nome.startswith(rf.NERVURA)} == ficam
    nomes = {q.nome for q in g.pecas}
    assert ("a que ficaria no lugar da chapa de nó" in rf.nota_do_no(_base(nervuras), g)) is (nervuras != rf.NAS_MESAS)
    assert all({s.de, s.na} <= nomes for s in g.soldas) and len({s.nome for s in g.soldas}) == len(g.soldas)


@pytest.mark.parametrize(("nervuras", "altura"), ((rf.TRAVESSAS, 200.0), (rf.TRAVESSAS, 300.0), (rf.NAS_DUAS, None)))
def test_equilibrio(nervuras, altura, monkeypatch):
    """A barra entrega (0; 80; 60) kN no eixo do pilar, 88 mm abaixo do topo da placa de 38: z = −50 mm. Na face de baixo dela, M = (0; 0; −0,05) × (0; 80; 60) = (4,0; 0; 0). Os cordões da chapa de nó devolvem isso; os de cada parte da travessa somam zero; os da placa levam tudo."""
    c = Conta(_base(nervuras, altura), monkeypatch)
    assert c.caso.fator == 1.0
    da_barra = np.array([0.0, 80.0, 60.0, 4.0, 0.0, 0.0])
    # a ponta da barra é a mesma chapa, sem cordão entre as duas
    duas = [q.nome for q in c.g.pecas if q.nome.startswith(lt.NO_DO_PE)]
    assert sum(c.nos_cordoes([s for s in c.g.soldas if n in (s.de, s.na)], n) for n in duas) == pytest.approx(-da_barra, abs=0.3)
    for n in _travessas(c.g):
        assert c.nos_cordoes([s for s in c.g.soldas if n in (s.de, s.na)], n) == pytest.approx(np.zeros(6), abs=0.3)
    assert c.nos_cordoes([s for s in c.g.soldas if s.na == c.g.base.placa], c.g.base.placa) == pytest.approx(da_barra, abs=1.0)


def test_os_cordoes_do_rasgo_trabalham_e_a_travessa_ajuda_a_chapa_de_no():
    """Com a travessa, parte da força da barra passa por ela, e os cordões do rasgo entram nas conferências; os da chapa de nó na alma ficam mais folgados que sem ela."""
    def usos(p):
        r = lm.calcular(lt.montar(p), None, False)
        return {v.elemento: v.conferencia.sd for v in r.verificacoes if v.conferencia.titulo.startswith("Metal") or "solda" in v.conferencia.titulo.lower()}
    com = _base(rf.TRAVESSAS, 300.0)
    sem = replace(com, reforcos=None)
    a, b = usos(com), usos(sem)
    do_rasgo = [v for k, v in a.items() if rf.TRAVESSA in k and "na chapa de nó" in k]
    assert len(do_rasgo) == 4 and min(do_rasgo) > 0
    na_alma = f"{lt.NO_DO_PE} no pilar, frente"
    assert a[na_alma] < b[na_alma]


def _inclinada(graus, altura=300.0) -> lt.Parametros:
    """A chapa de nó e a barra giradas em planta em torno do eixo do pilar, com a reação do pé igual à força da barra."""
    p = _base(rf.TRAVESSAS, altura)
    c, s = math.cos(math.radians(graus)), math.sin(math.radians(graus))
    gira = lambda q: (q[0] * c - q[1] * s, q[0] * s + q[1] * c, q[2])  # noqa: E731
    no, = p.nos
    # as duas pontas na alma continuam na face dela, a 3,8 mm do eixo
    contorno = tuple(gira(q) if q[1] > 4 else (-3.8 * s / c, 3.8, q[2]) for q in no.contorno)
    p.nos = (replace(no, contorno=contorno, barras=tuple(replace(b, direcao=gira(b.direcao), inicio=gira(b.inicio)) for b in no.barras)),)
    p.casos = {"ELU": tuple(lt.EIXOS_DA_BASE @ (100 * np.array(p.nos[0].barras[0].direcao))) + tuple(lt.EIXOS_DA_BASE @ np.cross((0, 0, -0.05), 100 * np.array(p.nos[0].barras[0].direcao)))}
    return p


@pytest.mark.parametrize("graus", (10.0, 30.0))
def test_com_a_chapa_inclinada_so_conta_o_cordao_que_encosta(graus, monkeypatch):
    """A travessa de 25 mm cortada no esquadro: numa face da borda a folga é de até 1,5 mm e, na outra, 25·tan 10° = 4,4 mm ou 25·tan 30° = 14,4 mm maior. Fica um cordão por borda, em faces
    opostas, e a travessa continua em equilíbrio."""
    k = Conta(_inclinada(graus), monkeypatch)
    no_rasgo = [w for w in k.g.soldas if w.de.startswith(rf.TRAVESSA) and w.na.startswith(lt.NO_DO_PE)]
    assert len(no_rasgo) == 2 and no_rasgo[0].lado == pytest.approx(-no_rasgo[1].lado)
    for w in no_rasgo:                                       # da quina do cordão à face da chapa de nó
        quina = w.a + 0.0125 * np.asarray(w.lado)
        chapa = k.g.peca(w.na)
        assert 0 < np.linalg.norm(quina - chapa.projetar(quina)) - chapa.t / 2 <= 0.0015
    for n in _travessas(k.g):
        assert k.nos_cordoes([w for w in k.g.soldas if n in (w.de, w.na)], n) == pytest.approx(np.zeros(6), abs=0.3)


@pytest.mark.parametrize(("graus", "cordoes"), ((29.0, 2), (31.0, 0), (35.0, 0), (-31.0, 0)))
def test_alem_de_30_graus_o_filete_do_rasgo_nao_conta(graus, cordoes, monkeypatch):
    """MET.20zd: no lado que encosta, a travessa e a chapa de nó se encontram a 90 − φ. O filete vale até 60° (D-3350): a 29° de giro, 61°, vale; a 31°, 59°, não. Sem os cordões, a chapa de nó
    leva a força da barra só pelo pilar e pela placa de base, e a travessa continua na placa e nas mesas."""
    p = _inclinada(graus)
    k = Conta(p, monkeypatch)
    assert sum(w.de.startswith(rf.TRAVESSA) and w.na.startswith(lt.NO_DO_PE) for w in k.g.soldas) == cordoes
    assert ("penetração total" in rf.nota_do_no(p, k.g)) is (cordoes == 0)
    d = 100 * np.array(p.nos[0].barras[0].direcao)
    da_barra = np.array([*d, *np.cross((0, 0, -0.05), d)])
    duas = [q.nome for q in k.g.pecas if q.nome.startswith(lt.NO_DO_PE)]
    outras = [w for w in k.g.soldas if {w.de, w.na} & set(duas) and (cordoes or not w.de.startswith(rf.TRAVESSA))]
    assert k.caso.fator == 1.0 and sum(k.nos_cordoes([w for w in outras if n in (w.de, w.na)], n) for n in duas) == pytest.approx(-da_barra, abs=0.4)


def test_a_oficina_tambem_le_que_o_rasgo_pede_penetracao_total():
    from estructo.aplicacoes import ligacao_metalica_desenho as ld
    com, sem = (" ".join(ld._notas(lm.calcular(lt.montar(_inclinada(g)), None, False))) for g in (29.0, 31.0))  # noqa: SLF001
    assert "Travessa da base com a chapa de nó a menos de 60°" in sem and "penetração total" not in com


def test_uma_chapa_de_no_com_filete_e_outra_sem():
    """A do esquadro, de um lado, com os quatro cordões; a do outro, a 35°, sem nenhum. A nota diz qual."""
    p, outra = _base(rf.TRAVESSAS, 300.0), _inclinada(35.0).nos[0]
    vira = lambda q: (q[0], -q[1], q[2])  # noqa: E731
    p.nos = (replace(p.nos[0], nome=f"{lt.NO_DO_PE} 1"), replace(outra, nome=f"{lt.NO_DO_PE} 2", contorno=tuple(map(vira, outra.contorno[::-1])), barras=tuple(
        replace(b, nome="B2", direcao=vira(b.direcao), inicio=vira(b.inicio), forcas={"ELU": 0.0}) for b in outra.barras)))
    g = lt.montar(p)
    assert {s.na[:len(lt.NO_DO_PE) + 2] for s in g.soldas if s.de.startswith(rf.TRAVESSA) and s.na.startswith(lt.NO_DO_PE)} == {f"{lt.NO_DO_PE} 1"}
    nota = rf.nota_do_no(p, g)
    assert g.sem_filete == {f"{lt.NO_DO_PE} 2"} and f"entre a travessa e «{lt.NO_DO_PE} 2»" in nota and "filete dos dois lados" in nota


def test_sem_filete_a_calcular_nao_se_recusa():
    """A 35°, a travessa que cruza a chapa de nó além de onde a força da barra entra não teria cordão na conta de qualquer jeito: calcula, com as partes que o 3D tem."""
    p = _inclinada(35.0)
    no, = p.nos
    curta = lambda b: replace(b, eixo=(0.0, 0.0, -8.0), inicio=tuple(np.array((0.0, 0.0, -8.0)) + 90.0 * np.array(b.direcao)))  # noqa: E731
    p.nos = (replace(no, barras=tuple(map(curta, no.barras))),)
    assert len(_travessas(lt.montar(p))) == len(_travessas(lt.montar(_inclinada(35.0))))


def test_sem_o_filete_a_travessa_em_partes_fica_na_conta():
    """As duas partes da travessa baixa continuam, como no 3D: a comparação entre os dois não muda."""
    com, sem = (lt.montar(_inclinada(g, 200.0)) for g in (29.0, 31.0))
    assert len(_travessas(com)) == len(_travessas(sem)) == 3


def test_duas_chapas_de_no_uma_de_cada_lado():
    """Cada uma rasga a travessa do seu lado, e nenhum cordão repete o nome."""
    p = _base(rf.TRAVESSAS, 300.0)
    no, = p.nos
    vira = lambda q: (0.0, -q[1], q[2])  # noqa: E731
    outra = replace(no, nome=f"{lt.NO_DO_PE} 2", contorno=tuple(map(vira, no.contorno[::-1])), barras=tuple(
        replace(b, nome="B2", direcao=vira(b.direcao), inicio=vira(b.inicio), lados=b.lados[::-1], forcas={"ELU": 0.0}) for b in no.barras))
    p.nos = (replace(no, nome=f"{lt.NO_DO_PE} 1"), outra)
    g = lt.montar(p)
    assert [len(q) for q in _travessas(g).values()] == [10, 10]
    assert sum(s.de.startswith(rf.TRAVESSA) and s.na.startswith(lt.NO_DO_PE) for s in g.soldas) == 8 and len({s.nome for s in g.soldas}) == len(g.soldas)
    assert lm.calcular(g, None, False).casos[0].fator == 1.0


def test_o_que_se_recusa():
    """A chapa de nó que corre em cima da travessa; e a que ela só cruza depois de onde a força da barra entra, em que não há cordão a calcular."""
    p = _base(rf.TRAVESSAS)
    no, = p.nos
    gira = lambda q: (q[1] + 160.0, 96.0 + q[0], q[2])  # noqa: E731
    deitada = replace(no, contorno=tuple(map(gira, no.contorno)), barras=tuple(replace(b, eixo=gira(b.eixo), direcao=(0.8, 0.0, 0.6), inicio=gira(b.inicio)) for b in no.barras))
    g = lt.montar(p)
    g.inteiras = {no.nome: lm.Peca(no.nome, [np.array(deitada.contorno) / 1000 + (0, 0, 0.038)], no.t / 1000, no.aco)}
    with pytest.raises(lm.LigacaoInvalida, match="corre em cima da travessa"):
        rf.dar_lugar_ao_no(p, g, g.base.placa)
    p.nos = (replace(no, barras=tuple(replace(b, inicio=(0.0, 0.8 * 90.0, -88.0 + 0.6 * 90.0 + 80.0), eixo=(0.0, 0.0, -8.0)) for b in no.barras)),)
    with pytest.raises(lm.LigacaoInvalida, match="além de onde a força da barra entra"):
        lt.montar(p)


def test_o_ajuste_aumenta_a_solda_do_rasgo():
    """O cordão do rasgo é das nervuras, e não da chapa de nó, que o ajuste não muda. Com garganta de 1 mm (perna de 1,4), abaixo da mínima da norma, só ele resolve."""
    p = _base(rf.TRAVESSAS, 300.0)
    p.reforcos.solda = 1.0
    v = next(v for v in lm.calcular(lt.montar(p), None, False).verificacoes if "na chapa de nó" in v.elemento and not v.conferencia.ok)
    assert v.elemento.startswith(rf.TRAVESSA)
    assert aj.ajustar(p, 5.0, 5.0).parametros.reforcos.solda > 3.5


@pytest.mark.parametrize("nervuras", (rf.TRAVESSAS, rf.NA_ALMA, rf.NAS_DUAS))
def test_do_projeto_a_conta_tem_as_mesmas_chapas_do_3d(nervuras):
    """Lançada a chapa de nó, a base pede para atualizar os esforços; calculada, vale e está no 3D como na conta. A que não se solda na placa fica fora da conta, e a base segue «Não verificada»."""
    o = _dimensionada(nervuras)
    o.no()
    assert _situacao(o).nome == il.NAO_VERIFICADA and "atualize os esforços" in _situacao(o).motivo
    x = lj.reler(_leitura(o.p, o.e), o.e.ligacoes_projeto[0], mudam_os_nos=True)
    o.e.ligacoes_projeto = [lj.calcular(x)]
    assert _situacao(o).nome == il.NO_3D and o.e.ligacoes_projeto[0].resultado["ok"]
    m = o.a(lgm.BASE)
    chapas = {c.id: c for c in o.e.chapas_metalicas}
    from shapely.geometry import Polygon
    no_3d = sorted(1e6 * Polygon(chapas[i].contorno).area for k, i in m.criadas.items() if k[:2] in ("NV", "TV"))
    na_conta = sorted(1e6 * il._area(q) for q in lt.montar(gd.ler(x.entrada)).pecas if q.nome.startswith((rf.NERVURA, rf.TRAVESSA)))  # noqa: SLF001
    assert na_conta == pytest.approx(no_3d, abs=10.0)


def test_a_chapa_que_nao_chega_a_placa_diz_o_que_fazer():
    """A diagonal no plano da alma, com a nervura da mesa no lugar da chapa de nó: a chapa não alcança a placa estreita, e atualizar os esforços não resolveria."""
    o = _dimensionada(rf.NAS_MESAS)
    o.diagonal.fim = (0.0, 6.0, 4.0)
    o.no()
    x = lj.reler(_leitura(o.p, o.e), o.e.ligacoes_projeto[0], mudam_os_nos=True)
    o.e.ligacoes_projeto = [lj.calcular(x)]
    assert not any(k[:2] == "SP" for k in o.a(lgm.NO).criadas)
    assert _situacao(o).nome == il.NAO_VERIFICADA and "não chega a se soldar nela" in _situacao(o).motivo
