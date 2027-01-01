"""MET.20z: a chapa de nó no pé do pilar e as nervuras ou travessas da placa de base não ocupam o mesmo lugar (D-4500).

Oráculos: as medidas dos perfis e das chapas, à mão. W 310 × 52,0: mesas de 167 × 13,2, alma de 7,6, h = 317. O topo da placa fica em 50 + 25 = 75 mm.
"""
import math
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from estructo.aco import conferencia_modelo as cf
from estructo.aco import fabricacao as fb
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lm

sys.path.insert(0, str(Path(__file__).parent))
from test_chapa_de_no_lancada_met20v import _Obra  # noqa: E402


def _obra(nervuras, *, no=True, primeiro="placa", eixo="x", da_base=(), do_no=()):
    o = _Obra()
    if eixo == "y":
        o.diagonal.fim = (0.0, 5.0, 4.0)
    passos = [lambda: o.base(nervuras=nervuras, **dict(da_base)), *([lambda: o.no(**dict(do_no))] if no else [])]
    for f in passos if primeiro == "placa" else passos[::-1]:
        f()
    return o


def _reforcos(o) -> dict:
    """chave → contorno (mm) das nervuras e travessas que há no modelo."""
    x, chapas = o.a(lm.BASE), {c.id: c for c in o.e.chapas_metalicas}
    return {k: [(round(1000 * a, 1), round(1000 * b, 1)) for a, b in chapas[i].contorno] for k, i in x.criadas.items() if k[:2] in ("NV", "TV")}


def _choques(o) -> list:
    minhas = {i for x in o.e.ligacoes_metalicas for i in x.criadas.values()}
    return [a for a in cf.conferir(o.e, minhas) if a.tipo == cf.SEM_CONTATO or a.tipo == cf.CHOQUE and minhas.issuperset(a.pecas)]


@pytest.mark.parametrize("primeiro", ("placa", "chapa de nó"))
@pytest.mark.parametrize(("nervuras", "eixo", "sai", "ficam"), (
    (lm.NA_ALMA, "x", "NVA", {"NVB"}), (lm.NAS_DUAS, "x", "NVA", {"NVB", "NVC", "NVD"}), (lm.NAS_MESAS, "y", "NVC", {"NVD"}), (lm.NAS_MESAS, "x", "", {"NVC", "NVD"})))
def test_a_nervura_do_lado_da_barra_da_lugar_a_chapa_de_no(primeiro, nervuras, eixo, sai, ficam):
    """A diagonal sai para +x, no plano da alma do outro lado, ou para +y, no da mesa: só a nervura desse lado sai, com a solda dela."""
    o = _obra(nervuras, primeiro=primeiro, eixo=eixo)
    assert set(_reforcos(o)) == ficam and not _choques(o)
    existem = {c.id for c in (*o.e.chapas_metalicas, *o.e.pilares, *o.e.barras_metalicas)}
    ids = set(o.a(lm.BASE).criadas.values())
    assert all(s.secundarias and existem.issuperset((s.principal, *s.secundarias)) for s in o.e.soldas_metalicas if s.id in ids)


def test_a_nervura_volta_quando_a_chapa_de_no_sai():
    inteira = _reforcos(_obra(lm.NA_ALMA, no=False))
    o = _obra(lm.NA_ALMA)
    x = o.a(lm.NO)
    o.fazer(cm.apagar(o.e, [x.id, *x.criadas.values()]))
    assert _reforcos(o) == inteira
    o.h.desfazer()
    assert set(_reforcos(o)) == {"NVB"} and len(o.na_placa) == 1


def test_a_nervura_acompanha_a_diagonal_que_muda_de_lado():
    """A diagonal passa para −x: a nervura da direita volta e sai a da esquerda, na mesma ação."""
    from copy import deepcopy
    o = _obra(lm.NA_ALMA)
    d = o.diagonal
    o.fazer(cm.Diferenca("Mover", o.e.id, (), (cm.Entrada(d.id, "BarraMetalica", "", antes=deepcopy(d), depois=replace(d, fim=(-6.0, 0.0, 4.0))),), ()))
    assert set(_reforcos(o)) == {"NVA"} and not _choques(o)


@pytest.mark.parametrize("primeiro", ("placa", "chapa de nó"))
def test_a_travessa_ganha_um_rasgo_para_a_chapa_de_no(primeiro):
    """A travessa vai de 83,5 a 96 mm do eixo. A borda de cima da chapa de nó passa por ali na reta entre dois cantos dela; o rasgo tem a espessura dela + 3 mm e vai 3 mm
    acima dela, de 5 em 5. O resto da travessa fica inteiro em cima."""
    o = _obra(lm.TRAVESSAS, primeiro=primeiro)
    inteira = _reforcos(_obra(lm.TRAVESSAS, no=False))
    com = _reforcos(o)
    assert set(com) == {"TVA", "TVB"} and com["TVB"] == inteira["TVB"]
    c = next(c for c in o.e.chapas_metalicas if c.id == o.a(lm.NO).criadas["CH"])
    (x0, z0), (x1, z1) = sorted(q for q in o.contorno if q[1] > 75.0 and q[0] < 300.0 and q[1] > 170.0)[:2]
    topo = z0 + (96.0 - x0) * (z1 - z0) / (x1 - x0) - 75.0
    alto = 5.0 * math.ceil((topo + 3.0) / 5.0)
    meia = (c.espessura + 3.0) / 2
    novos = set(com["TVA"]) - set(inteira["TVA"])
    assert novos == {(s * round(meia, 1), z) for s in (1, -1) for z in (0.0, alto)}
    assert max(z for _y, z in com["TVA"]) == 250.0 and not _choques(o)
    solda = next(s for s in o.e.soldas_metalicas if s.principal == c.id and s.id in o.a(lm.BASE).criadas.values())
    assert solda.secundarias == [o.a(lm.BASE).criadas["TVA"]]


def test_a_travessa_baixa_se_divide_em_duas():
    """Com 150 mm de altura sobrariam menos de 50 mm em cima da chapa de nó: a travessa vai em duas partes, uma de cada lado dela."""
    o = _obra(lm.TRAVESSAS, da_base={"h_nervura": 150.0})
    partes = [v for k, v in _reforcos(o).items() if k.startswith("TVA")]
    assert len(partes) == 2 and max(y for y, _z in partes[0]) * max(y for y, _z in partes[1]) < 0 and not _choques(o)
    x, criadas = o.a(lm.NO), o.a(lm.BASE).criadas
    soldas = {s.id: s for s in o.e.soldas_metalicas}
    das_partes = {i for k, i in criadas.items() if k.startswith("TVA")}
    assert all(das_partes <= set(soldas[criadas[k]].secundarias) for k in ("SN", "SP", "SGA1"))
    o.fazer(cm.apagar(o.e, [x.id, *x.criadas.values()]))
    assert set(_reforcos(o)) == {"TVA", "TVB"}


def test_refazer_nao_muda_nada():
    for nervuras in (lm.NA_ALMA, lm.TRAVESSAS):
        o = _obra(nervuras)
        ids = {x.id for x in o.e.ligacoes_metalicas}
        assert lm.mexidas(o.e, ids) == set()
        assert all(lm.mexidas(o.e, {i}) == set() for i in ids)
        assert lm.refazer(o.e, [o.pilar.id]) is None and lm.refazer(o.e, [o.diagonal.id]) is None


@pytest.mark.parametrize("nervuras", (lm.NA_ALMA, lm.TRAVESSAS))
def test_a_tipica_nao_atravessa_e_diz_o_que_fazer(nervuras):
    """A chapa que a prancha detalha sozinha não muda o modelo: não se põe em cima da nervura, e o aviso manda lançar a chapa de nó."""
    o = _obra(nervuras, no=False)
    f = fb.nos_da_fabricacao(o.e, o.p.criterios)
    assert all(n.apoios[0][0] != o.pilar.id for c in f.contraventamentos for n in c.nos if any(b.ident == o.diagonal.id for b in n.barras))
    assert "lance a chapa de nó" in f.sem_no["B12"]


def test_fora_do_plano_so_sai_a_nervura_que_ela_atravessa():
    """A diagonal a 37° em planta sai para +x e +y: a chapa de nó atravessa a nervura da direita e nem chega à da esquerda."""
    o = _Obra()
    o.diagonal.fim = (4.0, 3.0, 4.0)
    o.base(nervuras=lm.NA_ALMA)
    o.no()
    assert set(_reforcos(o)) == {"NVB"}


def test_a_barra_que_bate_na_travessa_avisa():
    """A diagonal de 2 por 6 m sobe por dentro da altura da travessa, 83,5 a 96 mm do eixo: em cima dela, a 325 mm, o tubo já vai a 108 mm. A de 6 por 4 passa por fora."""
    for fim, bate in (((2.0, 0.0, 6.0), True), ((6.0, 0.0, 4.0), False)):
        o = _Obra()
        o.diagonal.fim = fim
        o.base(nervuras=lm.TRAVESSAS)
        o.no()
        assert any("B12 bate na travessa" in a for a in gl.gerar(o.e, o.a(lm.BASE)).avisos) is bate


def _com_outra(o, fim):
    outra = next(b for b in o.e.barras_metalicas if b.id != o.diagonal.id and b.perfil == o.diagonal.perfil)
    outra.inicio, outra.fim = (0.0, 0.0, 0.0), fim
    return outra


@pytest.mark.parametrize("primeiro", ("placa", "chapas de nó"))
def test_duas_chapas_de_no_na_mesma_travessa_baixa(primeiro):
    """Diagonais para (5; ±2; 4): as chapas cruzam a travessa, a 90 mm do eixo, em y = ±36 mm, dentro da altura do pilar (±158,5). Três partes, cada chapa com as duas vizinhas."""
    o = _Obra()
    o.diagonal.fim = (5.0, 2.0, 4.0)
    outra = _com_outra(o, (5.0, -2.0, 4.0))
    passos = [lambda: o.base(nervuras=lm.TRAVESSAS, h_nervura=150.0), o.no, lambda: o.lancar(lm.NO, outra.id, prender=lm.SOLDADA, medidas=5.0)]
    for f in passos if primeiro == "placa" else (*passos[1:], passos[0]):
        f()
    criadas = o.a(lm.BASE).criadas
    partes = {i for k, i in criadas.items() if k.startswith("TVA")}
    soldas = {s.id: s for s in o.e.soldas_metalicas}
    assert len(partes) == 3 and not [a for a in _choques(o) if partes & set(a.pecas)]
    assert len(set(soldas[criadas["SGA1"]].secundarias)) == len(set(soldas[criadas["SGA2"]].secundarias)) == 2
    assert soldas[criadas["SGA1"]].principal != soldas[criadas["SGA2"]].principal
    meios = {i for i in partes if sum(i in soldas[criadas[k]].secundarias for k in ("SGA1", "SGA2")) == 2}
    assert len(meios) == 1


def test_a_ponta_que_so_tocaria_a_placa_nao_se_cria():
    """A 70° em planta a chapa de nó corta a travessa em y ≈ 90·2,8 = 252 mm, fora do pilar, que acaba em 158,5: de lá para fora sobraria um pedaço solto."""
    o = _Obra()
    o.diagonal.fim = (2.0, 5.6, 4.0)
    o.base(nervuras=lm.TRAVESSAS)
    o.no()
    (parte,) = [v for k, v in _reforcos(o).items() if k.startswith("TVA")]
    assert min(y for y, _z in parte) < -158.5 and 158.5 < max(y for y, _z in parte) < 252.0 + 50.0 and not _choques(o)


@pytest.mark.parametrize("nervuras", (lm.NA_ALMA, lm.NAS_DUAS, lm.TRAVESSAS))
def test_o_pilar_copiado_sem_a_chapa_de_no_leva_a_placa_inteira(nervuras):
    inteira = _reforcos(_obra(nervuras, no=False))
    o = _obra(nervuras)
    havia = {x.id for x in o.e.ligacoes_metalicas}
    o.fazer(cm.copiar(o.e, [o.pilar.id], 0.0, 20.0))
    (nova,) = [x for x in o.e.ligacoes_metalicas if x.id not in havia]
    chapas = {c.id: c for c in o.e.chapas_metalicas}
    assert {k: [(round(1000 * a, 1), round(1000 * b, 1)) for a, b in chapas[i].contorno] for k, i in nova.criadas.items() if k[:2] in ("NV", "TV")} == inteira
    assert not [k for k in nova.criadas if k[:2] == "SG"] and not _choques(o)


def test_o_comando_avisa_quando_a_placa_ja_estava():
    """Lançando a chapa de nó depois da placa, a tela mostra a chapa de nó: o que mudou na placa vai no aviso do comando, uma vez só."""
    o = _obra(lm.NA_ALMA, no=False)
    no = lm.LigacaoMetalica("CN1", lm.NO, [o.pilar.id, o.diagonal.id], {"prender": lm.SOLDADA, "medidas": 5.0})
    dif = lm.ajustar_ligacoes(o.e, lm.lancar(o.e, no))
    assert len(dif.avisos) == 1 and "nervura no lugar da chapa de nó CN1" in dif.avisos[0]
    o.h.executar(dif)
    no = o.a(lm.NO)
    assert lm.ajustar_ligacoes(o.e, lm.lancar(o.e, replace(no, parametros={**no.parametros, "espessura": 12.5}))).avisos == ()
    assert lm.ajustar_ligacoes(o.e, cm.copiar(o.e, [o.pilar.id, o.diagonal.id], 0.0, 20.0)).avisos == ()


def test_o_rasgo_abre_em_cima_quando_a_chapa_de_no_passa_alto():
    """Chapa de nó de 9,5 posta a mais de 50 mm da placa e até acima da travessa: o rasgo de 12,5 corta o alto dela, e embaixo ela fica inteira."""
    from copy import deepcopy
    o = _obra(lm.TRAVESSAS)
    c = next(c for c in o.e.chapas_metalicas if c.id == o.a(lm.NO).criadas["CH"])
    c.origem, c.u, c.v = (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)
    c.contorno = [(0.004, 0.225), (0.3, 0.225), (0.3, 0.6), (0.004, 0.6)]           # 150 mm acima do topo da placa
    f = gl.gerar(o.e, deepcopy(o.a(lm.BASE)))
    assert [k for k in f.chapas if k.startswith("TVA")] == ["TVA"]
    do_rasgo = [(round(1000 * a, 2), round(1000 * b, 1)) for a, b in f.chapas["TVA"].contorno if abs(a) < 0.02]
    meia = round((c.espessura + 3.0) / 2, 2)
    assert set(do_rasgo) == {(s * meia, z) for s in (1, -1) for z in (147.0, 250.0)}


def test_a_placa_que_ja_nao_se_gera_pode_ser_corrigida():
    """Placa de 100 × 100 posta direto nos parâmetros, como num arquivo antigo: o aviso não pode derrubar o comando que a corrige."""
    o = _obra(lm.NA_ALMA)
    b = o.a(lm.BASE)
    certos = dict(b.parametros)
    b.parametros.update(largura=100.0, comprimento=100.0)
    with pytest.raises(lm.LigacaoInvalida):
        gl.gerar(o.e, b)
    o.fazer(lm.lancar(o.e, replace(b, parametros=certos)))
    assert set(_reforcos(o)) == {"NVB"} and not o.a(lm.BASE).problema


@pytest.mark.parametrize("primeiro", ("placa", "chapa de nó"))
@pytest.mark.parametrize(("do_no", "soldada"), (({}, True), ({"na_base": False}, False), ({"forma": lm.RETANGULAR}, True), ({"forma": lm.RETANGULAR, "na_base": False}, False)))
def test_o_aviso_so_diz_que_a_chapa_prende_o_pilar_quando_ela_se_solda_na_placa(do_no, soldada, primeiro):
    """MET.20ze: nos dois casos a nervura sai, porque a chapa de nó ocupa o plano dela. Só a soldada na placa de base faz as vezes da nervura."""
    from copy import deepcopy
    o = _obra(lm.NA_ALMA, do_no=do_no, primeiro=primeiro)
    assert set(_reforcos(o)) == {"NVB"} and bool(o.na_placa) is soldada and not _choques(o)
    (aviso,) = gl.gerar(o.e, deepcopy(o.a(lm.BASE))).do_no
    assert "nervura no lugar da chapa de nó CN1 não se cria" in aviso
    assert ("prende o pilar à placa" in aviso) is soldada and ("não se solda na placa de base" in aviso) is not soldada


def test_o_comando_que_desmarca_a_solda_na_placa_avisa():
    """Desmarcar «Soldar na placa de base» deixa a base sem reforço daquele lado: o comando diz na hora, e ao remarcar diz que ela prende de novo."""
    o = _obra(lm.NA_ALMA)
    no = o.a(lm.NO)
    dif = lm.ajustar_ligacoes(o.e, lm.lancar(o.e, replace(no, parametros={**no.parametros, "na_base": False})))
    assert len(dif.avisos) == 1 and "não se solda na placa de base" in dif.avisos[0]
    o.h.executar(dif)
    no = o.a(lm.NO)
    (volta,) = lm.ajustar_ligacoes(o.e, lm.lancar(o.e, replace(no, parametros={**no.parametros, "na_base": True}))).avisos
    assert "prende o pilar à placa" in volta


@pytest.mark.parametrize("primeiro", ("alta", "baixa"))
def test_com_duas_chapas_de_no_no_lugar_da_nervura_vale_a_soldada_na_placa(primeiro):
    """Duas diagonais paralelas, a segunda 350 mm acima: só a chapa de nó de baixo chega à placa. O aviso é o dela, seja qual for a ordem de lançamento."""
    from copy import deepcopy
    o = _obra(lm.NA_ALMA, no=False, da_base={"h_nervura": 450.0})
    alta = next(b for b in o.e.barras_metalicas if b.id != o.diagonal.id and b.perfil == o.diagonal.perfil)
    alta.inicio, alta.fim = (0.0, 0.0, 0.35), (6.0, 0.0, 4.35)
    avisos = []
    for b in (alta, o.diagonal) if primeiro == "alta" else (o.diagonal, alta):
        dif = lm.ajustar_ligacoes(o.e, lm.lancar(o.e, lm.LigacaoMetalica(lm.proximo_nome(o.e, lm.NO), lm.NO, [o.pilar.id, b.id], {"prender": lm.SOLDADA, "medidas": 5.0})))
        avisos.append([a for a in dif.avisos if "nervura" in a])
        o.h.executar(dif)
    soldadas = {x.nome: "SP" in x.criadas for x in o.e.ligacoes_metalicas if x.tipo == lm.NO}
    baixa = "CN2" if primeiro == "alta" else "CN1"
    assert soldadas == {n: n == baixa for n in ("CN1", "CN2")} and set(_reforcos(o)) == {"NVB"}
    (aviso,) = gl.gerar(o.e, deepcopy(o.a(lm.BASE))).do_no
    assert baixa in aviso and "prende o pilar à placa" in aviso
    assert ["não se solda" in a for x in avisos for a in x] == ([True, False] if primeiro == "alta" else [False])
