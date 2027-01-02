"""MET.37g: no galpão de exemplo, as chapas de nó, as soldas, o canto do apoio e as presilhas da tesoura de banzos em U. Oráculos à mão, pela estática do nó.

Tesoura de 12 m, banzos paralelos a 10 %, U 200 × 75 × 4,75: a face de dentro da alma fica a 37,5 − 4,75 = 32,75 mm do nó."""
import math

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aco import no_da_trelica as nt
from estructo.aco import verificacao_edificio as ve
from estructo.aco import verificacao_nos_de_trelica as vt
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import perfis_metalicos as pf
from tests.test_chapa_de_no_no_banzo_u_met37e import BASE, _no
from tests.test_macros_metalicas_met20d import _completo

A_10 = math.atan(0.10)


def _verificador(**v):
    p, e = _completo(**BASE, **v)[:2]
    return p, e, ve.Verificador(p, e, pdm.portico_resolvido(p, e))


@pytest.fixture(scope="module")
def de_costas():
    p, e, v = _verificador(cantoneiras=cj.DUAS_DE_COSTAS)
    return p, e, v, v.resultado()


@pytest.fixture(scope="module")
def nas_abas():
    p, e, v = _verificador(cantoneiras=cj.DUAS_NAS_ABAS)
    return p, e, v, vt.verificar(v, e)[0]


def _da(lista, comeco):
    [x] = [x for x in lista if x.nome.startswith(comeco)]
    return x, {c.nome: c for c in x.verificacoes}


def _barra(e, nome):
    [b] = [b for b in e.barras_metalicas if b.nome == nome]
    return b


def _normal(v, e, nome):
    """kN por combinação, a de maior módulo da barra."""
    n = v._esforcos(v.da_peca(_barra(e, nome).id)[0])[..., 0]
    return n[np.arange(len(n)), np.abs(n).argmax(1)]


# --- as chapas no meio do U ---------------------------------------------------------------------------------------------------
def test_todo_no_da_tesoura_tem_a_conta(de_costas):
    _p, _e, _v, r = de_costas
    da_primeira = [x for x in r.chapas if "TS1.1-" in x.nome and x.tipo == "Chapa de nó" and x.nome.startswith("TS1.1-")]
    assert len(da_primeira) == 2 * 7 + 2                      # 7 nós de dentro em cada banzo e os 2 cantos de cima; nos de baixo não chega barra de cantoneiras
    assert len([x for x in r.chapas if x.tipo == vt.CANTO and "TS1.1-" in x.nome]) == 4
    assert all(c.aproveitamento <= 1 for x in da_primeira for c in x.verificacoes)
    assert not any("Nós de treliça sem" in a for a in r.avisos)


def test_a_solda_das_cantoneiras_leva_a_forca_minima(de_costas):
    """As barras levam menos de 45 kN, e a ligação se confere com eles (6.1.5.2). O cobre é 1,5 · 50,8 = 76,2, de 5 em 5 mm 80: quatro cordões de 3 mm, 146,33 kN."""
    _x, cs = _da(de_costas[3].chapas, "TS1.1-M2/TS1.1-D2 em TS1.1-BS1")
    for quem in ("TS1.1-M2", "TS1.1-D2"):
        c = cs[f"Solda das cantoneiras na chapa, {quem}"]
        assert (c.solicitante, c.resistente) == (pytest.approx(45.0), pytest.approx(146.33, abs=0.01))


def test_a_alma_do_banzo_pela_estatica_do_no(de_costas):
    """O nó do banzo inferior com o montante M2 e a diagonal D1, com as forças do pórtico sem a mínima: N perpendicular ao banzo e H ao longo dele, no encontro dos eixos; a solda corre a 32,75 mm."""
    _p, e, v, r = de_costas
    x, cs = _da(r.chapas, "TS1.1-M2/TS1.1-D1 em TS1.1-BI1")
    c = cs[nt.ALMA]
    m, d = _normal(v, e, "TS1.1-M2"), _normal(v, e, "TS1.1-D1")
    ao_longo, fora = np.array([math.cos(A_10), math.sin(A_10)]), np.array([-math.sin(A_10), math.cos(A_10)])
    do_montante, da_diagonal = np.array([0.0, 1.0]), np.array([-1500.0, 550.0]) / math.hypot(1500, 550)          # do nó para cima e para o apoio, que está à esquerda
    f = m[:, None] * do_montante + d[:, None] * da_diagonal
    N, H = f @ fora, f @ ao_longo
    passos = {q.simbolo: q.valor for q in c.passos}
    k = [i for i in range(len(N)) if abs(N[i]) == pytest.approx(passos["Força perpendicular à alma"], rel=1e-3)]
    assert k
    # a chapa, de 305 mm na parte mais larga, tem 230 mm de solda, e o meio dela, pelas medidas do contorno, fica a `xm` do nó, ao longo do banzo
    f_no = next(q for q in v.tipicos.das_trelicas if [b.ident for b in q.nos[0].barras] == [_barra(e, n).id for n in ("TS1.1-M2", "TS1.1-D1")])
    c_no = f_no.chapas["CH1"]
    no = np.array(_barra(e, "TS1.1-M2").inicio)
    perto = [q for q in (np.array(c_no.ponto(*z)) - no for z in c_no.contorno) if abs(q[0] * fora[0] + q[2] * fora[1]) * 1000 < 33.5]
    ss = sorted(1000 * (q[0] * ao_longo[0] + q[2] * ao_longo[1]) for q in perto)
    assert passos["Comprimento da solda"] == pytest.approx(ss[-1] - ss[0], abs=0.1) == pytest.approx(230.0, abs=0.1)
    xm = (ss[0] + ss[-1]) / 2
    # o banzo inferior abre para cima: do meio da solda, na alma, o nó fica 32,75 mm para cima e a −xm ao longo; M = x·N − y·H
    M = abs((-xm) * N[k[0]] - 32.75 * H[k[0]]) / 1000
    assert passos["Momento no plano da chapa"] == pytest.approx(M, rel=2e-3)
    # mp = fy·tw²/4 e vão de 200 − 2·4,75 = 190,5: 4·230/190,5 + 4 + 2·π = 15,113; o banzo tracionado não desconta nada
    fy = v._com(v.da_peca(_barra(e, "TS1.1-BI1").id)[0], "")[1].fy
    livre = 15.113 * fy * 4.75 ** 2 / 4 / 1.1 / 1e3
    assert c.resistente == pytest.approx(livre * passos["Redução pela compressão do banzo"], rel=1e-3) and 0.9 < passos["Redução pela compressão do banzo"] <= 1.0


def test_o_canto_do_apoio_leva_a_ponta_de_cada_perfil(de_costas):
    """A normal no corte é a projeção da força da ponta na perpendicular à bissetriz: o montante é de prumo, e o banzo sobe a 10 %."""
    _p, e, v, r = de_costas
    [x] = [x for x in r.chapas if x.tipo == vt.CANTO and x.nome.startswith("TS1.1-M1/TS1.1-BS1")]
    a, b = np.array([0.0, 0.0, -1.0]), np.array([math.cos(A_10), 0.0, math.sin(A_10)])
    n = (a - b) / np.linalg.norm(a - b)
    for nome, fim in (("TS1.1-M1", _barra(e, "TS1.1-M1").fim[2] > _barra(e, "TS1.1-M1").inicio[2]), ("TS1.1-BS1", _barra(e, "TS1.1-BS1").fim[0] < 1.0)):
        combos, f = v.na_ponta(_barra(e, nome).id, fim)
        c = next(c for c in x.verificacoes if c.nome == f"{nt.CANTO_NORMAL}, com a força de {nome}")
        normal = next(q.valor for q in c.passos if q.simbolo == "Normal no corte")
        assert normal == pytest.approx(abs(f[combos.index(c.combinacao), :3] @ n), abs=1e-3)
    # o contorno do corte: 195,25 das costas e duas abas de 75 − 4,75/2 = 72,625, esticadas por 1/cos do ângulo do eixo com a normal
    total = next(q.valor for q in x.verificacoes[0].passos if q.simbolo == "Comprimento soldado")
    assert total == pytest.approx(195.25 + 2 * 72.625 / abs(float(a @ n)), abs=0.1)


# --- as duas chapas nas abas --------------------------------------------------------------------------------------------------
def test_cada_chapa_na_aba_leva_metade(nas_abas):
    _p, _e, _v, chapas = nas_abas
    x, cs = _da(chapas, "TS1.1-M2/TS1.1-D2 em TS1.1-BS1")
    assert x.perfil.startswith("2 Ch ")
    c = cs["Solda das cantoneiras na chapa, TS1.1-D2"]
    assert (c.solicitante, c.resistente) == (pytest.approx(22.5), pytest.approx(146.33 / 2, abs=0.01))
    # ali a força entra no plano da aba, e a alma não se dobra
    assert nt.DE_TOPO in cs and not any(n.startswith(nt.ALMA) for n in cs)
    assert "Solda da chapa nos perfis" not in cs              # a de topo, com penetração total, vale o metal-base


def test_o_exemplo_pede_as_chapas_nas_abas(de_costas, nas_abas):
    """Nas tesouras internas a diagonal do apoio puxa a alma do montante de 4,75 mm, no meio do U, mais do que ela aguenta; pelas abas, não."""
    acima = [x.nome for x in de_costas[3].chapas if x.tipo == "Chapa de nó" and x.nome.startswith("TS") and x.verificacoes[0].aproveitamento > 1]
    assert {q.split(" em ")[0] for q in acima} == {"TS1.2-D1", "TS1.2-D8", "TS1.3-D1", "TS1.3-D8"}
    assert max(c.aproveitamento for x in nas_abas[3] for c in x.verificacoes) < 0.5


# --- a biblioteca de ligações -------------------------------------------------------------------------------------------------
def _mudar_a_barra(nome, perfil=""):
    def mudar(e):
        b = _barra(e, nome)
        if perfil:
            b.perfil = perfil
        else:
            e.barras_metalicas.remove(b)
    return mudar


def _com_a_ligacao(*chaves, mudar=None, **parametros):
    p, e = _completo(**BASE)[:2]
    b = {q.nome.removeprefix("TS1.1-"): q for q in e.barras_metalicas if q.nome.startswith("TS1.1-")}
    if parametros:
        from estructo.geometria import ligacoes_metalicas as gl
        [x] = gl.candidatas(e, lgm.NO, [b[k].id for k in chaves], {"prender": lgm.SOLDADA, **parametros})
        cm.aplicar(e, lgm.lancar(e, [x]))
    else:
        cm.aplicar(e, _no(e, b, *chaves)[1])
    if mudar:
        mudar(e)
    v = ve.Verificador(p, e, pdm.portico_resolvido(p, e))
    return e, *vt.verificar(v, e)


def test_a_chapa_montada_na_biblioteca_tambem_se_verifica():
    _e, chapas, faltam = _com_a_ligacao("BS1", "M2", "D2")
    assert not faltam
    x, cs = _da([c for c in chapas if c.tipo == "Chapa de nó"], "TS1.1-")
    assert x.nome.endswith("em TS1.1-BS1") and cs["Solda das cantoneiras na chapa, TS1.1-D2"].resistente == pytest.approx(146.33, abs=0.01)


def test_a_das_abas_montada_na_biblioteca():
    _e, chapas, faltam = _com_a_ligacao("BS1", "M2", "D2", no_banzo=lgm.NAS_ABAS)
    assert not faltam
    x, cs = _da([c for c in chapas if c.tipo == "Chapa de nó"], "TS1.1-")
    assert x.perfil.startswith("2 Ch ") and nt.DE_TOPO in cs


def test_a_chapa_mudada_a_mao_fica_sem_a_conta():
    def mudar(e):
        c = e.chapas_metalicas[0]
        c.contorno = [(1.2 * x, y) for x, y in c.contorno]
    _e, chapas, faltam = _com_a_ligacao("BS1", "M2", "D2", mudar=mudar)
    assert not [c for c in chapas if c.tipo == "Chapa de nó"]
    assert len(faltam) == 1 and "TS1.1-BS1" in faltam[0]


@pytest.mark.parametrize("mudar", [_mudar_a_barra("TS1.1-D2"), _mudar_a_barra("TS1.1-D2", "W 150 × 13,0"), _mudar_a_barra("TS1.1-BS1", "W 150 × 13,0"),
                                   lambda e: setattr(e.chapas_metalicas[0], "espessura", 12.5)])
def test_a_ligacao_que_deixou_de_servir_avisa(mudar):
    _e, chapas, faltam = _com_a_ligacao("BS1", "M2", "D2", mudar=mudar)
    assert not [c for c in chapas if c.tipo == "Chapa de nó"] and len(faltam) == 1 and "TS1.1-BS1" in faltam[0]


# --- as chapas fora do U, na tesoura de banzos de pé -----------------------------------------------------------------------------
@pytest.mark.parametrize("trelicado", ["X", "K"])
def test_a_chapa_fora_do_u_avisa_na_verificacao_e_na_folha(trelicado):
    """No X e no K a tesoura nasce com os banzos de pé, e a chapa não fica entre as mesas deles."""
    p, e, v = _verificador(cantoneiras=cj.DUAS_DE_COSTAS, contorno=cj.PARALELOS, trelicado=trelicado)
    r = v.resultado()
    assert any("Nós de treliça com chapa sem a verificação" in a and "TS1." in a for a in r.avisos)
    [d, *_] = [d for d in md.documentos(e, p.criterios)[0] if str(d.aplicacao.get("marca", "")).startswith("TS")]
    textos = [x.texto for o in d.objetos for x in (o.anotacao, o.primitiva) if x is not None and getattr(x, "texto", "")]
    assert any(q.startswith("CHAPAS DE NÓ SEM VERIFICAÇÃO") for q in textos)
    assert any(q.startswith("Presilhas CH") for q in textos) and 0 < len([q for q in textos if " c/ " in q]) < 12


def test_a_forca_minima_nao_alivia_a_solda_do_banzo():
    """Montante com −50 kN e diagonal com +10 kN a 53,13°: com a diagonal em 45 kN, a força na solda cairia de (6; −42) para (27; −14). Vale a maior das duas contas."""
    from estructo.aco import chapa_de_no as cn
    from estructo.aco.materiais import aco
    c = cn.Chapa(((-100.0, 20.0), (100.0, 20.0), (100.0, 170.0), (-100.0, 170.0)), 9.5, aco("ASTM A36"), (((-100.0, 20.0), (100.0, 20.0)),), 3.0)
    direcoes = np.array([(0.0, 1.0), (0.6, 0.8)])
    reais, com_a_minima = ([list(np.array([n])[:, None] * d) for n, d in zip(q, direcoes)] for q in ((-50.0, 10.0), (-50.0, 45.0)))
    contas = [(x, k) for q in (reais, com_a_minima) for x, k in cn.nos_apoios(c, np.array(q).transpose(1, 0, 2), [(0.0, 0.0)] * 2)]
    pior = {x.titulo: x for x, _k in vt._a_pior(contas)}
    # fluxo na ponta: M = 6·20 = 120 kN·mm; 42/200 + 6·120/200² = 0,228 para baixo e 6/200 = 0,03 ao longo: 0,23
    assert pior["Solda da chapa nos perfis"].sd == pytest.approx(math.hypot(0.228, 0.03), abs=1e-3)


# --- as presilhas -------------------------------------------------------------------------------------------------------------
def test_duas_presilhas_em_cada_barra_com_vaos_iguais(de_costas):
    """D1: 1597,7 mm de nó a nó. Junto do apoio a ligação acaba a t + 80 do nó; as presilhas dividem o que sobra em três."""
    _p, e, v, _r = de_costas
    t = v.tipicos
    minhas = [b for b in e.barras_metalicas if b.nome.startswith("TS1.1-") and pf.perfil(b.perfil).forma == "2L"]
    assert len(minhas) == 15 and {t.presilhas[b.id] for b in minhas} == {2}
    b = _barra(e, "TS1.1-D1")
    a, d = np.array(b.inicio), (np.array(b.fim) - np.array(b.inicio)) / b.comprimento
    [lig] = [x for x in t.edificio.ligacoes_metalicas if x.pecas == [b.id]]
    postas = [c for c in t.edificio.chapas_metalicas if c.id in lig.criadas.values()]
    ss = sorted(float((np.array(c.origem) - a) @ d) for c in postas)
    fins = []                                                 # das ligações das pontas, medidos pelo corte da barra mais os 80 mm de cobre
    for x in t.edificio.ligacoes_metalicas:
        for i, corte, _z, _n in x.cortes:
            if i == b.id:
                s = float((np.array(corte) - a) @ d)
                fins.append(s + 0.080 if s < 0.8 else s - 0.080)
    lo, hi = min(fins), max(fins)
    assert len(ss) == 2 and ss[1] - ss[0] == pytest.approx((hi - lo) / 3, abs=0.005) and (ss[0] + ss[1]) / 2 == pytest.approx((lo + hi) / 2, abs=1e-3)
    assert all(c.espessura == 9.5 for c in postas)
    # ℓ/rmín até 3/4 da esbeltez (5.3.6.1): rmín da L 2" × 1/4" é 9,9 mm, e a da barra, no plano, 15,4 mm
    assert 1000 * (ss[1] - ss[0]) / 9.9 < 0.75 * 1597.7 / 15.4


def test_a_presilha_encosta_nas_duas_cantoneiras_e_passa_15_mm(de_costas):
    _p, e, v, _r = de_costas
    b = _barra(e, "TS1.1-M3")
    [lig] = [x for x in v.tipicos.edificio.ligacoes_metalicas if x.pecas == [b.id]]
    from estructo.geometria.pecas_de_aco import prismas
    q = next(q for q in prismas(e, inteiras=True) if q.id == b.id)
    z = [1000 * w for _y, w in q.secao]
    for c in (c for c in v.tipicos.edificio.chapas_metalicas if c.id in lig.criadas.values()):
        ws = [1000 * float((np.array(c.ponto(*p)) - q.origem) @ q.R[:, 2]) for p in c.contorno]
        # 50,8 + 2·15 = 80,8, de 5 em 5 mm 85: sobram 17,1 de cada lado
        assert min(ws) == pytest.approx(min(z) - 17.1, abs=0.01) and max(ws) == pytest.approx(max(z) + 17.1, abs=0.01)
        assert abs(float(np.cross(c.u, c.v) @ q.R[:, 1])) == pytest.approx(1.0)
        assert float((np.array(c.origem) - q.origem) @ q.R[:, 1]) == pytest.approx(0.0, abs=1e-6)


def test_as_cantoneiras_em_u_nao_levam_presilha(nas_abas):
    assert not nas_abas[2].tipicos.presilhas


def test_a_nota_da_barra_compara_com_a_prancha(de_costas):
    _p, e, _v, r = de_costas
    [x] = [x for x in r.perfis if x.nome == "TS1.1-M2"]
    assert any("a prancha traz 2 presilhas soldadas" in a for a in x.avisos)


def test_a_folha_chama_as_presilhas_uma_vez_por_posicao(de_costas):
    p, e, _v, _r = de_costas
    [d] = [d for d in md.documentos(e, p.criterios)[0] if str(d.aplicacao.get("marca", "")).startswith("TS")]
    textos = [x.texto for o in d.objetos for x in (o.anotacao, o.primitiva) if x is not None and getattr(x, "texto", "")]
    linhas = [q for t in textos for q in t.split("\n")]
    assert len([q for q in linhas if " c/ " in q]) == 2       # a dos montantes e a das diagonais
    assert any(q.startswith("Presilhas CH") for q in linhas) and any("com penetração total" in q and "chanfro" in q for q in linhas)
    [t] = fb.fabricacao(e, p.criterios).trelicas
    assert sum(c.chapa.altura == 60.0 for c in t.peca.chapas) == 30
