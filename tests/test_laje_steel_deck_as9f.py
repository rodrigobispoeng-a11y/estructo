"""AS.9f: a laje de steel deck leva a carga às vigas e é verificada na concretagem e em serviço (D-3675 a D-3678).

Oráculos à mão. Área de 12 × 5 m entre dois pórticos do galpão, com as vigas V1 (x = 0) e V2 (x = 12) ao longo de y. MF-75 de 0,80 mm e laje de
15 cm: concreto 25·(0,15 − 0,0375) = 2,8125 kN/m²; chapa 9,37 kg/m² = 0,0919 kN/m²."""

from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import laje_mista as lm
from estructo.analitico import cargas as ac
from estructo.cargas import somatorios as som
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import cargas_steel_deck as csd
from estructo.modelo import catalogo_steel_deck as ct
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import elementos as el
from estructo.modelo import produtos_fechamento as pr
from estructo.processamento import assinaturas
from tests.test_macros_metalicas_met20d import H, _galpao, _por

PLANTA = [(0.0, 0.0, H), (12.0, 0.0, H), (12.0, 5.0, H), (0.0, 5.0, H)]
G = 25 * 0.1125 + 9.37 * 9.80665e-3 + 1.0          # com 1,0 kN/m² de revestimento
Q = 2.5


def _deck(e, pontos=PLANTA, **v):
    return _por(e, cj.AREA, pontos, normal=(0.0, 0.0, 1.0), **{"laje": 0.15, "revestimento": 1.0, "sobrecarga": Q, **v})


def _viga(e, x, y0=0.0, y1=5.0, nome=None):
    v = el.Viga(nome=nome or f"V{x:g}", pontos=[(x, y0), (x, y1)], perfil="W 200 × 15,0")
    e.pavimentos[-1].vigas.append(v)
    return v


def _barra(e, x, y0=0.0, y1=5.0):
    b = bm.BarraMetalica(nome=f"B{x:g}", inicio=(x, y0, H), fim=(x, y1, H), perfil="W 200 × 15,0", funcao="Barra")
    e.barras_metalicas.append(b)
    return b


def _por_apoio(e) -> dict:
    saida: dict = {}
    for c in csd.do_edificio(e)[0]:
        a = saida.setdefault(c.apoio.nome, [0.0, 0.0])
        a[0] += c.permanente * (c.x1 - c.x0)
        a[1] += c.variavel * (c.x1 - c.x0)
    return saida


# --- carga nos apoios -----------------------------------------------------------------------------------------------
def test_duas_vigas_metade_para_cada_uma():
    _p, e = _galpao()
    _deck(e)
    cargas, falhas = csd.do_edificio(e)
    assert falhas == [] and len(cargas) == 2
    for c in cargas:                                         # 6 m de laje em cada viga, no primeiro vão dela
        assert (c.x0, c.x1, c.permanente, c.variavel) == pytest.approx((0.0, 5.0, 6 * G, 6 * Q))


def test_vaos_desiguais():
    """Vigas em 0, 4 e 12 m: 2, 2 + 4 e 4 m de laje."""
    _p, e = _galpao()
    _viga(e, 4.0)
    _deck(e)
    assert {k: v[1] / (5 * Q) for k, v in _por_apoio(e).items()} == pytest.approx({"V1": 2.0, "V4": 6.0, "V2": 4.0})


def test_balanco_pela_estatica():
    """Laje de 0 a 12 m com apoios em 1 e 11 m (sem V1 e V2): cada um com 6 m. E em 2 e 10 m com a ponta esquerda em 0 e a direita em 10:
    momento em torno do segundo apoio, R1 = 10·5/8 = 6,25 e R2 = 3,75 m."""
    assert csd.reacoes([1.0, 11.0], 12.0) == pytest.approx([6.0, 6.0])
    assert csd.reacoes([2.0, 10.0], 10.0) == pytest.approx([6.25, 3.75])
    assert sum(csd.reacoes([0.4, 3.0, 7.0, 8.5], 9.3)) == pytest.approx(9.3)


def test_viga_que_acaba_no_meio_da_area():
    """V6 de y = 0 a 2: até ali ela leva 6 m; dali em diante V1 e V2 voltam a 6 m cada uma."""
    _p, e = _galpao()
    _viga(e, 6.0, 0.0, 2.0)
    _deck(e)
    por = _por_apoio(e)
    assert {k: v[1] / Q for k, v in por.items()} == pytest.approx({"V6": 6 * 2.0, "V1": 3 * 2.0 + 6 * 3.0, "V2": 3 * 2.0 + 6 * 3.0})


def test_lasca_vai_com_a_vizinha_e_o_que_nao_tem_apoio_sai_dito():
    _p, e = _galpao(porticos=2)                              # vigas só até y = 5
    maior = [(0.0, 0.0, H), (12.0, 0.0, H), (12.0, 5.2, H), (0.0, 5.2, H)]
    _deck(e, maior)
    assert sum(v[1] for v in _por_apoio(e).values()) == pytest.approx(12 * 5.2 * Q) and csd.do_edificio(e)[1] == []
    e.conjuntos_metalicos.clear()
    maior = [(0.0, 0.0, H), (12.0, 0.0, H), (12.0, 7.0, H), (0.0, 7.0, H)]
    _deck(e, maior)
    assert sum(v[1] for v in _por_apoio(e).values()) == pytest.approx(12 * 5 * Q)
    assert "24,0 m² sem duas vigas" in csd.do_edificio(e)[1][0][1]


def test_quando_nao_leva_carga():
    _p, e = _galpao()
    _deck(e, leva_carga=False)
    _por(e, cj.AREA, [(0.0, 0.0, 0.0), (12.0, 0.0, 0.0), (12.0, 0.0, H), (0.0, 0.0, H)], normal=(0.0, -1.0, 0.0))        # de pé
    assert csd.do_edificio(e) == ([], [])


def test_painel_sem_concreto_leva_so_o_peso_dele():
    _p, e = _galpao()
    _deck(e, linha="Painel Wall", produto="Painel Wall 1,20 × 2,50 m", espessura="40 mm", revestimento=0.0)
    assert sum(v[0] for v in _por_apoio(e).values()) == pytest.approx(60 * 32.0 * 9.80665e-3)


def _portico_carregado(p, e):
    from estructo.analitico.portico import gerar
    return ac.carregar_portico(p, e, gerar(p, e))


def _fz(snap, elemento, caso):
    return -sum(c.forca[2] for c in snap.cargas_concentradas if c.caso == caso and c.origem[0].elemento_id == elemento.id)


def test_a_carga_chega_ao_portico_e_ao_somatorio():
    p, e = _galpao()
    barra = _barra(e, 6.0)
    _deck(e)
    v1, v2 = e.pavimentos[-1].vigas
    snap = _portico_carregado(p, e)
    # 3 m, 6 m e 3 m de laje por 5 m de viga
    assert [_fz(snap, x, "Variável") for x in (v1, barra, v2)] == pytest.approx([15 * Q, 30 * Q, 15 * Q], rel=1e-4)
    assert [_fz(snap, x, "Permanente") for x in (v1, barra, v2)] == pytest.approx([15 * G, 30 * G, 15 * G], rel=1e-4)
    # momento estático: a resultante no meio do trecho (y = 2,5), longe do meio da viga (y = 7,5)
    geo = ac._Geometria(snap)
    ys = 0.0
    for c in snap.cargas_concentradas:
        if c.caso == "Variável" and c.origem[0].elemento_id == v1.id:
            a, b, comp = geo.trecho(c.barra_id)
            ys += -c.forca[2] * (a[1] + c.posicao / comp * (b[1] - a[1])) + c.momento[0]
    assert ys == pytest.approx(15 * Q * 2.5, rel=1e-3)
    s = som.somar(p, e, e.pavimentos[-1].id)
    do_deck = [x for x in s.parcelas if x.parte.startswith("steel_deck")]
    assert sum(x.total for x in do_deck) == pytest.approx(60 * (G + Q)) and {x.elemento_id for x in do_deck} == {v1.id, v2.id, barra.id}


def test_so_as_cargas_mudam_a_assinatura():
    from estructo.memoria_global import conteudo_do_modelo
    p, e = _galpao()
    antes, conteudo = assinaturas(e), conteudo_do_modelo(p, e)
    c = _deck(e, leva_carga=False)
    assert assinaturas(e) == antes and conteudo_do_modelo(p, e) == conteudo
    c.parametros["leva_carga"] = True
    com = assinaturas(e)
    assert com != antes and conteudo_do_modelo(p, e) != conteudo
    c.parametros["sobrecarga"] = 3.0
    assert assinaturas(e) != com
    c.parametros["sobrecarga"] = Q
    e.barras_metalicas.append(bm.BarraMetalica(nome="B1", inicio=(6.0, 0.0, H), fim=(6.0, 5.0, H), perfil="W 200 × 15,0"))
    a = assinaturas(e)
    c.parametros["sobrecarga"] = 3.0
    assert {k for k, v in assinaturas(e).items() if v != a[k]} == {"edificio", e.pavimentos[-1].id}


# --- a fôrma contínua na concretagem --------------------------------------------------------------------------------
MF75, D125 = pr.PRODUTOS["MF-75"], ct.DE_FABRICA["MF-75", "1,25 mm"]


def _itens(itens) -> dict:
    return {x.nome: x for x in itens}


def test_viga_continua_contra_as_solucoes_exatas():
    um = lm._Continua(3.0, [0.0, 3.0], 1000.0)
    assert um.momento[:, 0].max() == pytest.approx(9 / 8) and um.reacoes[:, 0] == pytest.approx([1.5, 1.5])
    assert um.flechas.max() == pytest.approx(5 * 81 / (384 * 1000)) and um.linha.max() == pytest.approx(3 / 4)
    # dois vãos iguais de L = 2: carregados os dois, qL²/8 no apoio e 1,25 qL de reação; um só, 49/512 qL² no vão e metade no apoio
    dois = lm._Continua(4.0, [0.0, 2.0, 4.0], 1.0)
    meio = dois.apoios[1]
    assert dois.momento.sum(axis=1)[meio] == pytest.approx(-4 / 8) and dois.reacoes.sum(axis=1) == pytest.approx([0.75, 2.5, 0.75])
    assert dois.momento[:, 0].max() == pytest.approx(49 / 512 * 4, rel=1e-3) and dois.momento[meio, 0] == pytest.approx(-4 / 16)
    assert abs(dois.cortante.sum(axis=2)).max() == pytest.approx(5 / 8 * 2)
    # balanço de 1 m além do vão de 3 m: −q/2 no apoio, R = (1·3,5/3, ...) por equilíbrio
    ponta = lm._Continua(4.0, [0.0, 3.0], 1.0)
    assert ponta.momento[ponta.apoios[1], 1] == pytest.approx(-0.5) and ponta.reacoes[:, 1] == pytest.approx([-0.5 / 3, 3.5 / 3])


def test_concretagem_de_um_vao_a_mao():
    """MF-75 de 1,25 mm, 2,70 m, laje de 15 cm: chapa 0,1435 e concreto 2,8125 kN/m². De projeto, 1,15·0,1435 + 1,30·2,8125 = 3,8213 kN/m², mais
    1,30·1,0 de gente ou 1,30·2,2 = 2,86 kN/m no meio do vão."""
    itens, faltou, notas = lm.concretagem(MF75, D125, 2.7, [0.0, 2.7], 0, 0.1435, 2.8125)
    x = _itens(itens)
    assert faltou == [] and notas == []
    m = 3.8213 * 2.7 ** 2 / 8 + max(1.3 * 2.7 ** 2 / 8, 2.86 * 2.7 / 4)
    assert x["Momento positivo na fôrma"].solicitante == pytest.approx(m, rel=1e-4)
    assert x["Momento positivo na fôrma"].limite == pytest.approx(40.599e-6 * 280e3 / 1.1)                    # 10,334 kN·m/m
    assert x["Reação na ponta da fôrma"].solicitante == pytest.approx((3.8213 + 1.3) * 1.35, rel=1e-4)
    # 5·2,956·2,7⁴/(384·200e6·1,666741e-6) = 6,136 mm contra 2700/180 = 15 mm
    assert x["Flecha da fôrma"].solicitante == pytest.approx(6.136, abs=0.002) and x["Flecha da fôrma"].limite == pytest.approx(15.0)
    # alma: h = √(75² + 18²) = 77,13 mm; h/t = 63,7 < 1,08·√(200000·5/280) = 64,54: 0,6·280·77,13·1,21/1,1 = 14,253 kN; duas a cada 274 mm, na vertical
    assert x["Força cortante na fôrma"].limite == pytest.approx(14.253 * 2 / 0.274 * 75 / 77.13, rel=1e-3)


def test_sequencia_de_concretagem_e_escora():
    """Dois vãos de 3 m: a chapa em toda parte, o concreto e a gente só no vão que piora."""
    x = _itens(lm.concretagem(MF75, D125, 6.0, [0.0, 3.0, 6.0], 0, 0.1435, 2.8125)[0])
    qa, qc, qs = 1.15 * 0.1435, 1.3 * 2.8125, 1.3
    assert x["Momento negativo na fôrma"].solicitante == pytest.approx((qa + qc + qs) * 9 / 8, rel=1e-3)
    # positivo: a linha de 2,86 kN/m manda; o máximo dela em dois vãos é 0,2075·P·L (tabela clássica)
    pos = (9 / 128 * qa + 49 / 512 * qc) * 9 + 0.2074 * 2.86 * 3
    assert x["Momento positivo na fôrma"].solicitante == pytest.approx(pos, rel=0.01)
    assert x["Reação no apoio interno da fôrma"].solicitante == pytest.approx(1.25 * 3 * (qa + qc + qs), rel=1e-6)
    com = _itens(lm.concretagem(MF75, D125, 6.0, [0.0, 6.0], 1, 0.1435, 2.8125)[0])               # uma escora no meio de 6 m: os mesmos dois vãos
    assert {k: v.solicitante for k, v in com.items()} == pytest.approx({k: v.solicitante for k, v in x.items()})


def test_empocamento():
    """4,5 m com a chapa de 0,80: 5·2,904·4,5⁴/(384·200e6·1,017138e-6) = 76,2 mm > 4500/250; o concreto ganha 25·0,7·0,0762 = 1,334 kN/m²."""
    d = ct.DE_FABRICA["MF-75", "0,80 mm"]
    itens, _f, notas = lm.concretagem(MF75, d, 4.5, [0.0, 4.5], 0, 0.0919, 2.8125)
    w = 5 * 2.9044 * 4.5 ** 4 / (384 * 200e6 * 1.017138e-6)
    assert "1,33 kN/m²" in notas[0]
    assert _itens(itens)["Flecha da fôrma"].solicitante == pytest.approx(1000 * w * (2.9044 + 17.5 * w) / 2.9044, rel=1e-4)
    assert _itens(itens)["Flecha da fôrma"].limite == pytest.approx(20.0) and not _itens(itens)["Flecha da fôrma"].ok


# --- a laje mista ---------------------------------------------------------------------------------------------------
def test_momento_resistente_contra_exemplo_publicado():
    """TCC UniEVANGÉLICA 2018, pp. 54 a 60: MF-75 de 1,25 mm, laje de 15 cm, fck 20. Ele usa 1,15 no aço, da edição de 2008: Npa = 431,20 kN, bloco de
    35,51 mm e 40,76 kN·m. Com fy·1,10/1,15 a nossa conta tem de dar o mesmo; e à mão, com 1,10: Npa = 450,80 kN, a = 37,13 mm, 42,25 kN·m."""
    assert lm.momento_resistente(MF75, replace(D125, fy=280 * 1.10 / 1.15), 0.15, 20) == pytest.approx(40.76, abs=0.02)
    assert lm.momento_resistente(MF75, D125, 0.15, 20) == pytest.approx(450.8 * (0.11228 - 0.037125 / 2), rel=1e-4)
    assert lm.momento_resistente(MF75, D125, 0.09, 20) is None                         # 37 mm de bloco em 15 mm de concreto


def test_cisalhamento_longitudinal_contra_exemplo_publicado():
    """CILAMCE 2019, laje de dF = 110 mm e 2,50 m com m = 74,5849 e k = −0,0117, γsl = 1,20 e γf = 1,40: sobrecarga de 2,32 kN/m² com 3,025 de
    peso próprio."""
    d = ct.DadosDeck(area=953.25, cg=0.0, m=74.5849, k=-0.0117, gama_sl=1.20)
    v = lm.cisalhamento_longitudinal(d, 0.110, 2.5)
    assert v * 2 / 2.5 / 1.4 - 3.025 == pytest.approx(2.32, abs=0.01)


def test_cortante_vertical_a_mao():
    """fck 25: τ = 0,25·0,21·25^(2/3)/1,4 = 0,32063 MPa. Nervura de 119 mm embaixo que abre 0,48 por mm: Av = 119·150 + 0,48·150²/2 = 23250 mm² a cada
    274 mm = 84,854 mm²/mm; 0,32063·1,2·84,854 = 32,65 kN/m."""
    assert lm.nervura(MF75, 0.15) == pytest.approx((0.119, 0.02325))
    assert lm.cortante_vertical(MF75, 0.15, 25) == pytest.approx(32.65, abs=0.01)


def test_inercia_mista_por_lamelas():
    """A mesma seção somada lamela a lamela, com o eixo neutro achado por bisseção na fissurada."""
    ht, fck = 0.15, 25
    n = 2 * 200_000 / (0.8625 * 5600 * 5)                          # αi = 0,8 + 0,2·25/80
    a, i, df = 1771e-6, 1.666741e-6, 0.15 - 0.03772
    ys = (np.arange(30000) + 0.5) * ht / 30000                     # de cima para baixo
    larg = np.where(ys < 0.075, 1.0, (0.119 + 0.018) / 0.274) / n
    dy = ht / 30000

    def seca(corte):
        b = np.where(ys < corte, larg, 0.0) * dy
        y = (b @ ys + a * df) / (b.sum() + a)
        return y, b @ (ys - y) ** 2 + a * (df - y) ** 2 + i
    lo, hi = 0.0, ht
    for _ in range(60):
        x = (lo + hi) / 2
        lo, hi = (x, hi) if seca(x)[0] > x else (lo, x)
    assert lm.inercia_mista(MF75, D125, ht, fck) == pytest.approx((seca(lo)[1] + seca(ht)[1]) / 2, rel=2e-3)


def test_em_servico():
    """1,25·0,1435 + 1,35·2,8125 + 1,5·1,0 + 1,5·2,5 = 9,2262 kN/m² em 2,70 m."""
    d = replace(D125, m=150.0, k=0.02)
    itens, faltou = lm.em_servico(MF75, d, 2.7, 0.15, 25, 0.1435, 2.8125, 1.0, 2.5)
    x = _itens(itens)
    assert faltou == [] and x["Momento positivo"].solicitante == pytest.approx(9.2262 * 2.7 ** 2 / 8, rel=1e-4)
    assert x["Cisalhamento longitudinal"].solicitante == x["Força cortante vertical"].solicitante == pytest.approx(9.2262 * 1.35, rel=1e-4)
    assert x["Flecha da sobrecarga"].limite == pytest.approx(2700 / 350)


# --- catálogo -------------------------------------------------------------------------------------------------------
def test_sem_m_e_k_nem_tabela_sai_nao_verificado():
    _p, e = _galpao()
    for x in (3.0, 6.0, 9.0):
        _viga(e, x)
    _deck(e, espessura="1,25 mm")
    r, = lm.do_edificio(e)
    assert r.maior_vao == pytest.approx(3.0) and all(x.ok for x in r.itens) and r.situacao == "Não verificada"
    assert len(r.sem_verificar) == 1 and "m e k" in r.sem_verificar[0]
    # a tabela do fabricante responde por ele, sem interpolar: altura igual ou abaixo, vão igual ou acima
    tabela = ((0.14, 3.0, 9.0), (0.15, 2.5, 8.0), (0.15, 3.2, 4.0), (0.16, 3.2, 20.0))
    e.catalogo_steel_deck = ct.com_mudanca(e, "MF-75", "1,25 mm", replace(D125, tabela=tabela))
    r, = lm.do_edificio(e)
    x = _itens(r.itens)["Sobrecarga da tabela do fabricante"]
    assert r.situacao == "Atende" and (x.solicitante, x.limite) == pytest.approx((3.5, 4.0))
    assert ct.com_mudanca(e, "MF-75", "1,25 mm", D125) == {}
    assert lm.Item("", "", 1.0002, 1.0, "", "").quanto == "101 %" and lm.Item("", "", 0.9999, 1.0, "", "").quanto == "100 %"


def test_chapa_sem_dados_nao_passa_calada():
    _p, e = _galpao()
    _viga(e, 6.0)
    _deck(e, produto="MF-50", espessura="0,95 mm")
    r, = lm.do_edificio(e)
    assert r.situacao == "Não verificada" and len(r.sem_verificar) == 3
    e.catalogo_steel_deck = {"MF-50 | 0,95 mm": {"t": 0.91, "fy": 280, "inercia": -1}}
    with pytest.raises(ValueError, match="Inércia"):
        ct.dados(e, "MF-50", "0,95 mm")


def test_tabela_por_csv():
    texto = ("fôrma;espessura;altura da laje (mm);vão (m);sobrecarga;unidade;fonte\nMF-75;0,80 mm;150;2,50;1000;kgf/m²;teste\n"
             "MF-75;0,80 mm;150;3,00;6,5;kN/m²;teste\n")
    e = _galpao()[1]
    e.catalogo_steel_deck = ct.importar(e, texto)
    d = ct.dados(e, "MF-75", "0,80 mm")
    assert d.tabela == ((0.15, 2.5, pytest.approx(9.80665)), (0.15, 3.0, 6.5)) and d.area == 1112
    assert ct.sobrecarga_da_tabela(d, 0.17, 2.6) == 6.5 and ct.sobrecarga_da_tabela(d, 0.15, 3.1) is None and ct.sobrecarga_da_tabela(d, 0.14, 2.0) is None
    for errado, motivo in ((texto.replace("MF-75;0,80 mm;150;2", "MF-99;0,80 mm;150;2"), "MF-99"), (texto.replace("kgf/m²", "lb"), "lb"), ("a;b\n", "fôrma"),
                           (texto.replace(";1000;", ";100;"), "crescer")):
        with pytest.raises(ValueError, match=motivo):
            ct.importar(e, errado)


def test_catalogo_vai_e_volta_no_arquivo_e_nao_muda_a_analise():
    from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
    p, e = _galpao()
    antes = assinaturas(e)
    e.catalogo_steel_deck = ct.com_mudanca(e, "MF-75", "0,80 mm", replace(D125, tabela=((0.15, 3.0, 4.0),)))
    assert assinaturas(e) == antes
    volta = de_dicionario(para_dicionario(p)).edificios[0]
    assert ct.dados(volta, "MF-75", "0,80 mm") == ct.dados(e, "MF-75", "0,80 mm")


def test_grelha_e_emenda_fora_do_apoio():
    """A mesma carga na grelha do pavimento, e a chapa que não alcança o apoio sai dita."""
    from estructo.analitico.grelha import gerar as gerar_grelha
    p, e = _galpao()
    _deck(e)
    pav = e.pavimentos[-1]
    snap = ac.carregar_grelha(p, e, gerar_grelha(p, e, pav.id), pav.id)
    assert sum(_fz(snap, v, "Variável") for v in pav.vigas) == pytest.approx(60 * Q, rel=1e-4)
    e.conjuntos_metalicos[0].parametros["comprimento"] = 7.0                 # emenda no meio dos 12 m
    r, = lm.do_edificio(e)
    assert r.itens == () and "emenda fora dos apoios" in r.sem_verificar[0] and r.situacao == "Não verificada"


def test_central_e_relatorio():
    from types import SimpleNamespace

    from estructo.aco import relatorio as ra
    from estructo.aco.verificacao_edificio import ResultadoMetalicas
    from estructo.modelo import barras_de_aco as ba
    p, e = _galpao()
    _viga(e, 6.0)
    _deck(e)                                                 # vãos de 6 m com a chapa de 0,80 mm: não passa
    avisos = {a.codigo: a for a in ba.avisos_da_central(p, e)}
    assert avisos["LMX-01"].gravidade == "erro" and "MF-75" in avisos["LMX-01"].mensagem
    assert "m e k" in avisos["LMX-02"].mensagem
    texto = ra.pagina(SimpleNamespace(projeto=p, edificio=e, resultado=SimpleNamespace(metalicas=ResultadoMetalicas())))
    assert "Lajes de steel deck" in texto and "Flecha da fôrma" in texto and "Não atende" in texto


# --- tela -----------------------------------------------------------------------------------------------------------
def test_janela_e_desfazer(qtbot, monkeypatch, tmp_path):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import laje_mista as jl
    p, e = _galpao()
    for x in (3.0, 6.0, 9.0):
        _viga(e, x)
    _deck(e, espessura="1,25 mm")
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.definir_projeto(p)
    abertas = []
    monkeypatch.setattr(jl.JanelaLajeMista, "exec", lambda self: abertas.append(self))
    janela.abrir_laje_mista()
    w = abertas[0]
    assert w.areas.item(0, 7).text() == "Não verificada" and w.forma.currentText() == "MF-75" and w.espessura.currentText() == "1,25 mm"
    assert w.itens.rowCount() == len(w.resultados[0].itens) and "m e k" in w.recados.text()
    assert w.digitado() == ct.DE_FABRICA["MF-75", "1,25 mm"]                    # abrir e aplicar não arredonda nada
    w.campos["m"].setText("150")
    w.campos["k"].setText("0,02")
    w.aplicar()
    assert w.areas.item(0, 7).text() == "Atende" and e.catalogo_steel_deck["MF-75 | 1,25 mm"]["m"] == 150
    janela.pilha_desfazer.undo()
    assert e.catalogo_steel_deck == {}
    w._ler_catalogo()
    w.campos["area"].setText("abc")
    w.aplicar()
    assert "abc" in w.aviso.text() and e.catalogo_steel_deck == {}
    w._ler_catalogo()
    arquivo = tmp_path / "t.csv"
    arquivo.write_text("fôrma;espessura;altura da laje (mm);vão (m);sobrecarga;unidade\nMF-75;1,25 mm;150;3,00;3,0;kN/m²\n", encoding="utf-8")
    w.importar(str(arquivo))
    assert w.tabela.item(0, 2).text() == "3,00" and w.areas.item(0, 7).text() == "Não atende"          # 3,5 contra 3,0
    w.botao_fabrica.click()
    assert e.catalogo_steel_deck == {}


def test_laje_de_concreto_no_mesmo_lugar_avisa():
    from estructo.modelo import fechamentos as fc
    _p, e = _galpao()
    c = _deck(e)
    assert not any("laje lançada" in a for a in fc.paginar(e, c).avisos)
    e.pavimentos[-1].lajes.append(el.Laje(nome="L1", contorno=[(1.0, 1.0), (4.0, 1.0), (4.0, 4.0), (1.0, 4.0)]))
    assert any("laje lançada aqui (L1)" in a for a in fc.paginar(e, c).avisos)


# --- o que a revisão independente achou -----------------------------------------------------------------------------
def test_andar_repetido_com_a_carga_em_outro_lugar_tem_grelha_propria():
    from estructo.analitico import grelha_repetida as rep
    p, e = _galpao()
    pav = e.pavimentos[-1]
    pav.repeticoes = 3

    def area(y0, y1, z):
        return [(0.0, y0, z), (12.0, y0, z), (12.0, y1, z), (0.0, y1, z)]
    _deck(e, area(0.0, 5.0, H))
    _deck(e, area(5.0, 10.0, 2 * H))
    assert rep.representante(p, e, pav.id, 2) == 2
    e.conjuntos_metalicos[1].pontos = area(0.0, 5.0, 2 * H)
    assert rep.representante(p, e, pav.id, 2) == 1


def test_viga_em_outra_cota_nao_apoia_a_laje():
    from estructo.modelo import NivelAuxiliar
    _p, e = _galpao()
    v = _viga(e, 6.0)
    _deck(e)
    assert set(_por_apoio(e)) == {"V1", "V6", "V2"}
    v.dfs_fim = 3.0
    assert set(_por_apoio(e)) == {"V1", "V2"}
    v.dfs_fim = None
    e.pavimentos[-1].niveis_auxiliares.append(NivelAuxiliar(numero=1, desnivel=1.5))
    v.nivel_auxiliar = 1
    assert set(_por_apoio(e)) == {"V1", "V2"}


def test_viga_obliqua_e_macro_invalida_saem_ditas():
    from estructo.modelo import fechamentos as fc
    _p, e = _galpao()
    e.pavimentos[-1].vigas.append(el.Viga(nome="V9", pontos=[(5.0, 0.0), (7.0, 5.0)], perfil="W 200 × 15,0"))
    c = _deck(e)
    assert any("V9: oblíqua" in a for a in fc.paginar(e, c).avisos) and "V9 é oblíqua" in csd.do_edificio(e)[1][0][1]
    c.parametros["espessura"] = "9 mm"
    assert csd.do_edificio(e)[0] == [] and "não entra na análise" in csd.do_edificio(e)[1][0][1]


def test_area_que_passa_centimetros_da_ponta_nao_perde_carga():
    p, e = _galpao(porticos=2)
    _deck(e, [(0.0, -0.04, H), (12.0, -0.04, H), (12.0, 5.04, H), (0.0, 5.04, H)])
    snap = _portico_carregado(p, e)
    assert sum(_fz(snap, v, "Variável") for v in e.pavimentos[-1].vigas) == pytest.approx(12 * 5.08 * Q, rel=1e-6)


def test_area_gravada_antes_abre_sem_levar_carga():
    from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
    p, e = _galpao()
    c = _deck(e, leva_carga=True)
    assert csd.do_edificio(de_dicionario(para_dicionario(p)).edificios[0])[0]
    for chave in ("leva_carga", "revestimento", "sobrecarga"):
        c.parametros.pop(chave, None)
    assert csd.do_edificio(de_dicionario(para_dicionario(p)).edificios[0]) == ([], [])
