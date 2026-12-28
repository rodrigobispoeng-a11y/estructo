"""MET.25h: a chapa de reforço com a borda na inclinação do pilar de altura variável, a força das mesas das vigas no pilar sem enrijecedor (NBR 8800:2024, 5.7.2 a
5.7.6) e a chapa contra a instabilidade da alma (5.7.6.4), com as contas à mão.

VS 550 × 64: d 550, bf 250, tw 6,3, tf 9,5 mm; h = 531 mm. IV 300/700 × 200 × 8 × 12,5. HP 250 × 62,0 e W 310 × 38,7 como na MET.25f. fy = 345 MPa.
"""
from __future__ import annotations

import math

import pytest
from test_alma_do_pilar_met25f import BRACO, _limpo, _paineis, _pilar, _q, _viga
from test_reforco_da_alma_met25g import FILETE, A, _no
from test_soldas_do_modelo_met25b import ESCOAMENTO, FACE, FLEXAO, _ret, _soldar

from estructo.aco import forcas_localizadas as fl
from estructo.aco import relatorio as ra
from estructo.aco.secoes import secao
from estructo.aplicacoes import alma_do_pilar as ap
from estructo.aplicacoes import chapa_de_reforco as cr
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

VS = "VS 550 × 64"
IV = pf.nome_variavel(300, 700, 200, 8, 12.5)
RAIZ = math.sqrt(200e3 * 345)                                             # √(E·fy)
SOZINHA = 24 * 6.3 ** 3 * RAIZ / (1.1 * 531) / 1000                       # 85,3 kN: 5.7.6.2
FAIXA = 5 * 9.5 + 9.7                                                     # mm: cinco mesas do pilar e a da viga
ESCOA = FAIXA * 345 * 6.3 / 1000                                          # 124,3 kN: 5.7.3, com 1,10/1,10


# --- as contas ----------------------------------------------------------------------------------------------------------
def test_chapa_de_reforco_na_instabilidade():
    s = secao(VS)
    assert fl.instabilidade_da_alma(s, A, 2.0).rd == pytest.approx(SOZINHA) == pytest.approx(85.3, abs=0.1)
    # chapa de 8 mm: 24·8³·8.307/(1,1·531) = 174,7 kN; na faixa de 57,2 mm ela escoa com 57,2·8·345/1,1 = 143,5
    v, passos = fl.chapa_na_instabilidade(0.531, 0.008, A, FAIXA / 1000, math.inf, False)
    assert v == pytest.approx(FAIXA * 8 * 345 / 1100) == pytest.approx(143.5, abs=0.1)
    assert passos[0].valor == pytest.approx(24 * 512 * RAIZ / (1.1 * 531) / 1000) == pytest.approx(174.7, abs=0.2) and len(passos) == 2
    # a de 5 mm flamba antes, com 42,7 kN, e perto da ponta do pilar com a metade (5.7.6.3)
    flamba = 24 * 125 * RAIZ / (1.1 * 531) / 1000
    assert fl.chapa_na_instabilidade(0.531, 0.005, A, FAIXA / 1000, math.inf, False)[0] == pytest.approx(flamba) == pytest.approx(42.7, abs=0.1)
    assert fl.chapa_na_instabilidade(0.531, 0.005, A, FAIXA / 1000, math.inf, True)[0] == pytest.approx(flamba / 2)
    assert fl.chapa_na_instabilidade(0.531, 0.008, A, FAIXA / 1000, 500.0, False)[0] == pytest.approx(0.5 * FAIXA)
    # com o par de forças o menor passa a ser o escoamento da alma; sem o par, a chapa não muda nada
    assert fl.na_compressao(s, A, 0.0097, 2.0, 6.0, True).item == "5.7.6"
    assert fl.na_compressao(s, A, 0.0097, 2.0, 6.0, True, 80.0).item == "5.7.3" and fl.na_compressao(s, A, 0.0097, 2.0, 6.0, False, 80.0).rd == pytest.approx(ESCOA)


# --- a força das mesas no nó sem enrijecedor ----------------------------------------------------------------------------
def test_balanco_sem_enrijecedor():
    """A viga lançada sem solda: a tração tem o limite da alma. Soldada no pilar, o da mesa dele (5.7.2)."""
    g, b, pilar = _no(40.0)
    forca = _q(g, b) * (2.0 - FACE) ** 2 / 2 / BRACO
    [x] = _paineis(g)
    assert [m.nivel for m in x.mesas] == pytest.approx([3.5 - BRACO / 2, 3.5 + BRACO / 2]) and {m.vigas for m in x.mesas} == {(b.id,)}
    for m in x.mesas:
        assert (m.conferencia.sd, m.conferencia.rd, m.conferencia.item) == (pytest.approx(forca, rel=0.01), pytest.approx(ESCOAMENTO, rel=1e-3), "5.7.3")
    _soldar(g, pilar.id, b.id, tipo=ps.TOTAL)
    [x] = _paineis(g)
    baixo, cima = x.mesas
    assert (cima.conferencia.item, cima.conferencia.rd, cima.situacao) == ("5.7.2", pytest.approx(FLEXAO), sm.NAO_ATENDE) and baixo.conferencia.item == "5.7.3"
    assert x.situacao == sm.ATENDE and x.geral == sm.NAO_ATENDE and x.pendente and "1 não atende" in ap.resumo([x])
    assert ra.avisos_da_alma(g.e, [x]) == []
    [a] = ra.avisos_das_mesas(g.e, [x])
    assert a.codigo == ra.ALMA_NAO_ATENDE and "flexão local da mesa" in a.mensagem and a.mensagem.endswith("Ponha enrijecedores nesta altura.")
    assert "Flexão local da mesa (5.7.2)" in ra._quadro_das_mesas(g.e, [x])


def _enrijecer(g, pilar, z, vao=0.2246, y=0.06025, b=0.110, x=0.0, t=9.5):
    for k in (1, -1):
        c = _ret(f"E{len(g.e.chapas_metalicas)}", (x, k * y, z), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), b, vao, t)
        g.e.chapas_metalicas.append(c)
        _soldar(g, pilar.id, c.id, perna=6.0, lados=ps.CONTORNO)


def test_enrijecedor_na_altura_da_mesa_fica_com_a_solda_dele():
    g, b, pilar = _no(40.0)
    _enrijecer(g, pilar, 3.5 + BRACO / 2)
    [x] = _paineis(g)
    # a viga não está presa ao pilar no modelo: a solda do enrijecedor não sabe da força dela
    assert [(m.situacao, m.motivo) for m in x.mesas] == [(sm.ATENDE, ""), (sm.SEM_CONTA, ap.VIGA_SOLTA)] and x.geral == sm.SEM_CONTA
    _soldar(g, pilar.id, b.id, tipo=ps.TOTAL)
    [x] = _paineis(g)
    assert [m.nivel for m in x.mesas] == pytest.approx([3.5 - BRACO / 2])


def test_chapa_que_nao_e_enrijecedor_na_altura_da_mesa():
    """A chapa de topo do pilar fica com a mesa de cima (MET.25i); a de través que não é ela nem enrijecedor deixa o nó sem conta; a de ligação, por fora da mesa dele, não a muda."""
    g, b = _joelho(3.655)
    p = g.e.barras_metalicas[0]
    assert [m.motivo for m in _paineis(g)[0].mesas] == ["", ""]
    c = _ret("CT", (0.0, 0.0, 3.655 + 0.00475), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), 0.256, 0.246, 9.5)
    g.e.chapas_metalicas.append(c)
    _soldar(g, p.id, c.id, perna=6.0)
    assert [m.motivo for m in _paineis(g)[0].mesas] == [""]
    p.fim = (0.0, 0.0, 4.5)                                               # agora ela atravessa o pilar
    assert [m.motivo for m in _paineis(g)[0].mesas] == ["", ap.OUTRA_CHAPA]
    p.fim = (0.0, 0.0, 3.655)
    c.origem, c.contorno = (0.123 + 0.05, 0.0, c.origem[2]), [(-0.08, -0.05), (0.08, -0.05), (0.08, 0.05), (-0.08, 0.05)]
    assert [m.motivo for m in _paineis(g)[0].mesas] == ["", ""]


def _joelho(topo: float, carga: float = 20.0):
    """O pilar até `topo` e a viga com o eixo a 3,5 m, soldada nele."""
    g = _limpo()
    p = _pilar(g, "A", 0.0, 0.0, topo)
    b = _viga(g, "V", (0.0, 0.0, 3.5), (2.0, 0.0, 3.5), carga)
    _soldar(g, p.id, b.id, tipo=ps.TOTAL)
    return g, b


@pytest.mark.parametrize("topo", [3.5, 3.655])
def test_joelho_com_o_pilar_ate_o_eixo_da_viga(topo):
    """A mesa de cima, acima da ponta do pilar lançado até o eixo, conta como na ponta dele: metade da 5.7.2 (5.7.2.3)."""
    g, _b = _joelho(topo)
    [x] = _paineis(g)
    assert [m.nivel for m in x.mesas] == pytest.approx([3.5 - BRACO / 2, 3.5 + BRACO / 2])
    assert (x.mesas[1].conferencia.item, x.mesas[1].conferencia.rd, x.mesas[1].situacao) == ("5.7.2", pytest.approx(FLEXAO / 2), sm.NAO_ATENDE)


def test_enrijecedor_como_peca_principal_da_solda():
    """A ordem das peças na solda não muda a conta."""
    g, b, pilar = _no(40.0)
    _soldar(g, pilar.id, b.id, tipo=ps.TOTAL)
    _enrijecer(g, pilar, 3.5 + BRACO / 2, t=3.0)

    def contas():
        v = sm.Verificador(g.projeto, g.e, lp.Esforcos(g.projeto, g.e, portico_resolvido(g.projeto, g.e, "teste", extras=False)))
        [x] = ap.verificar(v)
        assert [m.nivel for m in x.mesas] == pytest.approx([3.5 - BRACO / 2])
        return [(x.situacao, [(c.titulo, round(c.sd, 3), round(c.rd, 3)) for c in x.conferencias]) for x in v.todas_as_soldas() if x.pecas != (pilar.id, b.id)]
    antes = contas()
    assert len(antes) == 2 and antes[0][0] == sm.NAO_ATENDE and "Tração do enrijecedor" in [t for t, *_ in antes[0][1]]
    for s in g.e.soldas_metalicas[1:]:
        s.principal, s.secundarias = s.secundarias[0], [s.principal]
    assert contas() == antes


def test_enrijecedor_que_recebe_outra_viga():
    """A viga da alma do pilar soldada no enrijecedor: a solda dele fica com a força dela só, e a da mesa sai «Não verificada»."""
    g, b, pilar = _no(40.0)
    _soldar(g, pilar.id, b.id, tipo=ps.TOTAL)
    z = 3.5 + BRACO / 2
    _enrijecer(g, pilar, z)
    vt = _viga(g, "VT", (0.0, 0.0, z - 0.16), (0.0, 1.5, z - 0.16), 5.0)
    vt.ponta_inicio = -0.02
    _soldar(g, g.e.chapas_metalicas[0].id, vt.id, perna=5.0)
    [x] = _paineis(g)
    assert ap.OUTRO_USO in [m.motivo for m in x.mesas]


@pytest.mark.parametrize("emenda,rd", [(4.0, ESCOA), (3.5 + BRACO / 2 + 0.030, ESCOA), (3.5 + BRACO / 2 + 0.025, (2.5 * 9.5 + 9.7) * 345 * 6.3 / 1000)])
def test_emenda_do_pilar_nao_e_ponta(emenda, rd):
    """A menos do espalhamento da força (2,5·9,5 + 9,7/2 = 28,6 mm), a emenda conta como ponta; longe dela, o pilar segue."""
    g = _limpo()
    _pilar(g, "A1", 0.0, 0.0, emenda, VS)
    _pilar(g, "A2", 0.0, emenda, 7.0, VS)
    b = _viga(g, "V", (0.0, 0.0, 3.5), (2.0, 0.0, 3.5), 5.0)
    [x] = _paineis(g)
    assert {m.vigas for m in x.mesas} == {(b.id,)} and x.mesas[1].conferencia.rd == pytest.approx(rd, rel=1e-3)
    assert len(x.mesas) == 2


def test_viga_fora_da_alma_nao_some():
    g, b, _p = _no(40.0)
    b.inicio, b.fim = (0.0, 0.02, 3.5), (2.0, 0.02, 3.5)
    [x] = _paineis(g)
    assert {(m.situacao, m.motivo) for m in x.mesas} == {(sm.SEM_CONTA, ap.FORA_DA_ALMA)}
    [a] = ra.avisos_das_mesas(g.e, [x])
    assert a.codigo == ra.ALMA_SEM_CONTA and "e mais 1 mesa(s)" in a.mensagem and "Não verificada" in ra._quadro_das_mesas(g.e, [x])


def test_misula_leva_a_forca_para_outra_altura():
    g, b, _p = _no(40.0)
    z = 3.5 - 0.155
    c = ps.ChapaMetalica("M1", origem=(FACE, 0.0, z), u=(1.0, 0.0, 0.0), v=(0.0, 0.0, 1.0), contorno=[(0.0, 0.0), (0.0, -0.2), (0.4, 0.0)], espessura=8.0, posicao=ps.CENTRADA)
    g.e.chapas_metalicas.append(c)
    _soldar(g, b.id, c.id)
    [x] = _paineis(g)
    assert [m.motivo for m in x.mesas] == [ap.MISULA, ""]                 # a mesa de cima não muda
    c.contorno = [(0.0, 0.05), (0.0, 0.25), (0.1, 0.25), (0.1, 0.05)]     # a chapa simples na alma da viga
    [x] = _paineis(g)
    assert [m.motivo for m in x.mesas] == ["", ""]


# --- a chapa contra a instabilidade (5.7.6.4) ---------------------------------------------------------------------------
def _cruzeta(carga: float = 15.0):
    """Duas vigas iguais, uma de cada lado do pilar de alma fina: as mesas de baixo empurram a alma dos dois lados."""
    g = _limpo()
    p = _pilar(g, "A", 0.0, 0.0, 7.0, VS)
    b = _viga(g, "V1", (0.0, 0.0, 3.5), (2.0, 0.0, 3.5), carga)
    _viga(g, "V2", (0.0, 0.0, 3.5), (-2.0, 0.0, 3.5), carga)
    return g, p, _q(g, b) * (2.0 - 0.275) ** 2 / 2 / BRACO


def _reforcar(g, p, lados=(1, -1), t=8.0, altura=0.62, z=3.5, **solda):
    for k in lados:
        c = _ret(f"RA{k}", (0.0, k * 0.012, z), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.531, altura, t, aco=A.nome)
        g.e.chapas_metalicas.append(c)
        _soldar(g, p.id, c.id, **{"tipo": ps.TOTAL, **solda})


def test_par_de_forcas_sem_e_com_chapa():
    g, p, forca = _cruzeta()
    assert SOZINHA < forca < ESCOA
    [x] = _paineis(g)
    baixo, cima = x.mesas
    assert (baixo.conferencia.item, baixo.situacao, cima.situacao) == ("5.7.6", sm.NAO_ATENDE, sm.ATENDE)
    assert (baixo.conferencia.sd, baixo.conferencia.rd) == (pytest.approx(forca, rel=0.01), pytest.approx(SOZINHA, rel=1e-3))
    assert ra.avisos_das_mesas(g.e, [x])[0].mensagem.endswith("Ponha enrijecedores nesta altura ou chapas de reforço na alma.")
    _reforcar(g, p)
    [x] = _paineis(g)
    baixo = x.mesas[0]
    # as chapas somam 2·143,5 kN, e o menor passa a ser o escoamento da alma
    assert baixo.situacao == sm.ATENDE and (baixo.conferencia.item, baixo.conferencia.rd) == ("5.7.3", pytest.approx(ESCOA, rel=1e-3))
    assert baixo.reforco.vrd == pytest.approx(2 * FAIXA * 8 * 345 / 1100, rel=1e-3) and x.geral == sm.ATENDE
    assert "Chapa de reforço, 29,27 tf" in ra._quadro_das_mesas(g.e, [x])


def test_o_filete_da_chapa_limita_o_que_ela_leva():
    g, p, _forca = _cruzeta()
    _reforcar(g, p, tipo=ps.FILETE, perna=5.0)
    baixo = _paineis(g)[0].mesas[0]
    # só o cordão de fora, dividido com o cortante: 5·152,4/√2 kN/m em 57,2 mm = 30,8 kN em cada chapa
    cada = 5 * FILETE / math.sqrt(2) * FAIXA / 1000
    assert cada == pytest.approx(30.8, abs=0.1) and baixo.reforco.vrd == pytest.approx(2 * cada, rel=1e-3)
    assert (baixo.conferencia.item, baixo.situacao) == ("5.7.3", sm.ATENDE)           # 85,3 + 61,6 = 146,9, mais que 124,3


@pytest.mark.parametrize("mais,motivo", [({"lados": (1,)}, ap.UM_LADO), ({"altura": 0.58}, ap.CURTA), ({"altura": 0.302, "z": 3.5 - BRACO / 2}, ap.CURTA)])
def test_chapa_fora_da_norma_nao_ajuda(mais, motivo):
    g, p, _forca = _cruzeta()
    _reforcar(g, p, **mais)
    [x] = _paineis(g)
    assert (x.mesas[0].situacao, x.mesas[0].reforco.motivo, x.mesas[0].conferencia.rd) == (sm.NAO_ATENDE, motivo, pytest.approx(SOZINHA, rel=1e-3))
    assert f"não entra na conta: {motivo}." in ra.avisos_das_mesas(g.e, [x])[0].mensagem


def test_chapa_nao_conta_contra_o_escoamento():
    g, p, forca = _cruzeta(25.0)
    _reforcar(g, p)
    [x] = _paineis(g)
    baixo, cima = x.mesas
    assert forca > ESCOA and (baixo.conferencia.item, baixo.situacao, cima.situacao) == ("5.7.3", sm.NAO_ATENDE, sm.NAO_ATENDE)
    assert cima.reforco.motivo == ap.SO_INSTABILIDADE                     # em cima as mesas puxam: nem o par de forças há


def test_cordao_dividido_entre_o_cortante_e_a_forca():
    g, p, _forca = _cruzeta()
    _reforcar(g, p, tipo=ps.FILETE, perna=5.0)
    v = sm.Verificador(g.projeto, g.e)
    [q] = v.prismas[p.id]
    [m, _outra] = [cr.medir(v, q, c, [3.5 - BRACO / 2, 3.5 + BRACO / 2]) for c, _onde, _n in cr.soldadas(v, q)]
    # V = f·h: 5·152,4 kN/m · 0,531 m = 404,7 kN, e com as duas forças no cordão, 1/√2 dele
    assert cr.no_cortante(m, False)[0] == pytest.approx(5 * FILETE * 0.531, rel=1e-3) and cr.no_cortante(m, True)[0] == pytest.approx(5 * FILETE * 0.531 / math.sqrt(2), rel=1e-3)


def test_viga_ja_dimensionada_na_calculadora_nao_se_repete():
    """Duas vigas do nó em alturas diferentes: a que tem a ligação dimensionada fica com ela."""
    g, b, pilar = _no(40.0)
    c = _viga(g, "B2", (0.0, 0.0, 3.35), (-2.0, 0.0, 3.35), 40.0)         # divide o painel com a outra, 150 mm abaixo
    antes = _paineis(g)[0].mesas
    assert len(antes) == 4
    p = ap._Paineis(sm.Verificador(g.projeto, g.e, lp.Esforcos(g.projeto, g.e, portico_resolvido(g.projeto, g.e, "teste", extras=False))))
    p.dimensionadas = {(b.id, pilar.id): ("LG1", False)}
    [x] = p.todos()
    assert [m.vigas for m in x.mesas] == [(c.id,), (c.id,)]


def test_enrijecedor_com_chapa_de_reforco_leva_menos():
    """A solda do enrijecedor recebe o que passa do pilar: 85,3 kN com a alma sozinha e 124,3 com as chapas."""
    from test_soldas_do_modelo_met25b import _verificador_falso
    g, p, _forca = _cruzeta()
    b, c = g.e.barras_metalicas[-2:]
    for v in (b, c):
        _soldar(g, p.id, v.id, tipo=ps.TOTAL)
    z = 3.5 - BRACO / 2
    _enrijecer(g, p, z, vao=0.531, y=0.00315 + 0.045, b=0.090)
    M = 200 * BRACO

    def sobra() -> float:
        v = _verificador_falso(g, {b.id: ([0, 0, 0], [0, M, 0]), c.id: ([0, 0, 0], [0, -M, 0])})
        x = next(x for x in v.todas_as_soldas() if g.e.chapas_metalicas[0].id in x.pecas)
        solda = next(q for q in x.conferencias if q.titulo == "Metal da solda")
        assert solda.passos[0].valor == pytest.approx(200.0, rel=1e-3)
        return solda.passos[1].valor
    assert sobra() == pytest.approx(SOZINHA, rel=1e-3)
    _reforcar(g, p)
    assert sobra() == pytest.approx(ESCOA, rel=1e-3)


# --- a borda na inclinação ----------------------------------------------------------------------------------------------
def _trapezios(g, p, retas: bool = False, furo: float = 0.0, **solda):
    """Chapas de reforço de 640 mm no meio da altura do pilar variável, com as bordas nas faces de dentro das mesas; `retas`: cortadas no esquadro."""
    [q] = pa.prismas(g.e, {p.id})
    z = (p.inicio[2] + p.fim[2]) / 2

    def x(s, qual) -> float:                                              # a face de dentro da mesa, em volta do pilar
        return float(q.R[0, 2]) * (sm.alturas(q, s)[1 if qual > 0 else 0] - 0.0125 * qual)
    pontos = [(x(z - 0.32, -1), -0.32), (x(z - 0.32, 1), -0.32), (x(z + 0.32, 1), 0.32), (x(z + 0.32, -1), 0.32)]
    if retas:
        pontos[2:] = [(pontos[1][0], 0.32), (pontos[0][0], 0.32)]
    for k in (1, -1):
        c = ps.ChapaMetalica(f"RV{k}", origem=(p.inicio[0], k * 0.012, z), u=(1.0, 0.0, 0.0), v=(0.0, 0.0, 1.0), contorno=pontos, espessura=8.0, posicao=ps.CENTRADA,
                             aco=A.nome, furos=[(0.0, 0.0, furo)] if furo else [])
        g.e.chapas_metalicas.append(c)
        _soldar(g, p.id, c.id, **{"tipo": ps.TOTAL, **solda})


def _variavel(carga: float, **mais):
    """Pilar de 300 a 700 mm em 4 m, com um balanço e as chapas no meio dele."""
    g = _limpo()
    p = _pilar(g, "PV", 0.0, 0.0, 4.0, IV)
    b = _viga(g, "V", (0.0, 0.0, 2.0), (2.5, 0.0, 2.0), carga)
    _trapezios(g, p, **mais)
    return g, p, b


def _alma(h: float, t: float) -> float:
    """5.4.3 à mão, kN: h entre as mesas e d = h + 25, mm, para a alma; a chapa entra com d = h."""
    esbeltez, lp_, lr = h / t, 1.10 * math.sqrt(5.34 * 200e3 / 345), 1.37 * math.sqrt(5.34 * 200e3 / 345)
    return 0.6 * 345 * t / 1.1 / 1000 * (1.0 if esbeltez <= lp_ else lp_ / esbeltez if esbeltez <= lr else 1.24 * (lp_ / esbeltez) ** 2)


def test_chapa_com_a_borda_inclinada_soma_na_alma():
    g, _p, _b = _variavel(120.0)
    [x] = _paineis(g)
    # a 2 m o pilar tem 500 mm e abre 100 mm por metro: nas mesas da viga, d = 485,0 e 515,0; h = 460,0 e 490,0
    ds = [500 - 100 * BRACO / 2, 500 + 100 * BRACO / 2]
    alma = min(d * _alma(d - 25, 8) for d in ds)
    chapa = min((d - 25) * _alma(d - 25, 8) for d in ds)
    assert x.reforcos and x.reforcos[0].motivo == "" and x.reforcos[0].vrd == pytest.approx(2 * chapa, rel=2e-3)
    assert x.conferencias[0].rd == pytest.approx(alma + 2 * chapa, rel=2e-3)


def test_filete_da_borda_inclinada():
    g, _p, _b = _variavel(120.0, tipo=ps.FILETE, perna=5.0)
    [x] = _paineis(g)
    # V = f·h, na altura menor: 5·152,4 kN/m · 0,460 m; o cordão inclinado conta pelo comprimento ao longo do pilar
    assert x.reforcos[0].vrd == pytest.approx(2 * 5 * FILETE * (0.475 - BRACO * 0.05), rel=2e-3)


@pytest.mark.parametrize("mais,motivo", [({"retas": True}, ap.SOLTA), ({"furo": 100.0}, ap.VAZADA)])
def test_chapa_no_esquadro_ou_furada_no_pilar_variavel(mais, motivo):
    g, _p, _b = _variavel(120.0, **mais)
    [x] = _paineis(g)
    assert [(r.vrd, r.motivo) for r in x.reforcos] == [(0.0, motivo)]


def test_a_alma_esbelta_do_painel_variavel_vale_pela_ponta_mais_alta():
    """Com a alma na flambagem elástica quem é mais alta resiste menos: 5.4.3.1-c."""
    g = _limpo()
    nome = pf.nome_variavel(400, 1200, 200, 6.3, 12.5)
    _pilar(g, "PV", 0.0, 0.0, 4.0, nome)
    _viga(g, "V", (0.0, 0.0, 3.0), (2.0, 0.0, 3.0), 5.0)
    [x] = _paineis(g)
    d = [1000 + 200 * k * BRACO / 2 for k in (-1, 1)]
    duas = [v * _alma(v - 25, 6.3) for v in d]
    assert duas[1] < duas[0] and x.conferencias[0].rd == pytest.approx(duas[1], rel=2e-3)


def test_quadros_e_central_do_global():
    from estructo import execucao_global as eg
    g, _p, _forca = _cruzeta()
    r = eg.executar(g.projeto, g.e, ("metalicas",), processos=1)
    assert [m.situacao for m in r.metalicas.paineis[0].mesas] == [sm.NAO_ATENDE, sm.ATENDE]
    assert sum(a.codigo == ra.ALMA_NAO_ATENDE for a in ra.avisos_dos_perfis(g.projeto, g.e, r.metalicas)) == 1
    from estructo import relatorios_resultados as rr
    assert "Força das mesas das vigas nos pilares" in ra.pagina(rr.Contexto(g.e, r, projeto=g.projeto))
