"""MET.38f3: a diagonal da alma do joelho vai com penetração total nas pontas em bisel e filete na alma, e o painel conta a ponta que os chanfros deixam.

Contas à mão com a diagonal do HP 250 × 62,0 de `test_reforco_da_alma_met25g` (110 × 12,5 mm, 53,2° com a horizontal) e com a do joelho da biblioteca.
"""
from __future__ import annotations

import itertools
import math

import numpy as np
import pytest
from test_alma_do_pilar_met25f import _paineis
from test_joelho_dois_lados_3d_as4k import dois_vaos, por
from test_joelho_e_cumeeira_as4h import portico
from test_macros_que_faltam_met38f import ligar
from test_reforco_da_alma_met25g import BRACO, FILETE, VAO, A, _chi, _no
from test_soldas_do_modelo_met25b import _no_portico, _ret, _soldar

from estructo.aco import ligacao_tipos as lt
from estructo.aco import ponta_inclinada as pi
from estructo.aplicacoes import alma_do_pilar as ap
from estructo.aplicacoes import diagonal_do_painel as dp
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.aplicacoes import soldas_no_desenho as sd
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps

CORTE = 25.0                                                              # mm, o chanfro dos dois cantos da alma
Z = 3.5


@pytest.fixture(scope="module")
def joelho():
    return ligar("joelho-reforco-diagonal")


def _das_diagonais(e, x):
    diagonais = {i for k, i in x.criadas.items() if k in ("ED1", "ED2")}
    return diagonais, [s for s in e.soldas_metalicas if diagonais & set(s.ids)]


def test_a_macro_lanca_penetracao_total_nas_pontas_e_filete_na_alma(joelho):
    e, x, ids, _h = joelho
    pilar, (diagonais, soldas) = ids[0], _das_diagonais(e, x)
    assert len(diagonais) == 2
    for d in diagonais:
        dela = [s for s in soldas if d in s.ids]
        no_pilar = [s for s in dela if pilar in s.ids]
        assert sorted(s.tipo for s in no_pilar) == sorted((ps.TOTAL, ps.FILETE))
        [no_enrijecedor] = [s for s in dela if pilar not in s.ids]
        assert no_enrijecedor.tipo == ps.TOTAL and no_enrijecedor.perna == 0.0
    # os enrijecedores continuam só com filete
    outras = [s for s in e.soldas_metalicas if s.tipo == ps.TOTAL and not diagonais & set(s.ids)]
    assert not outras


def test_cada_solda_se_desenha_no_lugar_dela(joelho):
    e, x, ids, _h = joelho
    diagonais, _soldas = _das_diagonais(e, x)
    vistas = {(v.tipo, v.par): v for v in sd.da_ligacao(e, x)}
    d = next(iter(sorted(diagonais)))
    c = next(c for c in e.chapas_metalicas if c.id == d)
    ponta = next(math.dist(c.contorno[k], c.contorno[(k + 1) % len(c.contorno)]) for k, _g in c.biseis)
    todas = [v for v in vistas.values() if v.tipo == ps.TOTAL and d in v.par and ids[0] not in v.par]
    assert todas and all(math.dist(*linha) == pytest.approx(ponta, rel=0.06) for v in todas for linha in v.linhas)
    # o filete corre ao longo da alma: vertical e horizontal ao mesmo tempo, no plano dela
    do_pilar = [v for v in sd.da_peca(e, d) if v.tipo == ps.FILETE and ids[0] in v.par]
    [f] = do_pilar
    inclinadas = [linha for linha in f.linhas if abs(linha[0][0] - linha[1][0]) > 0.05 and abs(linha[0][2] - linha[1][2]) > 0.05]
    assert inclinadas


def test_as_pontas_que_o_painel_conta_sao_as_do_contorno(joelho):
    """Cada ponta: largura menos o chanfro × espessura × fy/1,10; a alma, dois filetes de 5·√2 mm no trecho reto."""
    e, x, ids, h = joelho
    v = sm.Verificador(h.projeto, e)
    d = x.criadas["ED1"]
    c = next(c for c in e.chapas_metalicas if c.id == d)
    [q], pilar = v.prismas[d], v.prismas[ids[0]][0]
    larguras = [1000 * math.dist(c.contorno[k], c.contorno[(k + 1) % len(c.contorno)]) for k, _g in c.biseis]
    fy = min(v.aco(q).fy, v.aco(pilar).fy)
    a, b = dp.pontas(v, pilar, q)
    assert sorted((a, b)) == pytest.approx(sorted(larg * c.espessura * fy / 1.10 / 1000 for larg in larguras), rel=1e-3)


# --- no painel ----------------------------------------------------------------------------------------------------------
def _em_bisel(g, pilar, soldas, corte=CORTE, t=12.5, b=0.110, lados=(1, -1), z=Z):
    """O par de diagonais com os dois cantos da alma cortados e as pontas rentes às mesas. `soldas`: (tipo, perna) de cada uma."""
    L = math.hypot(VAO, BRACO)
    graus = math.degrees(math.acos(VAO / L))
    for k in lados:
        c = _ret(f"D{k}", (0.0, k * (0.00525 + b / 2), z), (0.0, 1.0, 0.0), (VAO / L, 0.0, BRACO / L), b, L, t)
        q, y, h = corte / 1000, b / 2, L / 2
        contorno = [(-y, q - h), (q - y, -h), (y, -h), (y, h), (q - y, h), (-y, h - q)]      # a alma em x = −b/2
        c.contorno, c.aco = contorno if k > 0 else [(-m, n) for m, n in reversed(contorno)], A.nome
        lados = [j for j, (m, n) in enumerate(zip(c.contorno, (*c.contorno[1:], c.contorno[0]))) if abs(m[1] - n[1]) < 1e-9]
        for sinais in itertools.product((1, -1), repeat=2):               # o sinal que deixa cada ponta rente à mesa dela
            c.biseis = [(j, x * graus) for j, x in zip(lados, sinais)]
            if len(pi.regioes(pa.prismas(g.e, {pilar.id})[0], pa.da_chapa(c))) == 2:
                break
        else:
            raise AssertionError("a ponta não encosta nas mesas")
        g.e.chapas_metalicas.append(c)
        for tipo, perna in soldas:
            _soldar(g, pilar.id, c.id, perna=perna, lados=ps.DOIS_LADOS)
            g.e.soldas_metalicas[-1].tipo = tipo


def _nc():
    b, t, L = 110, 12.5, 1000 * math.hypot(VAO, BRACO)
    return _chi(b * t, t * (115.25 ** 3 - 5.25 ** 3) / 3, 0.75 * L) * b * t * 345 / 1.1 / 1000


COS = VAO / math.hypot(VAO, BRACO)


def test_so_a_penetracao_total_leva_o_que_o_chanfro_deixa():
    g, _b, pilar = _no()
    _em_bisel(g, pilar, [(ps.TOTAL, 0.0)])
    [x] = _paineis(g)
    ponta = (110 - 25) * 12.5 * 345 / 1.10 / 1000                         # 333,2 kN, menos que a chapa comprimida
    assert ponta < _nc()
    assert x.reforcos[0].nome == ap.DIAGONAL and x.reforcos[0].vrd == pytest.approx(2 * ponta * COS, rel=2e-3)


def test_o_filete_da_alma_soma_metade_de_cada_lado():
    g, _b, pilar = _no()
    _em_bisel(g, pilar, [(ps.TOTAL, 0.0), (ps.FILETE, 3.0)], corte=60.0)
    [x] = _paineis(g)
    ponta = 50 * 12.5 * 345 / 1.10 / 1000                                 # 196,0 kN
    r = x.reforcos[0].vrd / (2 * COS)
    # dois cordões de 3 mm, com o trecho reto da alma menos os cantos: entre 0,20 e 0,31 m, e metade deles de cada lado
    assert ponta + 3 * FILETE * 0.20 < r < ponta + 3 * FILETE * 0.31 < _nc()


def test_so_com_filete_a_diagonal_em_bisel_nao_conta():
    g, _b, pilar = _no()
    _em_bisel(g, pilar, [(ps.FILETE, 8.0)])
    [x] = _paineis(g)
    assert "penetração total" in x.reforcos[0].motivo


def test_duas_penetracoes_totais_na_mesma_ponta_valem_uma():
    vrd = []
    for soldas in ([(ps.TOTAL, 0.0)], [(ps.TOTAL, 0.0)] * 2):
        g, _b, pilar = _no()
        _em_bisel(g, pilar, soldas, corte=60.0)
        [x] = _paineis(g)
        vrd.append(x.reforcos[0].vrd)
    assert vrd[0] == pytest.approx(2 * 50 * 12.5 * 345 / 1.10 / 1000 * COS, rel=2e-3) and vrd[1] == pytest.approx(vrd[0])


# --- o que a solda diz --------------------------------------------------------------------------------------------------
AS_DUAS = [(ps.TOTAL, 0.0), (ps.FILETE, 6.0)]


def _ditas(g):
    return {(f.situacao, f.motivo) for f in _no_portico(g).todas_as_soldas()}


def test_a_solda_aponta_para_o_quadro_que_conta_a_diagonal():
    g, _b, pilar = _no()
    _em_bisel(g, pilar, AS_DUAS)
    assert _paineis(g)[0].reforcos[0].vrd > 0 and _ditas(g) == {(sm.SEM_ESFORCO, dp.NO_QUADRO)}


def test_a_alma_que_basta_dispensa_a_diagonal():
    g, _b, pilar = _no(5.0)
    _em_bisel(g, pilar, AS_DUAS)
    assert _paineis(g)[0].situacao == sm.ATENDE and _ditas(g) == {(sm.SEM_ESFORCO, dp.SEM_ELA)}


def test_o_no_ja_dimensionado_na_calculadora_responde_pela_diagonal(monkeypatch):
    g, _b, pilar = _no()
    _em_bisel(g, pilar, AS_DUAS)
    monkeypatch.setattr(ap._Paineis, "_na_calculadora", lambda *_a: True)
    assert not _paineis(g) and _ditas(g) == {(sm.SEM_ESFORCO, dp.NA_CALCULADORA)}


def test_a_diagonal_que_o_quadro_recusa_continua_sem_conta():
    g, _b, pilar = _no()
    _em_bisel(g, pilar, AS_DUAS, lados=(1,))
    assert _ditas(g) == {(sm.SEM_CONTA, dp.RECUSADA.format(ap.UM_LADO))}


def test_longe_do_no_ninguem_confere_a_diagonal():
    """2 m abaixo da viga não há painel: a chapa inclinada leva força, e não se sabe quanta (D-3929)."""
    g, _b, pilar = _no()
    _em_bisel(g, pilar, AS_DUAS, z=1.5)
    assert not _paineis(g)[0].reforcos and {s for s, _m in _ditas(g)} == {sm.SEM_CONTA}


@pytest.mark.parametrize("com_diagonal", [False, True])
def test_enrijecedor_em_penetracao_total_da_o_mesmo_nas_duas_ordens(com_diagonal):
    """O quadro dos nós lê a solda do enrijecedor, e a da diagonal lê o quadro: uma não pode chamar a outra em círculo."""
    from test_soldas_do_modelo_met25b import _enrijecido
    ditas = []
    for antes in (False, True):
        g, b, s, _altura = _enrijecido()
        b.carga_permanente = 40.0
        s.tipo, s.perna, s.lados = ps.TOTAL, 0.0, ps.DOIS_LADOS
        if com_diagonal:
            _em_bisel(g, g.e.pilares[0], AS_DUAS)
        v = _no_portico(g)
        if antes:
            ap.verificar(v)
        ditas.append(([(f.situacao, f.motivo, f.aproveitamento) for f in v.todas_as_soldas()], [(x.situacao, x.aproveitamento) for x in ap.verificar(v)]))
    assert ditas[0] == ditas[1] and len(ditas[0][1]) == 1 and sum(a is not None for _s, _m, a in ditas[0][0]) == 3           # a viga e os dois enrijecedores


def test_joelho_de_dois_lados_em_que_o_quadro_recusa_a_diagonal():
    """No joelho de dois lados as pontas chegam aos enrijecedores, e o par com o pilar só tem o filete: ele também fica sem conta."""
    g = dois_vaos()
    g.V1.carga_permanente = g.V2.carga_permanente = 40.0
    g.V3.carga_permanente = 1.0
    por(g, g.V2)
    por(g, g.V3, diagonal=True)
    v = _no_portico(g)
    das = {c.id for c in g.e.chapas_metalicas if ".ED" in c.nome}
    feitas = [v.uma(s, i) for s in g.e.soldas_metalicas for i in s.secundarias if das & {s.principal, i}]
    recusado = any(x.situacao == sm.NAO_ATENDE and any(r.nome == ap.DIAGONAL and not r.vrd for r in x.reforcos) for x in ap.verificar(v))
    assert das and recusado and {f.situacao for f in feitas} == {sm.SEM_CONTA} and all("quadro dos nós" in f.motivo for f in feitas)


def test_diagonal_da_macro_recusada_nao_sai_sem_esforco():
    """A macro começa a diagonal depois das porcas, longe do canto, e o quadro não a aceita: com a alma insuficiente, as soldas dela ficam sem conta (D-4356)."""
    g = portico("W 310 × 38,7", "W 310 × 38,7")
    for x in (g.V1, g.V2):
        x.carga_permanente = 5.0
    g.h.executar(lm.lancar(g.e, gl.candidatas(g.e, lm.JOELHO, [g.V1.id, g.C1.id], {"diagonal": True})))
    v = _no_portico(g)
    recusados = [x for x in ap.verificar(v) if any(r.nome == ap.DIAGONAL and not r.vrd for r in x.reforcos)]
    assert recusados and all(x.situacao == sm.NAO_ATENDE for x in recusados)
    das = {c.id for c in g.e.chapas_metalicas if ".ED" in c.nome and any(c.id in s.ids and recusados[0].pilar in s.ids for s in g.e.soldas_metalicas)}
    feitas = [v.uma(s, i) for s in g.e.soldas_metalicas for i in s.secundarias if das & {s.principal, i}]
    assert feitas and all(f.situacao == sm.SEM_CONTA and "quadro dos nós" in f.motivo for f in feitas)


# --- na calculadora -----------------------------------------------------------------------------------------------------
def test_os_cordoes_da_calculadora_param_nos_chanfros():
    """Diagonal mais em pé que 60°: cada chanfro de `c` na largura tira c ÷ cos(φ) do comprimento, com φ entre ela e a normal da peça em que a ponta chega."""
    from test_joelho_calculado_as4i import partida
    from test_joelho_calculado_as4i import portico as do_as4i
    p = partida(do_as4i(), misula_h=280.0, misula_l=800.0, misula_b=150.0, misula_tf=12.5, misula_tw=9.5, diagonal=9.5, enrijecedores=12.5)
    m = lt.montar(p)
    d = next(x for x in m.pecas if x.nome == "Diagonal do painel direito").poligonos[0]
    ao_longo = d[1] - d[0]
    comp = float(np.linalg.norm(ao_longo))
    dx, dz = abs(ao_longo[0]) / comp, abs(ao_longo[2]) / comp
    assert dx < 0.5 and p.chanfro > 0                                      # na mesa, φ passa de 60°
    na_alma = {round(1000 * float(np.linalg.norm(s.b - s.a)), 3) for s in m.soldas if s.de == "Diagonal do painel direito" and s.na == "Pilar alma"}
    assert list(na_alma) == pytest.approx([1000 * comp - p.chanfro / dx - p.chanfro / dz], abs=0.01)


# --- na prancha ---------------------------------------------------------------------------------------------------------
def test_o_simbolo_diz_as_duas_soldas(joelho):
    """Um símbolo para as duas diagonais iguais: o de penetração total nas pontas, com o filete da alma na cauda."""
    from estructo.aplicacoes import metalica_desenho as md
    e, _x, _ids, _h = joelho
    docs, _avisos = md.documentos(e)
    caudas = [str((o.anotacao.conteudo or {}).get("cauda", "")) for d in docs for o in d.objetos
              if o.anotacao is not None and o.anotacao.tipo == "Solda" and isinstance(o.anotacao.conteudo, dict)]
    da_diagonal = [c for c in caudas if "PENETRAÇÃO TOTAL" in c]
    assert len(da_diagonal) == 1 and "TÍP." in da_diagonal[0] and all("NAS PONTAS" in c and "FILETE 5 NA ALMA, 2 LADOS" in c for c in da_diagonal)
