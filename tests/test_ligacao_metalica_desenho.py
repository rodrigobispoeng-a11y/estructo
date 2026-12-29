"""MET.13b: detalhe da ligação metálica em DXF. Oráculos: medidas e contas feitas à mão com as entradas (nas docstrings) e a tabela de comprimento de
parafuso da especificação RCSC (porca pesada mais ponta), por diâmetro."""
from __future__ import annotations

import math
import re
from dataclasses import replace
from itertools import combinations, pairwise

import ezdxf
import numpy as np
import pytest
from shapely.geometry import LineString

from estructo.aco import ancoragem as anc
from estructo.aco import base_pilar as bp
from estructo.aco import ligacao_canto
from estructo.aco import ligacao_livres as ll
from estructo.aco import ligacao_contravento as cv
from estructo.aco import ligacao_emendas as em
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se
from estructo.aplicacoes import ligacao_metalica_desenho as de
from estructo.desenho import dxf_documento as dx

ACO = lm.Aco("aço", 345.0, 450.0)
VIGA, PILAR = lt.Barra("Viga", se.secao("W 310 × 38,7"), ACO), lt.Barra("Pilar", se.secao("W 250 × 73,0"), ACO)
L25 = se.secao('L 2.1/2" × 1/4"')


EMENDAS = {lt.EMENDA_PILAR: ("W 310 × 38,7", "W 310 × 52,0", {}), "duplas": ("W 310 × 97,0", "W 310 × 97,0", {"mesas": em.DUPLAS, "encostadas": False}),
           "chapas": ("W 250 × 73,0", "W 310 × 97,0", {"como": em.CHAPAS, "alinhado": em.DIREITA}), lt.EMENDA_L: ('L 3" × 5/16"', "", {}), "dupla": ('L 3" × 5/16"', "", {"barra": em.L_DUPLA}),
           "traspasse": ('L 4" × 3/8"', "", {"barra": em.TRASPASSE})}         # MET.14l: pilar de cima, de baixo e escolhas


def parametros(tipo: str) -> lt.Parametros:
    if tipo == lt.TRELICA:
        p = lt.sugerir(tipo, None, PILAR, diagonais=[lt.Diagonal(lt.Barra(n, L25, ACO), a, 2) for n, a in (("D1", 45), ("D2", -45))])
        p.casos = {"ELU 1": (60.0, -60.0)}
    elif tipo == lt.CANTO:                                  # AS.4s
        p = ligacao_canto.sugerir(VIGA, PILAR, [lt.Diagonal(lt.Barra(n, L25, ACO), a, 2) for n, a in (("D1", -10), ("D2", -60))], 20.0)
        p.casos = {"ELU 1": (-60.0, 0.0, -5.0, 0.0, 3.0, 0.0, 60.0, -60.0)}
    elif tipo == lt.CONTORNO:
        p = lt.Parametros(tipo=tipo, viga=VIGA, pilar=PILAR, contra=cv.Contravento(segunda=replace(VIGA, nome="Segunda viga")))
        p = cv.sugerir(p, [lt.Diagonal(lt.Barra("D1", L25, ACO), 45.0, 2)])
        p.casos = {"A": (50.0,)}
    elif tipo == lt.CRUZAMENTO:
        p = cv.sugerir(lt.Parametros(tipo=tipo), [lt.Diagonal(lt.Barra(n, L25, ACO), a, 3) for n, a in (("D1", 45), ("D2", -45))])
        p.casos = {"ELU 1": (60.0, -60.0)}
    elif tipo in EMENDAS:
        cima, baixo, k = EMENDAS[tipo]
        barra = lambda n, s: lt.Barra(n, se.secao(s), ACO)  # noqa: E731
        p = lt.sugerir(lt.EMENDA_PILAR if baixo else lt.EMENDA_L, barra("Pilar de cima" if baixo else "Barra", cima), barra("Pilar de baixo", baixo) if baixo else None, emenda=em.Emenda(**k))
        p.casos = {"ELU 1": (-300.0, 0.0, 20.0, 0.0, 30.0, 0.0) if baixo else (80.0,)}
    else:
        p = lt.sugerir(tipo, VIGA, PILAR)
        p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 5.0, 0.0)}
    return p


def resultado(g: lm.Ligacao, fator: float = 1.0) -> lm.Resultado:
    """O desenho só usa a ligação e o veredito; a análise fica de fora."""
    caso = lm.ResultadoCaso("ELU 1", fator, "", *(np.zeros(0),) * 3, {}, {}, np.zeros(6), 0.0)
    return lm.Resultado(g, np.zeros(0), np.zeros(0), np.zeros(0), [caso], [])


def textos(doc) -> list[str]:
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


@pytest.mark.parametrize("tipo", list(lt.TIPOS))
def test_todo_tipo_sai_em_dxf_que_se_le(tipo, tmp_path):
    p = parametros(tipo)
    doc = de.documento(resultado(lt.montar(p)), "LM1", de.perfis_dos(p))
    dx.exportar(doc, str(tmp_path / "a.dxf"))
    lido = ezdxf.readfile(tmp_path / "a.dxf")
    assert not lido.audit().errors
    no_dxf = {e.dxf.text for e in lido.modelspace().query("TEXT")}
    assert {"LM1", "CORTE A-A", "LISTA DE MATERIAIS"} <= no_dxf | {t.replace("%%c", "ø") for t in no_dxf}
    titulo = next(o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == "LM1")
    assert titulo.altura_texto == pytest.approx(4.0)
    assert not any("ATENÇÃO" in t for t in textos(doc))


def test_comprimento_do_parafuso():
    """RCSC: 3/4" pede o aperto + 1" + 5/32" da arruela: 30,2 mm (16 + 14,2) → 2,345" → 2 1/2". Com 25,4 mm exatos: 2,156" → 2 1/4". M20 com 30 mm:
    entre 3/4" e 7/8", 1" + 1/8"·(20/25,4 − 0,75)/0,125 = 1,0374" → 30 + 4 + 26,35 = 60,35 → 65 mm."""
    assert de.comprimento_do_parafuso(30.2, 19.05) == '2 1/2"'
    assert de.comprimento_do_parafuso(25.4, 19.05) == '2 1/4"'
    assert de.comprimento_do_parafuso(30.0, 20.0) == "65 mm"
    assert (de.bitola(19.05), de.bitola(20.0)) == ('3/4"', "20 mm")


def test_lista_da_chapa_de_topo():
    """Chapa de 16 × (165 + 20) × 410: 0,016·0,185·0,410·7850 = 9,527 kg. Quatro enrijecedores de 8 mm, iguais dos dois lados da alma, numa linha só:
    entre mesas 253 − 2·14,2 = 224,6; largura 254/2 − 8,6/2 = 122,7, menos dois cantos de 25 × 25 → 4·0,008·(0,2246·0,1227 − 0,025²)·7850 = 6,766 kg."""
    p = parametros(lt.TOPO)
    p.sobra_sup, p.sobra_inf, p.sobra_lat = 80.0, 20.0, 10.0
    linhas = {q.descricao.split(" CH")[0].split(" ø")[0]: q for q in de.lista_de_materiais(lt.montar(p))}
    topo, enr, par = linhas["Chapa de topo"], linhas["Enrijecedor"], linhas["Parafuso"]
    assert (topo.n, topo.descricao, topo.peso) == (1, "Chapa de topo CH 16 x 185 x 410", pytest.approx(9.527, abs=2e-3))
    assert (enr.n, enr.descricao, enr.peso) == (4, "Enrijecedor CH 8 x 122,7 x 224,6", pytest.approx(6.766, abs=5e-3))
    assert (par.n, par.descricao) == (6, 'Parafuso ø 3/4" x 2 1/2", porca e arruela')
    doc = de.documento(resultado(lt.montar(p)), "LM1")
    assert {"25", "174,6", "97,7", "122,7", "224,6"} <= set(textos(doc)) and not any("concordância" in t for t in textos(doc))


def test_cantoneira_e_uma_posicao_com_a_quina_contada_uma_vez():
    """2 L de abas b e espessura t: (2b − t)·t·comprimento."""
    p = parametros(lt.CANTONEIRAS)
    (q,) = de.posicoes(lt.montar(p))
    b, t, h = p.largura_chapa / 1000, p.t_chapa / 1000, p.altura_chapa / 1000
    assert q.n == 2 and len(q.folhas) == 2 and q.peso == pytest.approx((2 * b - t) * t * h * 7850, rel=1e-4)
    assert all(f.largura == pytest.approx(b, abs=1e-5) for f in q.folhas)


def test_folha_poe_os_furos_no_lugar():
    """Chapa simples de 85 mm por fora da face do pilar: a borda à esquerda é a soldada, e os furos ficam a 45 mm dela, de 60 em 60."""
    p = parametros(lt.CHAPA_SIMPLES)
    p.altura_chapa, p.furos.posicoes = 250.0, [(45.0, z) for z in (-90.0, -30.0, 30.0, 90.0)]
    g = lt.montar(p)
    f = de.folha(g, g.peca("Chapa simples"))
    assert sorted((round(1000 * x, 1), round(1000 * y, 1)) for x, y, _ in f.furos) == [(45.0, y) for y in (35.0, 95.0, 155.0, 215.0)]
    alma = de.folha(g, g.peca("Viga alma"))
    assert alma.abertas == ("dir",) and alma.altura == pytest.approx(0.310, abs=1e-5)       # até a face de fora das mesas
    assert sorted({round(1000 * x, 1) for x, _, _ in alma.furos}) == [35.0]                 # da ponta da viga


def test_o_que_fica_atras_sai_tracejado():
    """Vista de lado, com o observador em −Y: a chapa simples fica do outro lado da alma da viga e só aparece por fora dela, na folga."""
    g = lt.montar(parametros(lt.CHAPA_SIMPLES))
    v = de.projetar(de.Vista(de.X, de.Z), de.solidos(g))
    chapa = [t for t in v.tracos if t.solido.nome == "Chapa simples"]
    ponta = min(q[:, 0].min() for q in g.peca("Viga alma").poligonos)
    assert {t.oculta for t in chapa} == {True, False}
    assert all(max(x for x, _ in t.linha.coords) <= ponta + 1e-4 for t in chapa if not t.oculta)
    face = v.no_papel([PILAR.secao.h / 2, 0, 0])[0]
    inteira = sum(t.linha.length for t in chapa)
    assert inteira == pytest.approx(2 * (0.250 + g.peca("Chapa simples").poligonos[0][:, 0].max() - face), abs=2e-3)


def test_corte_mostra_o_perfil_da_viga():
    """A área cortada é a publicada do W 310 × 38,7, com os raios entre a alma e a mesa: 49,7 cm² (sem eles, 48,9)."""
    g = lt.montar(parametros(lt.TOPO))
    v, _ = de._plano_do_corte(g)
    de.projetar(v, de.solidos(g))
    (viga,) = v.cortadas
    assert viga.area * 1e6 == pytest.approx(4970, abs=10)
    x0, y0, x1, y1 = viga.bounds
    assert (x1 - x0, y1 - y0) == (pytest.approx(0.165, abs=1e-4), pytest.approx(0.310, abs=1e-4))


def test_solda_leva_a_perna_e_os_dois_lados():
    p = parametros(lt.TOPO)
    p.solda_mesa, p.solda_alma, p.enrijecedores = 5.0, 4.0, 0.0
    c = {q.de: q for q in de.cordoes(lt.montar(p))}
    assert set(c) == {"Viga mesa", "Viga alma"}
    assert (c["Viga mesa"].perna, c["Viga mesa"].bordas, c["Viga mesa"].dois_lados) == (pytest.approx(5 * 2 ** 0.5, abs=0.05), 2, True)
    assert (c["Viga alma"].perna, c["Viga alma"].bordas) == (pytest.approx(4 * 2 ** 0.5, abs=0.05), 1)


def test_base_leva_o_chumbador_e_a_placa_de_cisalhamento():
    p = parametros(lt.BASE)
    p.cortante, p.chave_altura, p.chave_largura, p.chave_t = bp.CHAVE, 120.0, 150.0, 19.0
    g = lt.montar(p)
    linhas = de.lista_de_materiais(g)
    chave = next(q for q in linhas if q.descricao.startswith("Placa de cisalhamento"))
    assert chave.descricao.endswith("CH 19 x 120 x 150") and chave.peso == pytest.approx(0.019 * 0.12 * 0.15 * 7850, rel=1e-6)
    assert [q.n for q in linhas if q.descricao.startswith("Chumbador")] == [len(p.furos.posicoes)]
    v = de.projetar(de.Vista(de.X, de.Z), de.solidos(g))
    assert {t.oculta for t in v.tracos if t.solido.nome == "Placa de cisalhamento"} == {True}      # dentro da argamassa e do bloco


def test_planta_da_base_nao_mostra_o_que_esta_dentro_do_bloco():
    p = parametros(lt.BASE)
    lt.ancorar(p, anc.GANCHO)
    g = lt.montar(p)
    v, _ = de._plano_do_corte(g)
    de.projetar(v, de.solidos(g))
    visiveis = [t.linha.bounds for t in v.tracos if not t.oculta and t.solido.nome == "B1"]
    lado = g.base.chumbadores[0].arruela[0] / 1000
    assert visiveis and max(x1 - x0 for x0, _, x1, _ in visiveis) == pytest.approx(lado, abs=1e-4)


def test_ligacao_que_nao_passa_sai_avisada():
    g = lt.montar(parametros(lt.TOPO))
    assert any("ATENÇÃO" in t for t in textos(de.documento(resultado(g, 0.8), "", {})))


def _caixa(o):
    a, h = o.anotacao, o.anotacao.altura_texto / 10
    return de._caixa_do_texto(np.array(a.pontos[0]) / (de.ESCALA / 100), a.texto, h, np.degrees(a.angulo))


ETIQUETA = re.compile(r"P\d+ - |\d+x |(D\w+ - )?(2 )?[WLUH]P? ")


@pytest.mark.parametrize("tipo, apoio", [(t, a) for t in lt.TIPOS for a in lt.APOIOS_DO_TIPO.get(t, (lt.MESA,)) if (t, a) != (lt.TRELICA, lt.ALMA)])
def test_etiqueta_fica_fora_das_pecas_e_das_cotas(tipo, apoio):
    """O texto não toca em traço nenhum do desenho (o dele fica por baixo), e a seta chega ao contorno da peça."""
    p = parametros(tipo) if apoio == lt.MESA else _apoiada(tipo, apoio)
    doc = de.documento(resultado(lt.montar(p)), "LM1", de.perfis_dos(p))
    caixas = [(o.anotacao.texto, _caixa(o)) for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto" and ETIQUETA.match(o.anotacao.texto)]
    riscos = [LineString(np.array(o.primitiva.pontos) / (de.ESCALA / 100)) for o in doc.objetos if o.primitiva is not None and len(o.primitiva.pontos) > 1]
    assert len(caixas) >= 3
    assert not [t for t, c in caixas if any(c.intersects(r) for r in riscos)]


def test_etiquetas_como_nas_pranchas_do_escritorio():
    """«P1 - Ch 250x100x8mm», o perfil sem o nome da barra e o parafuso com a quantidade na frente. O pilar é lido de baixo para cima, ao lado dele."""
    p = parametros(lt.TOPO)
    doc = de.documento(resultado(lt.montar(p)), "LM1", de.perfis_dos(p))
    t = textos(doc)
    assert {"W 310x38,7", "W 250x73,0", '6x ASTM A325 ø 3/4" x 2 1/2"'} <= set(t) and any(x.endswith("- Ch 410x185x16mm") for x in t)
    assert not any("Viga: " in x or "Pilar: " in x for x in t)
    (pilar,) = [o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == "W 250x73,0"]
    assert np.degrees(pilar.angulo) == pytest.approx(90.0, abs=0.5)


def test_cada_seta_chega_num_ponto_so_dela():
    p = parametros(lt.TOPO)
    g = lt.montar(p)
    q = de._Quadro(f := de._Prancha(de.ESCALA, de.ESCALA_CHAPA, de.pd.ESTILOS[de.pd.MODELO_LANCE]), de.projetar(de.Vista(de.X, de.Z), de.solidos(g)), (0.0, 0.0))
    q.desenhar()
    e = de._Etiquetas(f, q)
    e.por(de._etiquetas_das_pecas(g, q, de.posicoes(g), de.perfis_dos(p)))
    pontas = [s.coords[-1] for s in e.setas]
    assert len(pontas) >= 4 and min(np.hypot(a[0] - b[0], a[1] - b[1]) for a, b in combinations(pontas, 2)) > 0.3


def _sobrepostos(doc) -> list[tuple[str, str]]:
    from shapely.strtree import STRtree
    m, caixas = de.ESCALA / 100, []
    for o in doc.objetos:
        if o.anotacao is None or o.anotacao.tipo != "Texto":
            continue
        a, h = o.anotacao, o.anotacao.altura_texto / 10
        g, c = a.angulo, np.array(a.pontos[0]) / m
        u, n = np.array([np.cos(g), np.sin(g)]), np.array([-np.sin(g), np.cos(g)])
        caixas.append((LineString([c + n * h / 2, c + n * h / 2 + u * de.largura(a.texto, h)]).buffer(h / 2 - 0.02, cap_style="flat"), a.texto))
    arvore = STRtree([c for c, _ in caixas])
    return [(caixas[i][1], caixas[j][1]) for i in range(len(caixas)) for j in arvore.query(caixas[i][0])
            if i < j and caixas[i][0].intersection(caixas[j][0]).area > 2e-3]


@pytest.mark.parametrize("banzo, furacao", (('L 3" × 5/16"', "aba na chapa (Banzo)"), ('U 4" × 8,04', "alma (Banzo)"), ('U 8" × 17,10', "alma (Banzo)")))
@pytest.mark.parametrize("angulos", ((45, -45), (45, 0, -45), (0,), (60, -30)))
def test_banzo_parafusado_no_detalhe(banzo, furacao, angulos):
    """A chapa sem solda, a furação do banzo, o primeiro furo de cada barra medido da última fila do banzo e nenhum número sobre outro."""
    p = lt.sugerir(lt.TRELICA, None, lt.Barra("Banzo", se.secao(banzo), ACO), diagonais=[lt.Diagonal(lt.Barra(f"D{k}", L25, ACO), a, 3) for k, a in enumerate(angulos)])
    p.casos = {"ELU 1": (30.0,) * len(angulos)}
    g = lt.montar(p)
    doc = de.documento(resultado(g), "LM1", de.perfis_dos(p))
    t = textos(doc)
    assert not _sobrepostos(doc)
    assert f"FURAÇÃO: {furacao}" in t and any(re.match("2 [LU] ", x) for x in t) and not any("Soldas" in x for x in t)
    assert any("45 kN" in x and "D0" in x for x in t)
    x_banzo = max(b.centro[0] for b in g.parafusos if b.nome.startswith("Banzo-"))
    for k in range(len(angulos)):
        primeiro = next(b.centro[0] for b in g.parafusos if b.nome == f"D{k}-1")
        assert de._mm(primeiro - x_banzo) in t


@pytest.mark.parametrize("banzo", ('U 3" × 6,10', 'L 3" × 5/16"'))
def test_seta_do_corte_nao_cobre_cota(banzo):
    """O triângulo cheio do corte A-A, no corte inclinado, fica longe de todo texto."""
    p = lt.sugerir(lt.TRELICA, None, lt.Barra("Banzo", se.secao(banzo), ACO), diagonais=[lt.Diagonal(lt.Barra(f"D{a}", L25, ACO), a, 2) for a in (70, 20, -30)])
    p.casos = {"ELU 1": (60.0, 60.0, 60.0)}
    corpos, vistos = de.solidos(g := lt.montar(p)), []
    f = de._Prancha(de.ESCALA, de.ESCALA_CHAPA, de.pd.ESTILOS[de.pd.MODELO_LANCE])
    q = de._elevacao(f, g, corpos)
    vista, ponto = de._plano_do_corte(g)
    de._cotas_da_elevacao(f, g, q)
    f.cheia = lambda pontos, cor="": vistos.append(np.array(pontos))
    livre = lambda t: f.livre(*t.min(axis=0), *t.max(axis=0))
    f.ao_centro = lambda *a, **k: None                      # sem a própria letra A
    de._marcar_corte(f, q, ponto, vista)
    assert len(vistos) == 2 and all(livre(t) for t in vistos)


def _trelica(barras, no_x: float | None = None) -> lm.Ligacao:
    """`barras`: (ângulo, parafusos)"""
    p = lt.sugerir(lt.TRELICA, None, PILAR, diagonais=[lt.Diagonal(lt.Barra(f"D{k}", L25, ACO), a, n) for k, (a, n) in enumerate(barras, 1)])
    p.casos = {"ELU 1": (10.0,) * len(barras)}
    if no_x is not None:
        p.no_x = no_x
    return lt.montar(p)


@pytest.mark.parametrize("tipo", [*lt.TIPOS, *(e for e in EMENDAS if e not in lt.TIPOS), anc.GANCHO, anc.PARABOLT, anc.QUIMICO])
def test_textos_nao_se_sobrepoem(tipo):
    """Nenhum texto do detalhe cai em cima de outro."""
    p = parametros(tipo if tipo in (*lt.TIPOS, *EMENDAS) else lt.BASE)
    if tipo not in (*lt.TIPOS, *EMENDAS):
        lt.ancorar(p, tipo)
    assert not _sobrepostos(de.documento(resultado(lt.montar(p)), "LM1", de.perfis_dos(p)))


@pytest.mark.parametrize("n", [2, 3, 4])
@pytest.mark.parametrize("angulos", [(15,), (20,), (30,), (35,), (45,), (60,), (0,), (-30,), (0, 45), (0, -45), (30, -30), (45, 0, -45), (60, 0, -60)])
def test_cotas_da_chapa_de_no_nao_se_sobrepoem(angulos, n):
    assert not _sobrepostos(de.documento(resultado(_trelica([(a, n) for a in angulos])), "LM1", {}))


@pytest.mark.parametrize("angulos", [(0,), (45,), (0, 20, 30)])
@pytest.mark.parametrize("no_x", [-60.0, -40.0, 0.0])
def test_encontro_dos_eixos_fora_do_pilar_ou_na_ponta_da_barra(angulos, no_x):
    escrito = textos(de.documento(resultado(_trelica([(a, 2) for a in angulos], no_x)), "LM1", {}))
    assert not {"0", "-0"} & set(escrito) and not any(t.startswith("-") and len(t) > 1 for t in escrito)


def _cantoneiras(filas) -> lm.Ligacao:
    p = parametros(lt.CANTONEIRAS)
    x, y = p.furos.posicoes[0][0], p.furos_mesa.posicoes[0][0]
    p.furos.posicoes, p.furos_mesa.posicoes = [(x, z) for z in filas], [(k * abs(y), z) for z in filas for k in (-1, 1)]
    return lt.montar(p)


def test_abas_da_cantoneira_vistas_por_fora_com_a_quina_no_meio():
    """Furo do pilar a 100/2 do eixo; a quina está a meia alma dele (5,8/2 = 2,9): 47,1 mm da quina."""
    g = _cantoneiras((-90.0, -30.0, 30.0, 90.0))
    (q,) = de.posicoes(g)
    assert [f.quina for f in q.folhas] == ["dir", "esq"] and {f.titulo for f in q.folhas} == {"Aba na viga", "Aba no pilar"}
    da_quina = {f.titulo: {round(1000 * (f.largura - x if f.quina == "dir" else x), 1) for x, _, _ in f.furos} for f in q.folhas}
    assert da_quina == {"Aba na viga": {45.0}, "Aba no pilar": {47.1}}
    assert textos(de.documento(resultado(g), "", {})).count("quina") == 2


def test_cantoneiras_de_maos_opostas_sao_duas_posicoes():
    """Com as filas simétricas, a cantoneira de um lado é a do outro virada; com filas desencontradas do meio, é a espelhada, que não monta no lugar dela."""
    assert [q.n for q in de.posicoes(_cantoneiras((-90.0, -30.0, 30.0, 90.0)))] == [2]
    assert [q.n for q in de.posicoes(_cantoneiras((-40.0, 20.0, 80.0)))] == [1, 1]


def test_base_diz_como_o_cortante_chega_ao_bloco():
    p = parametros(lt.BASE)
    notas = {}
    for c in (bp.ATRITO, bp.ARRUELAS, bp.CHAVE):
        p.cortante = c
        g = lt.montar(p)
        notas[c] = " ".join(textos(de.documento(resultado(g), "", {})))
    lado, t = g.base.chumbadores[0].arruela
    assert all(f"Arruela especial CH {de._num(t)} x {de._num(lado)} x {de._num(lado)}" in n for n in notas.values())
    assert [("penetração total" in n, "soldadas na placa" in n) for n in notas.values()] == [(False, False), (False, True), (True, False)]
    lt.ancorar(p, anc.GANCHO)
    g = lt.montar(p)
    assert any(f"{de._num(g.base.ancoragem.pino)} mm de diâmetro interno" in x for x in textos(de.documento(resultado(g), "", {})))


def test_filas_da_chapa_de_no_sao_as_das_barras():
    """Um furo de B cai no alinhamento de C: cada fila continua com os parafusos da barra dela."""
    p = lt.sugerir(lt.TRELICA, None, PILAR, diagonais=[lt.Diagonal(lt.Barra(n, L25, ACO), a, k) for n, a, k in (("A", 60, 3), ("B", -20, 2), ("C", 20, 4))])
    p.altura_chapa, p.casos = 300.0, {"ELU 1": (10.0, 10.0, 10.0)}
    g = lt.montar(p)
    x = de.folha(g, g.peca(lt.CHAPA_DE_NO))
    assert [len(f) for f in x.filas] == [3, 2, 4]
    for f in x.filas:
        assert [np.hypot(b[0] - a[0], b[1] - a[1]) for a, b in pairwise(f)] == pytest.approx([p.entre_furos / 1000] * (len(f) - 1))


def test_nome_da_barra_fica_inteiro():
    p = lt.sugerir(lt.TRELICA, None, PILAR, diagonais=[lt.Diagonal(lt.Barra(n, L25, ACO), a, k) for n, a, k in (("D superior", 45, 2), ("D inferior", -45, 3))])
    p.casos = {"ELU 1": (10.0, 10.0)}
    assert [n for n, _ in de.pontas_furadas(lt.montar(p))] == ["aba na chapa (D superior)", "aba na chapa (D inferior)"]


def test_encontro_dos_eixos_fora_do_eixo_do_pilar():
    """Uma barra a 0° com o nó 50 mm para dentro da face de 253/2 = 126,5: da face ao nó, 50."""
    p = lt.sugerir(lt.TRELICA, None, PILAR, diagonais=[lt.Diagonal(lt.Barra("M", L25, ACO), 0, 2)])
    p.no_x, p.casos = 50.0, {"ELU 1": (10.0,)}
    assert "50" in textos(de.documento(resultado(lt.montar(p)), "", {})) and "126,5" not in textos(de.documento(resultado(lt.montar(p)), "", {}))


def test_a_cota_e_a_descricao_da_chapa_dizem_a_mesma_medida():
    p = lt.sugerir(lt.TRELICA, None, PILAR, diagonais=[lt.Diagonal(lt.Barra(n, L25, ACO), a, 3) for n, a in (("D1", 45), ("M", 0), ("D2", -45))])
    p.casos = {"ELU 1": (60.0, 60.0, -60.0)}
    g = lt.montar(p)
    lados = de.posicoes(g)[0].medidas.split(" x ")[1:]
    assert set(lados) <= set(textos(de.documento(resultado(g), "", {})))


def _apoiada(tipo: str, apoio: str) -> lt.Parametros:
    p = lt.sugerir(tipo, VIGA, lt.Barra("Viga de apoio", se.secao("W 410 × 60,0"), ACO) if apoio == lt.VIGA else PILAR, apoio=apoio)
    p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 5.0, 0.0)}
    return p


@pytest.mark.parametrize("tipo, apoio", [(t, a) for t, onde in lt.APOIOS_DO_TIPO.items() for a in onde if a != lt.MESA and t != lt.TRELICA])
def test_apoios_novos_saem_sem_texto_sobreposto(tipo, apoio):
    p = _apoiada(tipo, apoio)
    doc = de.documento(resultado(lt.montar(p)), "LM1", de.perfis_dos(p))
    assert not _sobrepostos(doc)
    assert p.pilar.secao.nome.replace(' × ', 'x') in textos(doc)


def test_furacao_da_viga_recortada_mostra_e_cota_o_recorte():
    """Recorte de 25 mm por 100 da face da alma, com 10 de folga: 90 a partir da ponta. O primeiro furo fica a 155 − 90 − 25 = 40 da borda recortada."""
    p = _apoiada(lt.CHAPA_SIMPLES, lt.VIGA)
    g = lt.montar(p)
    (_, f), = de.pontas_furadas(g)
    (canto, raio), = de._recortes(f.contorno, (0, 0, f.largura, f.altura))
    assert canto == pytest.approx((0.090, 0.310 - 0.025), abs=2e-4) and raio == pytest.approx(0.015, abs=2e-4)
    p.recorte_raio = 0.0
    vivo = de.pontas_furadas(lt.montar(p))[0][1]
    assert [r for _, r in de._recortes(vivo.contorno, (0, 0, vivo.largura, vivo.altura))] == [0.0]
    assert f.altura - 0.025 - max(y for _, y, _ in f.furos) == pytest.approx(0.040, abs=2e-4)
    assert {"25", "40", "90", "310", "R15"} <= set(textos(de.documento(resultado(g), "LM1")))


def test_barra_de_uma_peca_e_u_de_duas_filas_no_detalhe():
    p = lt.sugerir(lt.TRELICA, None, PILAR, diagonais=[lt.Diagonal(lt.Barra(f"D{a}", se.secao('U 6" × 12,20'), ACO), a, pecas=1) for a in (45, -45)])
    p.casos = {"ELU 1": (60.0, -60.0)}
    assert de.perfis_dos(p)["D45"] == 'U 6" × 12,20'
    g = lt.montar(p)
    assert [len(q) for q in de.folha(g, g.peca(lt.CHAPA_DE_NO)).filas] == [2, 2, 2, 2]
    doc = de.documento(resultado(g), "LM1", de.perfis_dos(p))
    assert not _sobrepostos(doc) and 'D45 - U 6"x12,20' in textos(doc)


def test_corte_da_viga_mais_alta_que_a_de_apoio_cota_so_o_que_mostra():
    """W 410 em W 310, topos iguais: a mesa de baixo sai no recorte. Sobram as cotas da chapa e da altura do apoio, 310."""
    p = lt.sugerir(lt.CHAPA_SIMPLES, lt.Barra("Viga", se.secao("W 410 × 60,0"), ACO), lt.Barra("Viga de apoio", VIGA.secao, ACO), apoio=lt.VIGA)
    p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 0.0, 0.0)}
    doc = de.documento(resultado(lt.montar(p)), "LM1", de.perfis_dos(p))
    assert not _sobrepostos(doc) and "407" not in textos(doc)[:textos(doc).index("CORTE A-A")] and "310" in textos(doc)


def test_embaixo_da_chapa_so_o_numero_e_a_escala():
    """Medidas, aço e furos de cada chapa saem na lista; a furação da barra, que não está nela, segue com o título."""
    p = lt.sugerir(lt.CHAPA_SIMPLES, VIGA, PILAR)
    p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 0.0, 0.0)}
    g = lt.montar(p)
    t = textos(de.documento(resultado(g), "LM1", de.perfis_dos(p)))
    chapa = de.lista_de_materiais(g)[0]
    assert chapa.furos == f"{len(p.furos.posicoes)} furos ø 20,6"
    assert t.count("P1") == 1 and t[t.index("DET. P1") + 1] == f"ESCALA 1:{de.ESCALA_CHAPA}" and t.count(chapa.furos) == 2     # lista; lista e furação da alma
    assert sum(x.startswith("P1 - Ch ") for x in t) == 1 and "FURAÇÃO: alma (Viga)" in t


def _dos_dois(tipo: str, apoio: str, outra: str | None) -> lt.Parametros:
    p = parametros(tipo) if apoio == lt.MESA else _apoiada(tipo, apoio)
    p = lt.sugerir_outra(p, outra and lt.Barra("Viga", se.secao(outra), ACO))
    p.outra.casos = dict(p.casos)
    return p


@pytest.mark.parametrize("outra", [None, "W 250 × 32,7"])
@pytest.mark.parametrize("tipo, apoio", [(t, a) for t in lt.DOS_DOIS_LADOS for a in lt.APOIOS_DO_TIPO[t]])
def test_vigas_dos_dois_lados_no_detalhe(tipo, apoio, outra):
    """MET.14g: um corte quando os lados são iguais e dois quando não, sem texto em cima de outro, e a lista com os parafusos dos dois lados."""
    p = _dos_dois(tipo, apoio, outra)
    g = lt.montar(p)
    doc = de.documento(resultado(g), "LM1", de.perfis_dos(p))
    t = textos(doc)
    assert not _sobrepostos(doc) and ("CORTE B-B" in t) is (outra is not None) and "CORTE A-A" in t
    assert sum(q.n for q in de.lista_de_materiais(g) if q.descricao.startswith("Parafuso")) == len(g.parafusos)
    caixas = [(o.anotacao.texto, _caixa(o)) for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto" and ETIQUETA.match(o.anotacao.texto)]
    riscos = [LineString(np.array(o.primitiva.pontos) / (de.ESCALA / 100)) for o in doc.objetos if o.primitiva is not None and len(o.primitiva.pontos) > 1]
    assert not [x for x, c in caixas if any(c.intersects(r) for r in riscos)]
    if outra:
        assert "W 250x32,7" in t


def test_corte_do_outro_lado_quando_so_os_parafusos_mudam():
    p = _dos_dois(lt.TOPO, lt.MESA, None)
    p.outra.furos.d, p.outra.furos.classe = 15.9, "ASTM A490"
    doc = de.documento(resultado(lt.montar(p)), "LM1", de.perfis_dos(p))
    t = textos(doc)
    assert "CORTE B-B" in t and any(x.startswith("6x ASTM A490 ø 5/8") for x in t) and any(x.startswith("6x ASTM A325 ø 3/4") for x in t)


# --- MET.13d: enrijecedores e cortes livres --------------------------------------------------------------------------
def _com_livres(tipo: str = lt.TOPO) -> lt.Parametros:
    """Morris no pilar W 250 x 73 (253 de altura, mesas de 14,2), enrijecedor reto na viga a 180 da ponta, abertura redonda de 100 a 90 dela e uma de 80 x 60 na do pilar."""
    p = lt.sugerir(tipo, VIGA, PILAR)
    p.casos, p.chanfro, p.enrijecedores = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 20.0, 0.0)}, 25.0, 0.0
    p.livres = [ll.Enrijecedor("Pilar", 170.0, 20.0, 8.0, reto=75.0), ll.Enrijecedor("Viga", 180.0, 180.0, 9.5)]
    p.cortes = [ll.Corte("Viga alma", 90.0, 0.0, ll.REDONDA, 100.0, 100.0), ll.Corte("Pilar alma", -60.0, 0.0, ll.RETANGULAR, 80.0, 60.0)]
    return p


def test_morris_sai_numa_chapa_so_aberta_na_dobra():
    """De plano médio a plano médio das mesas são 253 − 14,2 = 238,8 mm: 75 retos a partir da face da mesa e o resto a 45 graus. Pelas faces: 253 − 2·14,2 = 224,6;
    75 retos e 149,6·√2 = 211,6 inclinados, 286,6 na chapa aberta."""
    p = _com_livres()
    g = lt.montar(p)
    morris, reto = (q for q in de.posicoes(g) if q.nome == "Enrijecedor")
    f, = morris.folhas
    assert morris.n == 2 == reto.n and f.dobra == pytest.approx(45.0, abs=0.2)
    assert 1000 * f.altura == pytest.approx(75 + 149.6 * math.sqrt(2), abs=0.5)
    (_, ya), (_, yb) = f.linhas[0]
    assert ya == pytest.approx(yb) and 1000 * min(ya, f.altura - ya) == pytest.approx(75.0, abs=0.3)
    t = textos(de.documento(resultado(g), "LM1", de.perfis_dos(p)))
    assert "dobrar 45°" in t and "Chapa dobrada: desenhada aberta, com os comprimentos no plano médio dela." in t
    assert {"170", "20", "180"} <= set(t)                   # onde cada um encosta, na elevação


def test_abertura_sai_na_folha_da_barra_com_medida_e_posicao():
    p = _com_livres()
    g = lt.montar(p)
    folhas = {n: f for n, f in de.pontas_furadas(g) if not f.furos}
    viga, pilar = folhas["alma (Viga)"], folhas["alma (Pilar)"]
    (a, redonda), = viga.cortes
    assert redonda and [1000 * v for v in ((a[0] + a[2]) / 2, (a[1] + a[3]) / 2, a[2] - a[0])] == pytest.approx([90, 155, 100], abs=0.5)
    assert viga.area == pytest.approx(viga.largura * viga.altura - math.pi * 0.05**2, rel=1e-3)
    (a, redonda), = pilar.cortes
    assert not redonda and [1000 * (a[2] - a[0]), 1000 * (a[3] - a[1])] == pytest.approx([60, 80], abs=0.1)
    t = textos(de.documento(resultado(g), "LM1"))
    assert {"CORTE: alma (Viga)", "CORTE: alma (Pilar)", "1 abertura ø 100", "ø 100", "eixo da ligação", "90", "96,5"} <= set(t)        # (253 − 60)/2


def test_peso_da_chapa_desconta_a_abertura():
    """Chapa de topo de 16 mm com uma janela de 30 x 40 ao lado da alma: 0,03·0,04·0,016·7850 = 0,15 kg a menos."""
    p = lt.sugerir(lt.TOPO, VIGA, PILAR)
    p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 20.0, 0.0)}
    peso = lambda: next(q for q in de.posicoes(lt.montar(p)) if q.nome == "Chapa de topo").peso  # noqa: E731
    antes, p.cortes = peso(), [ll.Corte("Chapa de topo", 60.0, 0.0, ll.RETANGULAR, 30.0, 40.0)]
    assert antes - peso() == pytest.approx(0.03 * 0.04 * p.t_chapa / 1000 * 7850, rel=0.01)


@pytest.mark.parametrize("tipo", (lt.TOPO, lt.SOLDADA))
def test_livres_saem_sem_texto_sobreposto(tipo):
    p = _com_livres(tipo)
    if tipo == lt.SOLDADA:                                  # o Morris passa mais embaixo, longe da abertura do pilar
        p.cortes.pop()
    assert not _sobrepostos(de.documento(resultado(lt.montar(p)), "LM1", de.perfis_dos(p)))


def test_dente_no_lado_e_quebra_da_ponta():
    """O dente de 40 x 20 no meio do lado de cima dá os dois cantos de dentro; a quebra de uma ponta cortada a 10 % não conta."""
    dente = [(0, 0), (0.3, 0), (0.3, 0.2), (0.17, 0.2), (0.17, 0.18), (0.13, 0.18), (0.13, 0.2), (0, 0.2)]
    assert sorted(c for c, _ in de._recortes(dente, (0, 0, 0.3, 0.2))) == [(0.13, 0.18), (0.17, 0.18)]
    ponta = [(0, 0), (0.3, 0), (0.3, 0.2), (0.02, 0.2), (0.0199, 0.195)]
    assert de._recortes(ponta, (0, 0, 0.3, 0.2)) == []


def _com_cortes(*cortes, tipo: str = lt.TOPO, **k) -> lt.Parametros:
    p = lt.sugerir(tipo, VIGA, PILAR)
    p.casos, p.cortes = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 20.0, 0.0)}, list(cortes)
    for nome, v in k.items():
        setattr(p, nome, v)
    return p


@pytest.mark.parametrize("tipo", (lt.TOPO, lt.SOLDADA))
def test_recorte_na_borda_da_alma_do_pilar_sai_no_detalhe(tipo):
    """Só o recorte, sem furo nem abertura: 60 ao longo do pilar, de −280 a −220, e 40 de altura com o centro a 110 do meio. Entra 126,5 − 90 = 36,5 mm."""
    t = textos(de.documento(resultado(lt.montar(_com_cortes(ll.Corte("Pilar alma", -250.0, 110.0, ll.RETANGULAR, 60.0, 40.0), tipo=tipo))), "LM1"))
    assert {"CORTE: alma (Pilar)", "36,5", "220", "60", "253"} <= set(t)


def test_recorte_que_alcanca_a_mesa_nao_encurta_a_alma():
    """W 310 x 38,7: a folha da alma tem os 310 mm do perfil. O dente de 50 x 50 com o centro em (0; 140) tira 25 da ponta e desce até 115 do meio, a 270 de baixo."""
    g = lt.montar(_com_cortes(ll.Corte("Viga alma", 0.0, 140.0, ll.RETANGULAR, 50.0, 50.0)))
    (_, f), = [q for q in de.pontas_furadas(g) if "alma (Viga)" in q[0]]
    assert 1000 * f.altura == pytest.approx(310.0, abs=0.1)
    assert [tuple(round(1000 * v, 1) for v in c) for c, _ in de._recortes(f.contorno, (0, 0, f.largura, f.altura))] == [(25.0, 270.0)]
    assert {"25", "270", "40", "310"} <= set(textos(de.documento(resultado(g), "LM1")))


@pytest.mark.parametrize("y, d", ((140.0, 50.0), (0.0, 80.0)))
def test_corte_redondo_na_borda_leva_o_centro_e_o_raio(y, d):
    g = lt.montar(_com_cortes(ll.Corte("Viga alma", 0.0, y, ll.REDONDA, d, d)))
    (_, f), = [q for q in de.pontas_furadas(g) if "alma (Viga)" in q[0]]
    ((cx, cy), raio, _), = de._redondos(f.contorno)
    assert [1000 * v for v in (cx, cy, raio)] == pytest.approx([0.0, 155.0 + y, d / 2], abs=0.1)
    assert not de._recortes(f.contorno, (0, 0, f.largura, f.altura))
    t = textos(de.documento(resultado(g), "LM1"))
    assert f"R{d / 2:.0f}" in t and f"{155 + y:.0f}" in t and "R20" not in t


def test_ponta_inclinada_com_abertura_nao_cota_a_quebra():
    """A ponta do pilar a 10 %: de um lado a outro dele, 347 mm, sobe 33,4 e não há outra cota de canto."""
    p = po.sugerir(lt.JOELHO, lt.Barra("Viga", se.secao("W 360 × 44,6"), ACO), lt.Barra("Pilar", se.secao("W 360 × 64,0"), ACO), po.Portico(fim=po.INCLINADO, misula=po.SOLDADA))
    p.casos, p.cortes = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 60.0, 0.0)}, [ll.Corte("Pilar alma", -300.0, 0.0, ll.REDONDA, 100.0)]
    g = lt.montar(p)
    (_, f), = [q for q in de.pontas_furadas(g) if "alma (Pilar)" in q[0]]
    assert de._recortes(f.contorno, (0, 0, f.largura, f.altura)) == []
    assert "6,8" not in textos(de.documento(resultado(g), "LM1"))


def test_furos_e_abertura_da_mesa_do_pilar_medem_se_do_mesmo_eixo():
    """Filas a 200, 100 e -100 do eixo e uma abertura no próprio eixo: 100, 100 e 100."""
    p = _com_cortes(ll.Corte("Pilar mesa ligada", 0.0, 0.0, ll.REDONDA, 40.0))
    p.furos.posicoes = [(y, z) for z in (200.0, 100.0, -100.0) for y in (-45.0, 45.0)]
    g = lt.montar(p)
    (_, f), = [q for q in de.pontas_furadas(g) if "Pilar" in q[0]]
    doc = de.documento(resultado(g), "LM1")
    assert f.eixo_da_ligacao is not None and textos(doc).count("100") >= textos(de.documento(resultado(lt.montar(_com_cortes())), "LM1")).count("100") + 2
    assert not _sobrepostos(doc)


@pytest.mark.parametrize("cortes, medida", [
    ([ll.Corte("Pilar alma", -60.0, 0.0, ll.REDONDA, 60.0), ll.Corte("Pilar mesa ligada", 0.0, 0.0, ll.REDONDA, 40.0)], 253.0),
    ([ll.Corte("Viga alma", 200.0, 0.0, ll.REDONDA, 60.0), ll.Corte("Viga mesa superior", 0.0, 0.0, ll.RETANGULAR, 50.0, 60.0)], 310.0),
])
def test_corte_na_mesa_nao_faz_dente_na_alma(cortes, medida):
    """A alma do detalhe continua inteira, na altura do perfil, quando o furo ou o dente é só da mesa."""
    g = lt.montar(_com_cortes(*cortes))
    (_, f), = [q for q in de.pontas_furadas(g) if "alma" in q[0]]
    assert len(f.contorno) == 4 and 1000 * (f.altura if medida == 310.0 else f.largura) == pytest.approx(medida, abs=0.1)
