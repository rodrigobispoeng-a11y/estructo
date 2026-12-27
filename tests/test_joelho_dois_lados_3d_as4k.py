"""AS.4k: o joelho com viga dos dois lados do pilar no 3D e nas ligações do projeto (D-3697).

Oráculos à mão, no pórtico de dois vãos de `test_joelho_e_cumeeira_as4h`: pilares em x = 0, 20 e 40 m até z = 6 m, vigas a subir 1 m em 10 m dos dois lados do pilar C2.
"""
from __future__ import annotations

import copy
import math
from dataclasses import replace

import numpy as np
import pytest
from test_joelho_e_cumeeira_as4h import VIGA, H, S, V, W, Y, _encostar, cantos, chapa, ponta, portico
from test_ligacoes_do_projeto_met29 import dimensionada, do_projeto, importar, macro

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp

VAR = "IV 600/300 × 200 × 8 × 12,5"
PILAR = "W 460 × 74,0"


def dois_vaos(coluna=W, viga=W, outra=None, sobe=S, desce=0.0):
    """Com um terceiro trecho de viga, V3, a sair de C2 para x = 30 com a ponta `sobe` m acima; no nó, ela chega `desce` m abaixo da outra."""
    g = portico(coluna, viga)
    b = bm.BarraMetalica("V3", inicio=(2 * V, Y, H - desce), fim=(3 * V, Y, H - desce + sobe), perfil=outra or viga, funcao="Viga de cobertura")
    c = bm.BarraMetalica("C3", inicio=(4 * V, Y, 0.0), fim=(4 * V, Y, H), perfil=coluna, funcao="Pilar", angulo=g.C1.angulo)
    d = bm.BarraMetalica("V4", inicio=(4 * V, Y, H), fim=(3 * V, Y, H + S), perfil=viga, funcao="Viga de cobertura")
    g.e.barras_metalicas += [b, c, d]
    g.V3, g.C3, g.V4 = b, c, d
    for x in (g.V2, b) if "IV" in viga else ():
        _encostar(x, np.array((0.0, 0.0, 1.0)))
    return g


def comando(g, dif):
    """Como a janela principal: o comando com as ligações vizinhas ajustadas, num Ctrl+Z só."""
    g.h.executar(lgm.ajustar_ligacoes(g.e, dif))


def por(g, viga, **valores):
    from estructo.geometria import ligacoes_metalicas as gl
    novas = gl.candidatas(g.e, lgm.JOELHO, [viga.id, g.C2.id], valores)
    comando(g, lgm.lancar(g.e, novas))
    return next(x for x in g.e.ligacoes_metalicas if x.id == novas[0].id)


def de(g, x, sigla):
    return [chapa(g, x, k) for k in x.criadas if k.startswith(sigla)]


# --- o 3D ---------------------------------------------------------------------------------------------------------------
def test_dois_joelhos_sao_um_espelho_e_dividem_os_enrijecedores():
    g = dois_vaos()
    a = por(g, g.V2)
    sozinha = {k: cantos(chapa(g, a, k)) for k in a.criadas if k.startswith("CH")}
    b = por(g, g.V3)
    a = next(x for x in g.e.ligacoes_metalicas if x.id == a.id)
    assert not a.problema and not b.problema
    ca, cb = (cantos(chapa(g, x, "CH")) for x in (a, b))
    assert np.array(sorted(map(tuple, np.round(ca, 6)))) == pytest.approx(np.array(sorted(map(tuple, np.round(sozinha["CH"], 6)))))          # a que já estava não se mexe
    espelho = np.round(cb * [-1, 1, 1] + [4 * V, 0, 0], 6)
    assert np.array(sorted(map(tuple, espelho))) == pytest.approx(np.array(sorted(map(tuple, np.round(ca, 6)))), abs=1e-5)
    # os quatro enrijecedores e a chapa de fechamento são do pilar, e só a primeira os tem
    assert len(de(g, a, "EN")) == 4 and len(de(g, a, "TP")) == 1 and not de(g, b, "EN") and not de(g, b, "TP")
    v = ponta(g, g.V3, (2 * V, Y, H))
    assert v[:, 0].min() == pytest.approx(2 * V + 0.155 + chapa(g, b, "CH").espessura / 1000, abs=1e-6)
    topo = ponta(g, g.C2, (2 * V, Y, H))
    assert np.ptp(topo[:, 2]) < 1e-6 and topo[:, 2].max() > ca[:, 2].max()


def test_apagar_uma_devolve_a_outra_como_era():
    g = dois_vaos()
    a, b = por(g, g.V2), por(g, g.V3)
    assert a.id != b.id
    comando(g, cm.apagar(g.e, [b.id]))
    resta, = g.e.ligacoes_metalicas
    assert not resta.problema and len(de(g, resta, "EN")) == 4 and len(de(g, resta, "TP")) == 1


def test_agua_que_segue_pelo_pilar_no_3d():
    """V3 desce 1 m em 10 m: as faces de cima das duas ficam na mesma reta, e os enrijecedores são os mesmos dois pares, inclinados."""
    g = dois_vaos(sobe=-S)
    g.V2.fim = (V, Y, H + S)
    a, b = por(g, g.V2), por(g, g.V3)
    assert not a.problema and not b.problema and not de(g, b, "EN")
    en = de(g, next(x for x in g.e.ligacoes_metalicas if x.id == a.id), "EN")
    assert len(en) == 4
    for c in en:
        q = cantos(c)
        assert q[q[:, 0] > 2 * V][:, 2].max() < q[q[:, 0] < 2 * V][:, 2].max()          # descem com a água


def test_vigas_de_altura_variavel_no_3d():
    """As mesas de fora correm em z = 6 + |x − 20| / 10, a altura no esquadro é 800 mm no canto."""
    g = dois_vaos(PILAR, VIGA)
    a, b = por(g, g.V2), por(g, g.V3)
    assert not a.problema and not b.problema
    for x, viga, lado in ((a, g.V2, -1), (b, g.V3, 1)):
        c, v = cantos(chapa(g, x, "CH")), ponta(g, viga, (2 * V, Y, H))
        face = 0.457 / 2 + chapa(g, x, "CH").espessura / 1000
        assert np.abs(v[:, 0] - 2 * V) == pytest.approx(np.full(len(v), face), abs=1e-6)
        assert v[:, 2].max() == pytest.approx(H + 0.1 * face, abs=1e-5) and lado * (c[:, 0].mean() - 2 * V) > 0


def test_a_diagonal_e_de_uma_so():
    g = dois_vaos()
    por(g, g.V2)
    b = por(g, g.V3, diagonal=True)
    assert len(de(g, b, "ED")) == 2 and len(de(g, b, "EN")) == 4         # quem tem a diagonal fica com as peças do pilar
    assert not de(g, g.e.ligacoes_metalicas[0], "EN")
    with pytest.raises(cm.ComandoRecusado, match="uma diagonal só"):
        x = g.e.ligacoes_metalicas[0]
        lgm.lancar(g.e, replace(x, parametros={**x.parametros, "diagonal": True}))


def test_nada_se_repete_e_nada_muda_ao_reler():
    g = dois_vaos(outra="W 360 × 44,6")
    a, b = por(g, g.V2), por(g, g.V3)
    assert not lgm.mexidas(g.e, {a.id, b.id})
    assert lgm.refazer(g.e, [g.C2.id]) is None
    ids = [i for x in g.e.ligacoes_metalicas for i in x.criadas.values()]
    assert len(ids) == len(set(ids))


def _ligacao(g, x):
    return next(y for y in g.e.ligacoes_metalicas if y.id == x.id)


def _trocar(g, lista, ident, **valores):
    antes = next(x for x in getattr(g.e, lista) if x.id == ident)
    depois = copy.deepcopy(antes)
    for k, v in valores.items():
        setattr(depois, k, v)
    comando(g, cm.Diferenca("Mudar", g.e.id, alterados=(cm.Entrada(ident, type(antes).__name__, "", antes=copy.deepcopy(antes), depois=depois),)))


def _estado(g):
    return copy.deepcopy([getattr(g.e, c) for c in ("ligacoes_metalicas", "chapas_metalicas", "parafusos_metalicos", "soldas_metalicas") if hasattr(g.e, c)])


def _pecas(g, x):
    return sorted(k for k in _ligacao(g, x).criadas)


def test_o_joelho_novo_nao_refaz_as_outras_ligacoes_da_viga_e_do_pilar():
    """O que foi mudado à mão na cumeeira e na base não se perde ao criar o joelho."""
    from estructo.geometria import ligacoes_metalicas as gl
    g = dois_vaos()
    feitas = []
    for tipo, ids in ((lgm.CUMEEIRA, [g.V1.id, g.V2.id]), (lgm.BASE, [g.C2.id])):
        novas = gl.candidatas(g.e, tipo, ids, {})
        comando(g, lgm.lancar(g.e, novas))
        feitas.append(_ligacao(g, novas[0]))
    chapas = {i for x in feitas for i in x.criadas.values()} & {c.id for c in g.e.chapas_metalicas}
    assert chapas
    for i in chapas:
        _trocar(g, "chapas_metalicas", i, espessura=44.0)
    por(g, g.V2)
    por(g, g.V3)
    assert {c.espessura for c in g.e.chapas_metalicas if c.id in chapas} == {44.0}


@pytest.mark.parametrize("sobe", [9.0, 8.4])
def test_o_joelho_que_deixa_de_caber_nao_estraga_o_do_outro_lado(sobe):
    """V3 fica íngreme demais: só o joelho dela sai, e o de V2 volta a ser o de uma viga só."""
    g = dois_vaos()
    a = por(g, g.V2)
    so = _pecas(g, a)
    b = por(g, g.V3)
    juntas = _estado(g)
    _trocar(g, "barras_metalicas", g.V3.id, fim=(2.5 * V, Y, H + sobe))
    assert not _ligacao(g, a).problema and _pecas(g, a) == so
    assert _ligacao(g, b).problema and not _pecas(g, b)
    depois = _estado(g)
    g.h.desfazer()
    assert _estado(g) == juntas
    g.h.refazer()
    assert _estado(g) == depois
    _trocar(g, "barras_metalicas", g.V3.id, fim=g.V3.fim)
    _trocar(g, "barras_metalicas", g.V3.id, fim=(3 * V, Y, H + S))
    assert not _ligacao(g, a).problema and not _ligacao(g, b).problema and _pecas(g, b)          # e voltam a se montar juntos


def test_no_conflito_entre_os_dois_fica_o_primeiro_e_o_motivo_diz_com_quem():
    """V3 desce 0,30 m: o enrijecedor de baixo de uma cai em cima do da outra."""
    g = dois_vaos()
    a, b = por(g, g.V2), por(g, g.V3)
    _trocar(g, "barras_metalicas", g.V3.id, inicio=(2 * V, Y, H - 0.30), fim=(3 * V, Y, H + S - 0.30))
    assert not _ligacao(g, a).problema and _pecas(g, a)
    assert not _pecas(g, b) and f"junto de {a.nome}, do outro lado do pilar" in _ligacao(g, b).problema
    assert not lgm.mexidas(g.e, {a.id, b.id}) and lgm.refazer(g.e, [g.C2.id]) is None


def test_criar_as_duas_de_uma_vez_deixa_de_fora_so_a_que_nao_cabe():
    from estructo.geometria import ligacoes_metalicas as gl
    g = dois_vaos()
    novas = [gl.candidatas(g.e, lgm.JOELHO, [v.id, g.C2.id], {})[0] for v in (g.V2, g.V3)]
    novas[1].nome = "JO2"
    g.V3.fim = (2.5 * V, Y, H + 9.0)
    puladas = []
    comando(g, lgm.lancar(g.e, novas, puladas=puladas))
    assert [q.id for q in puladas] == [novas[1].id] and [x.id for x in g.e.ligacoes_metalicas] == [novas[0].id]


def _mais_uma(g, nome, lado, nivel):
    """Outra viga em C2, com o nó em z = `nivel`."""
    b = bm.BarraMetalica(nome, inicio=(2 * V, Y, nivel), fim=(2 * V + lado * V, Y, nivel + S), perfil=W, funcao="Viga de cobertura")
    g.e.barras_metalicas.append(b)
    return b


@pytest.mark.parametrize("niveis", [(0.0, -0.5), (0.4, -0.4), (-0.6, 0.1)])
def test_a_terceira_viga_no_mesmo_trecho_e_recusada_e_as_duas_ficam_como_estao(niveis):
    g = dois_vaos()
    x1, x2 = (_mais_uma(g, f"X{k}", 1, H + z) for k, z in enumerate(niveis, 1))
    a = por(g, g.V2)
    por(g, x1)
    antes = _estado(g)
    with pytest.raises(cm.ComandoRecusado, match="mais de duas vigas neste trecho"):
        por(g, x2)
    assert _estado(g) == antes and not _ligacao(g, a).problema and lgm.refazer(g.e, [g.C2.id]) is None


def test_o_joelho_de_outro_nivel_do_pilar_nao_se_refaz():
    g = dois_vaos()
    baixo = por(g, _mais_uma(g, "B1", -1, 3.0))
    ch = baixo.criadas["CH"]
    _trocar(g, "chapas_metalicas", ch, espessura=44.0)
    por(g, g.V2)
    por(g, g.V3)
    assert next(c.espessura for c in g.e.chapas_metalicas if c.id == ch) == 44.0


def test_a_viga_que_sai_da_frente_devolve_as_pecas_do_pilar():
    """V3 desce 3 m: já não divide o painel com V2, e cada joelho volta a ter os seus enrijecedores."""
    g = dois_vaos()
    a, b = por(g, g.V2), por(g, g.V3)
    _trocar(g, "barras_metalicas", g.V3.id, inicio=(2 * V, Y, H - 3.0), fim=(3 * V, Y, H + S - 3.0))
    a, b = _ligacao(g, a), _ligacao(g, b)
    assert not a.problema and not b.problema and len(de(g, a, "EN")) == len(de(g, b, "EN")) == 4
    assert lgm.refazer(g.e, [g.C2.id]) is None


def test_a_mestre_muda_mesmo_com_a_escrava_do_outro_lado_sem_caber():
    g = dois_vaos()
    a, b = por(g, g.V2), por(g, g.V3)
    _trocar(g, "ligacoes_metalicas", b.id, mestre=a.id)
    _trocar(g, "barras_metalicas", g.V3.id, fim=(2.5 * V, Y, H + 9.0))
    a = _ligacao(g, a)
    comando(g, lgm.lancar(g.e, replace(a, parametros={**a.parametros, "espessura": 25.0})))
    a, b = _ligacao(g, a), _ligacao(g, b)
    assert not a.problema and chapa(g, a, "CH").espessura == 25.0 and len(de(g, a, "EN")) == 4
    assert "mais de 60°" in b.problema and not b.criadas and b.parametros["espessura"] == 25.0


@pytest.mark.parametrize("desce, valores", [(0.1, {"sobra_cima": 80.0}), (-0.25, {})])
def test_o_joelho_novo_que_bateria_nos_parafusos_do_antigo_e_recusado(desce, valores):
    g = dois_vaos(desce=desce)
    a = por(g, g.V2, **valores)
    antes = _estado(g)
    with pytest.raises(cm.ComandoRecusado, match=f"{a.nome}, do outro lado do pilar, deixaria de caber: a cabeça ou a porca"):
        por(g, g.V3)
    assert _estado(g) == antes


def test_mudar_o_que_esta_de_fora_nao_tira_o_que_esta_bom():
    g = dois_vaos()
    a, b = por(g, g.V2), por(g, g.V3)
    _trocar(g, "barras_metalicas", g.V3.id, inicio=(2 * V, Y, H - 0.30), fim=(3 * V, Y, H + S - 0.30))
    assert _ligacao(g, b).problema
    try:
        comando(g, lgm.lancar(g.e, replace(_ligacao(g, b), parametros={**b.parametros, "espessura": 25.0})))
    except cm.ComandoRecusado:
        pass
    assert not _ligacao(g, a).problema and _pecas(g, a) and lgm.refazer(g.e, [g.C2.id]) is None


def test_a_escrava_mais_antiga_sai_e_continua_fora_quando_a_mestre_muda():
    """A escrava vem antes na lista: refazer depois não troca uma pela outra."""
    g = dois_vaos()
    a, b = por(g, g.V2), por(g, g.V3)
    _trocar(g, "ligacoes_metalicas", a.id, mestre=b.id)
    b = _ligacao(g, b)
    comando(g, lgm.lancar(g.e, replace(b, parametros={**b.parametros, "diagonal": True})))
    assert not _ligacao(g, b).problema and len(de(g, _ligacao(g, b), "ED")) == 2
    assert "uma diagonal só" in _ligacao(g, a).problema and not _ligacao(g, a).criadas
    assert lgm.refazer(g.e, [g.C2.id]) is None


@pytest.mark.parametrize("semente", [36, 209, 600, 627])
def test_acoes_ao_acaso_no_mesmo_pilar(semente):
    """Confere em cada passo: recusa não muda nada, refazer não muda nada, nenhuma peça repetida (`tools/bench/sortear_joelhos.py`)."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "bench"))
    try:
        from sortear_joelhos import sortear
    finally:
        sys.path.pop(0)
    acoes, defeito = sortear(semente)
    assert acoes and not defeito, acoes


# --- o projeto ----------------------------------------------------------------------------------------------------------
def do_pilar(g):
    return [x for x in lp.lugares(g.e) if x.no == lgp.JOELHO and x.pecas[1] == g.C2.id]


def leitura(g, resolver=False):
    esforcos = lp.Esforcos(g.projeto, g.e, portico_resolvido(g.projeto, g.e, "teste", extras=False)) if resolver else None
    return lj.Leitura(g.projeto, g.e, lp.lugares(g.e), esforcos, "m1")


def test_as_iguais_dividem_o_mesmo_detalhe():
    g = dois_vaos()
    a, b = do_pilar(g)
    assert a.calculavel and b.calculavel and a.forma == b.forma and lp.lados([a, b]) == ({a.pecas: 0, b.pecas: 0}, None)
    x = lj.nova(leitura(g, True), [a, b])
    p = gd.ler(x.entrada)
    assert not x.dois_detalhes and p.outra is not None and set(p.outra.casos) == set(p.casos)
    # carga e geometria simétricas em volta do pilar do meio: os dois momentos são quase iguais
    k = max(p.casos, key=lambda c: abs(p.casos[c][4]))
    assert p.outra.casos[k][4] == pytest.approx(p.casos[k][4], rel=0.25)
    lt.montar(p)


def test_a_que_desce_entra_com_o_detalhe_dela():
    g = dois_vaos(sobe=-S)
    a, b = do_pilar(g)
    x = lj.nova(leitura(g), [a, b])
    p, lado = gd.ler(x.entrada), {tuple(q.pecas): q.lado for q in x.lugares}
    t = math.degrees(math.atan(S / V))
    assert lado == {(g.V2.id, g.C2.id): 0, (g.V3.id, g.C2.id): 1}
    assert (p.portico.angulo, p.outra.portico.angulo) == pytest.approx((t, -t), abs=1e-3)
    assert p.outra.desnivel == pytest.approx(0.1 * 310, abs=0.1)          # a água atravessa os 310 mm do pilar


def test_o_calculado_vai_ao_3d_igual():
    g = dois_vaos(PILAR, VIGA, outra=VIGA, sobe=-S)
    a, b = do_pilar(g)
    novo = lj.nova(leitura(g), [a, b])
    p = gd.ler(novo.entrada)
    p.t_chapa, p.outra.t_chapa = 19.0, 16.0
    x = dimensionada(g, p, [a.pecas, b.pecas])
    x.lugares = novo.lugares
    assert il.situacao(g.e, x).nome == il.PRONTA and not il.situacao(g.e, x).motivo
    r = importar(g)
    assert not r.fora and r.lugares == 2
    x = do_projeto(g, x.id)
    assert {q.lado: chapa(g, macro(g, x, k), "CH").espessura for k, q in enumerate(x.lugares)} == {0: 19.0, 1: 16.0}
    assert il.situacao(g.e, x).nome == il.NO_3D
    # as peças do 3D são as do cálculo: as mesmas chapas, com as mesmas áreas
    calc = lt.montar(p)
    area = lambda q: sum(0.5 * np.linalg.norm(sum(np.cross(v[i] - v[0], v[i + 1] - v[0]) for i in range(1, len(v) - 1))) for v in q.poligonos)  # noqa: E731
    from shapely.geometry import Polygon
    no_3d = sorted(Polygon(chapa(g, m, k).contorno).area for m in (macro(g, x, 0), macro(g, x, 1)) for k in m.criadas if k.startswith(("CH", "EN", "TP")))
    assert no_3d == pytest.approx(sorted(area(q) for q in calc.pecas if q.nome.startswith(("Chapa", "Enrijecedor"))), rel=2e-3)


def test_o_modelo_que_muda_desatualiza_os_dois_lados():
    g = dois_vaos(sobe=-S)
    a, b = do_pilar(g)
    novo = lj.nova(leitura(g), [a, b])
    p = gd.ler(novo.entrada)
    x = dimensionada(g, p, [a.pecas, b.pecas])
    x.lugares = novo.lugares
    g.V3.fim = (3 * V, Y, H - 1.5 * S)
    s = il.situacao(g.e, x)
    assert s.nome == il.DESATUALIZADA and "inclinação" in s.motivo
    y = lj.reler(leitura(g), x)
    assert gd.ler(y.entrada).outra.portico.angulo == pytest.approx(-math.degrees(math.atan(0.15)), abs=1e-3) and y.dois_detalhes


def test_grupos_e_separar():
    g = dois_vaos(sobe=-S)
    novas, _saem = lj.sugerir_grupos(leitura(g))
    x = next(x for x in novas if x.dois_detalhes)
    assert {tuple(q.pecas) for q in x.lugares} == {(g.V2.id, g.C2.id), (g.V3.id, g.C2.id)}
    ficou, saiu = lj.separar(leitura(g), x, [[g.V3.id, g.C2.id]])
    q = gd.ler(saiu.entrada)
    assert q.outra is None and q.portico.angulo == pytest.approx(-math.degrees(math.atan(0.1)), abs=1e-3) and gd.ler(ficou.entrada).outra is None
    assert lj.falta_o_outro_lado(leitura(g), ficou)


def test_viga_de_outra_ligacao_do_outro_lado_continua_com_o_motivo():
    g = dois_vaos(sobe=0.0)
    achados = {x.pecas: x for x in lp.lugares(g.e)}
    assert "outra viga" in achados[g.V2.id, g.C2.id].motivo


def test_tres_vigas_no_mesmo_painel_ficam_com_o_motivo():
    g = dois_vaos()
    g.e.barras_metalicas.append(bm.BarraMetalica("V5", inicio=(2 * V, Y, H - 0.5), fim=(3 * V, Y, H - 0.5 + S), perfil=W, funcao="Viga de cobertura"))
    assert all("mais de duas" in x.motivo for x in lp.lugares(g.e) if x.quadro is not None and x.pecas[1] == g.C2.id)
