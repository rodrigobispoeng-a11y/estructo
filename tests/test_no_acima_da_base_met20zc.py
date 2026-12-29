"""MET.20zc: o cordão do rasgo da travessa fica só onde a borda encosta na chapa de nó, e a chapa de nó não atravessa a placa de base em nenhum contorno (D-4502).

Oráculos: a trigonometria do rasgo e da ponta do tubo, à mão. Topo da placa de base a 50 + 25 = 75 mm; travessa de 12,5, a 83,5 mm do eixo; tubo de 88,9 de (0; 0) a (6; 4) m.
"""
import copy
import math
import sys
from pathlib import Path

import numpy as np
import pytest

from estructo.aco import conferencia_modelo as cf
from estructo.aco import ligacao_reforcos as rf
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.aplicacoes import soldas_no_desenho as sd
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps

sys.path.insert(0, str(Path(__file__).parent))
from test_chapa_de_no_lancada_met20v import _na_conta, _Obra  # noqa: E402
from test_travessa_rasgada_met20zb import _dimensionada, _leitura, _situacao, il, lj  # noqa: E402

SEM_SOLDA = ({"na_base": False}, {"forma": lm.ENVOLVE}, {"forma": lm.RETANGULAR, "na_base": False})


def _obra(fim=(6.0, 0.0, 4.0), base=(), primeiro="placa", **no):
    o = _Obra()
    o.diagonal.fim = fim
    passos = [lambda: o.base(**dict(base)), lambda: o.no(**no)]
    for f in passos if primeiro == "placa" else passos[::-1]:
        f()
    return o


def _choques(o) -> list:
    minhas = {i for x in o.e.ligacoes_metalicas for i in x.criadas.values()} | {o.diagonal.id}
    return [a for a in cf.conferir(o.e, minhas) if a.tipo in (cf.CHOQUE, cf.SEM_CONTATO) and minhas.issuperset(a.pecas)]


# --- o cordão do rasgo ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("fim", "lados"), (((6.0, 0.0, 4.0), ps.DOIS_LADOS), ((6.0, 0.5, 4.0), ps.UM_LADO), ((5.0, 2.0, 4.0), ps.UM_LADO), ((4.0, 3.0, 4.0), ps.UM_LADO)))
def test_so_o_cordao_que_encosta(fim, lados):
    """Rasgo no esquadro, com 1,5 mm de cada lado. Com a chapa de nó a φ em planta, a quina de uma face da travessa fica a 1,5·cos φ dela, e a da outra, mais 12,5·sen φ: a
    4,8°, 1,49 e 2,53 mm; a 21,8°, 1,39 e 6,04. Fica um cordão por borda, no lado de perto, em faces opostas da travessa, no 3D e na verificação das soldas."""
    o = _obra(fim, {"nervuras": lm.TRAVESSAS})
    criadas, chapas = o.a(lm.BASE).criadas, {c.id: c for c in o.e.chapas_metalicas}
    solda = next(s for s in o.e.soldas_metalicas if s.id == criadas["SGA1"])
    assert solda.lados == lados
    phi = math.atan2(fim[1], fim[0])
    perto = 1.5 * math.cos(phi)
    assert (perto + 12.5 * math.sin(phi) < 2.0) is (lados == ps.DOIS_LADOS)
    if lados == ps.DOIS_LADOS:
        return
    tv, no = chapas[criadas["TVA"]], chapas[o.a(lm.NO).criadas["CH"]]
    bordas = {round(1000 * a[0], 1) for a, b in zip(tv.contorno, [*tv.contorno[1:], tv.contorno[0]]) if abs(a[0] - b[0]) < 1e-9 and abs(a[0] - math.tan(phi) * 0.08975) < 0.03}
    assert len(bordas) == 2
    do_3d = next(s.linhas for s in sd.da_ligacao(o.e, o.a(lm.BASE)) if s.id == solda.id)
    conferida = next(s.linhas for s in sm.verificar(o.p, o.e) if s.solda_id == solda.id)
    for linhas in (do_3d, conferida):
        assert len(linhas) == 2
        faces = []
        for a, b in linhas:
            na_travessa = (np.array(a) - tv.origem) @ np.column_stack([tv.u, tv.normal])
            quina = min(((1000 * abs(math.dist((u / 1000, f * tv.espessura / 2000), na_travessa)), f) for u in bordas for f in (1, -1)))
            assert quina[0] == pytest.approx(perto, abs=0.06) and abs(a[2] - b[2]) > 0.12
            assert 1000 * abs(float((np.array(a) - no.origem) @ np.array(no.normal))) == pytest.approx(no.espessura / 2, abs=0.05)
            faces.append(quina[1])
        assert sum(faces) == 0


def test_a_prancha_e_a_conta_dizem_o_mesmo():
    """A mesma folga máxima separa os cordões no 3D e no cálculo."""
    assert rf.MAIOR_FOLGA == 0.002
    o = _obra((5.0, 2.0, 4.0), {"nervuras": lm.TRAVESSAS})
    assert lm.soldas_do_rasgo(o.e) == {o.a(lm.BASE).criadas["SGA1"]}


# --- a chapa de nó e a placa de base --------------------------------------------------------------------------------------
@pytest.mark.parametrize("primeiro", ("placa", "chapa de nó"))
@pytest.mark.parametrize("medidas", ({}, {"largura": 300.0, "altura": 350.0}))
def test_a_retangular_se_solda_na_placa(primeiro, medidas):
    """A ponta do tubo é a da chapa que acompanha as barras: (75 + 15 + 44,45·cos)/sen = 228,9 → 230 mm. O retângulo nasce no topo da placa e na face da alma, a 3,8 mm."""
    o = _obra(primeiro=primeiro, forma=lm.RETANGULAR, **medidas)
    xs, zs = zip(*o.contorno)
    assert len(o.contorno) == 4 and (min(xs), min(zs)) == (3.8, 75.0) and o.ponta() == pytest.approx(230.0, abs=0.1)
    assert o.na_placa == [o.a(lm.BASE).criadas["CH"]] and not _choques(o)
    if medidas:
        assert (max(xs), max(zs)) == (353.8, 375.0)


def test_a_retangular_contorna_o_chumbador_do_meio():
    """Como a que acompanha as barras (MET.20v): o pé vai a 73,8 e o recorte passa acima de 185,7."""
    o = _obra(base={"no_comprimento": 3}, forma=lm.RETANGULAR)
    assert len(o.na_placa) == 1 and max(x for x, z in o.contorno if z < 75.1) == 73.8 and min(z for x, z in o.contorno if x > 78.4) >= 185.7 and not _choques(o)


@pytest.mark.parametrize(("no", "primeiro"), (*((no, "placa") for no in SEM_SOLDA), *((no, "chapa de nó") for no in SEM_SOLDA if lm.ENVOLVE not in no.values())))
def test_a_que_nao_se_solda_para_acima_da_placa(no, primeiro):
    """15 mm acima do topo, em 90, e o tubo mais 15: (90 + 15 + 36,98)/0,5547 = 256,0 → 260 mm. A chapa pode subir até mais 5, da medida redonda. A que cobre as barras, sem a placa,
    passaria da ponta do pilar e nem se lança."""
    o = _obra(primeiro=primeiro, **no)
    assert 90.0 <= min(z for _x, z in o.contorno) < 95.0 and o.ponta() == pytest.approx(260.0, abs=0.1)
    assert o.na_placa == [] and not _choques(o) and not gl.gerar(o.e, o.a(lm.NO)).avisos


@pytest.mark.parametrize("no", SEM_SOLDA)
def test_a_que_nao_se_solda_passa_por_cima_do_chumbador(no):
    """Com o chumbador do meio no plano dela, passa acima da ponta dele e de mais 5 mm: 185,7 + 15 no pior caso, sem pé entre ele e o pilar."""
    o = _obra(base={"no_comprimento": 3}, **no)
    assert min(z for _x, z in o.contorno) >= 185.7 and o.na_placa == [] and not _choques(o)


@pytest.mark.parametrize("no", ({"forma": lm.RETANGULAR}, {"na_base": False}))
def test_sem_a_placa_ela_volta(no):
    o = _obra(primeiro="chapa de nó", **no)
    b = o.a(lm.BASE)
    o.fazer(cm.apagar(o.e, [b.id, *b.criadas.values()]))
    so = _Obra()
    so.no(**no)
    assert o.contorno == so.contorno and min(z for _x, z in so.contorno) < 0.0
    o.h.desfazer()
    assert min(z for _x, z in o.contorno) >= 75.0


@pytest.mark.parametrize(("no", "diz"), (({"forma": lm.RETANGULAR}, "não se soldou na placa de base"), ({"na_base": False}, "não ficou acima da placa de base"),
                                         ({"forma": lm.ENVOLVE}, "não ficou acima da placa de base")))
def test_a_medida_dada_que_nao_deixa_avisa(no, diz):
    """A 150 mm do nó o tubo desce abaixo do topo da placa: fica onde o projetista o pôs, com o motivo."""
    o = _obra(recuos="150", **no)
    assert o.ponta() == pytest.approx(150.0, abs=0.1)
    assert any(diz in a and "entra na placa de base" in a for a in gl.gerar(o.e, o.a(lm.NO)).avisos)


def test_a_retangular_pequena_demais_avisa():
    """A ponta do tubo começa a 191 mm do pilar: 100 mm de altura não chegam lá."""
    o = _obra(forma=lm.RETANGULAR, largura=150.0, altura=100.0)
    assert any("não cobrem a ponta da barra" in a for a in gl.gerar(o.e, o.a(lm.NO)).avisos)
    o = _obra(forma=lm.RETANGULAR, largura=300.0, altura=350.0)
    assert not gl.gerar(o.e, o.a(lm.NO)).avisos


def test_a_retangular_entra_na_conta_da_base():
    """Com o pé que o retângulo tem em cima da placa; a que não se solda continua fora."""
    o = _obra(forma=lm.RETANGULAR)
    (no,), ids = _na_conta(o)
    assert ids == (o.diagonal.id,) and min(abs(y) for _x, y, z in no.contorno if abs(z) < 0.05) == pytest.approx(3.8, abs=0.1)
    assert _na_conta(_obra(forma=lm.ENVOLVE)) == ((), ())


def test_com_a_retangular_a_base_das_travessas_se_calcula():
    """A base segue «Não verificada» só até os esforços se atualizarem."""
    o = _dimensionada(rf.TRAVESSAS)
    o.no(forma=lm.RETANGULAR)
    assert _situacao(o).nome == il.NAO_VERIFICADA and "atualize os esforços" in _situacao(o).motivo
    o.e.ligacoes_projeto = [lj.calcular(lj.reler(_leitura(o.p, o.e), o.e.ligacoes_projeto[0], mudam_os_nos=True))]
    assert _situacao(o).nome == il.NO_3D and o.e.ligacoes_projeto[0].resultado["ok"]


def test_com_viga_no_canto_o_trecho_soldado_na_viga_acompanha_a_barra():
    """Só o trecho no pilar sobe por causa da placa de base. Na viga, o soldado continua centrado no começo da barra, que recua, e acaba à mesma distância além dele."""
    na_viga = []
    for com in (False, True):
        o = _Obra()
        o.diagonal.inicio, o.diagonal.fim = (0.0, 0.0, 0.225), (6.0, 0.0, 2.727)
        viga = copy.deepcopy(o.e.pavimentos[1].vigas[0])
        viga.id, viga.nome, viga.perfil, viga.b, viga.h, viga.dfs = "aaaa" + viga.id[4:], "V99", "W 150 × 13,0", 0.1, 0.148, -0.225
        o.e.pavimentos[0].vigas.append(viga)
        if com:
            o.base(diametro='2"', no_comprimento=2, espessura=25.0)
        o.lancar(lm.NO, o.diagonal.id, viga.id, prender=lm.SOLDADA, medidas=5.0, forma=lm.ENVOLVE)
        ponta = next(a[0] for i, a, _b, _n in o.a(lm.NO).cortes if i == o.diagonal.id)
        na_viga.append((max(x for x, z in o.contorno if abs(z - 225.0) < 0.05) - 1000 * ponta, ponta))
    (sem, antes), (com_placa, depois) = na_viga
    assert depois > antes + 0.05 and sem > 50.0 and com_placa == pytest.approx(sem, abs=0.1)
