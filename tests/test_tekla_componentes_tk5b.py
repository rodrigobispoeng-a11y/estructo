"""TK.5b: a ligação feita com um componente do Tekla entra como ligação do Estructo, com os parâmetros.

Oráculos: as medidas dadas à ligação de origem, que o Tekla de mentira devolve só como chapas, parafusos e soldas."""
import copy
import math

import pytest
from test_macros_de_ligacao_met28 import fazer, galpao

from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo.tekla import ligacoes as lt
from estructo.tekla.enviar import edificio_para_tekla
from estructo.tekla.receber import tekla_para_edificio
from tekla_de_mentira import leitura

NUMEROS = {lgm.TOPO: (144, "End plate"), lgm.SIMPLES: (146, "Shear plate simple"), lgm.TALAS: (77, "Splice connection"), lgm.BASE: (1042, "Base plate"),
           lgm.VIGA_SOLDADA: (128, "Welded column with stiffeners"), lgm.ENRIJECEDORES: (1003, "Stiffeners")}


@pytest.fixture
def g():
    return galpao()


def do_tekla(e, *ligacoes, nome=None):
    """A leitura do modelo, como se as ligações fossem componentes postos lá."""
    lido = leitura(edificio_para_tekla(e), False)
    de = lambda i: [p["guid"] for p in lido["pecas"] if p["guid"].split(":")[0] == i]  # noqa: E731
    for k, x in enumerate(ligacoes):
        numero, padrao = NUMEROS[x.tipo]
        ordem = x.pecas if x.tipo in (*lgm.DE_EMENDA, *lgm.DE_UMA_PECA) else x.pecas[::-1]
        c = {"guid": f"C{k}", "numero": numero, "nome": padrao if nome is None else nome, "pecas": [g for i in ordem for g in de(i)[:1]]}
        minhas = set(x.criadas.values())
        if x.tipo in lgm.DE_EMENDA:                             # os dois trechos que ela emenda
            meus = {g for i in x.pecas for g in de(i)}
            c["pecas"] = sorted({q for d in lido["parafusos"] if d["guid"].split(":")[0] in minhas for q in d["pecas"]} & meus)
        for lista in ("pecas", "parafusos", "soldas"):
            for d in lido[lista]:
                if d["guid"].split(":")[0] in minhas:
                    d["componente"] = dict(c)
        if x.tipo == lgm.BASE:                                 # lá os chumbadores do componente são um grupo de parafusos
            grupo = next(q for q in e.parafusos_metalicos if q.id in minhas)
            lido["pecas"] = [p for p in lido["pecas"] if p["guid"].split(":")[0] != grupo.id]
            lido["parafusos"].append({"guid": "CB", "id": "", "nome": "", "marca": "", "resumo": "", "diametro": 25.4, "norma": "A307", "folga": 2.0, "obra": True, "so_furo": False,
                                      "pontos": [[1000 * c for c in q] for q in grupo.lugares], "direcao": [0, 0, -1], "pecas": [], "componente": c})
    return lido


def importar(e, *ligacoes, **k):
    novo, avisos = tekla_para_edificio(do_tekla(e, *ligacoes, **k))
    return novo, avisos


def confere(novo, x, **medidas):
    [y] = novo.ligacoes_metalicas
    assert y.tipo == x.tipo
    for chave, valor in medidas.items():
        assert y.parametros[chave] == (pytest.approx(valor, abs=0.1) if isinstance(valor, float) else valor), chave
    return y


@pytest.mark.parametrize("nome", ("End plate", "", "chapa final"))
def test_chapa_de_topo(g, nome):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, espessura=19.0, largura=170.0, sobra_cima=80.0, sobra_baixo=20.0, linhas=4, borda=40.0, passos="100; 80; 90", gabarito=95.0,
                diametro='5/8"', perna=8.0)
    novo, avisos = importar(g.e, x, nome=nome)
    y = confere(novo, x, espessura=19.0, largura=170.0, sobra_cima=80.0, sobra_baixo=20.0, linhas=4, borda=40.0, passos="100; 80; 90", gabarito=95.0, diametro='5/8"', perna=8.0,
                lados=ps.CONTORNO, colunas="2")
    # as peças soltas passam a ser da ligação, sem dobrar
    assert len(novo.chapas_metalicas) == len(g.e.chapas_metalicas) and len(novo.parafusos_metalicos) == len(g.e.parafusos_metalicos)
    assert {c.id for c in novo.chapas_metalicas} <= set(y.criadas.values())
    assert all(any(lt.mesma_chapa(a, b) for b in novo.chapas_metalicas) for a in g.e.chapas_metalicas)
    assert any("com os parâmetros" in a for a in avisos), avisos
    assert y.cortes and not y.problema


@pytest.mark.parametrize("perfil, valores", (("W 200 × 15,0", {"recorte_cima": 30.0}), ("W 310 × 38,7", {"recorte_cima": 25.0, "recorte_baixo": 35.0})))
def test_chapa_de_topo_na_viga_com_recorte(g, perfil, valores):
    """TK.5f: a viga que chega a outra viga, com as mesas recortadas."""
    from estructo.modelo import elementos as el
    g.v3 = g.mez.vigas[2] = el.Viga(nome="V3", pontos=[(3.0, 0.0), (3.0, 5.0)], perfil=perfil)
    [x] = fazer(g, lgm.TOPO, g.v3, g.v1, espessura=9.5, linhas=2, borda=35.0, passos="75", recorte_comprimento=110.0, **valores)
    novo, avisos = importar(g.e, x)
    y = confere(novo, x, espessura=9.5, linhas=2, borda=35.0, passos="75", recorte_comprimento=110.0, **valores)
    assert len(y.recortes) == len(x.recortes) == len(valores) and not any("não fica" in a or "recortadas aqui" in a for a in avisos), avisos


def test_chapa_simples(g):
    [x] = fazer(g, lgm.SIMPLES, g.v3, g.v1, espessura=8.0, folga=15.0, linhas=2, passos="70", borda=35.0, borda_h=40.0, largura=95.0, lado=lgm.OUTRO_LADO, perna=5.0)
    novo, avisos = importar(g.e, x)
    confere(novo, x, espessura=8.0, folga=15.0, linhas=2, passos="70", borda=35.0, borda_h=40.0, largura=95.0, lado=lgm.OUTRO_LADO, perna=5.0)


def test_placa_de_base(g):
    [x] = fazer(g, lgm.BASE, g.p1, espessura=25.0, largura=360.0, comprimento=480.0, borda=55.0, graute=40.0, diametro='1"')
    novo, avisos = importar(g.e, x)
    confere(novo, x, espessura=25.0, largura=360.0, comprimento=480.0, borda=55.0, graute=40.0, diametro='1"', na_largura=2, no_comprimento=2)


def test_talas(g):
    [x] = fazer(g, lgm.TALAS, g.v2, t_mesa=16.0, t_alma=8.0, folga=12.0, na_mesa=3, linhas=2, passo=70.0, borda=40.0, posicao=2000.0)
    novo, avisos = importar(g.e, x)
    y = confere(novo, x, t_mesa=16.0, t_alma=8.0, folga=12.0, na_mesa=3, linhas=2, passo=70.0, borda=40.0, internas=False, talas=lgm.MESAS_E_ALMA)
    assert len(y.criadas) == len(x.criadas) and len(y.pecas) == 2         # na volta, a viga emendada são duas


def test_viga_soldada(g):
    [x] = fazer(g, lgm.VIGA_SOLDADA, g.v1, g.p1, perna=6.0, onde=ps.OBRA)
    novo, avisos = importar(g.e, x)
    confere(novo, x, perna=6.0, onde=ps.OBRA)


def test_enrijecedores(g):
    [x] = fazer(g, lgm.ENRIJECEDORES, g.v1, espessura=12.5, posicao=1200.0, quantidade=3, passo=400.0, chanfro=15.0, largura=70.0)
    novo, avisos = importar(g.e, x)
    y = confere(novo, x, espessura=12.5, quantidade=3, passo=400.0, chanfro=15.0, largura=70.0, lado=lgm.DOIS_LADOS)
    assert len(y.criadas) == 7


def test_o_que_o_estructo_nao_faz_fica_solto(g):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    lido = do_tekla(g.e, x)
    chapa = next(p for p in lido["pecas"] if p.get("componente") and p["classe"] == "ContourPlate")
    chapa["contorno"][1]["p"] = [a + b for a, b in zip(chapa["contorno"][1]["p"], (0.0, 25.0, 0.0))]            # um canto puxado 25 mm
    novo, avisos = tekla_para_edificio(copy.deepcopy(lido))
    assert not novo.ligacoes_metalicas and len(novo.chapas_metalicas) == len(g.e.chapas_metalicas)
    assert any("soltas" in a and "aqui «Chapa de topo»" in a for a in avisos) and any(a.startswith("Por que ficaram soltas") for a in avisos)


def test_atualizar_traz_a_ligacao_uma_vez_so(g):
    """O projeto aberto sem a ligação, com o componente posto depois no Tekla."""
    from estructo.modelo import comandos as cmd
    from estructo.tekla.atualizar import planejar
    from estructo.tekla.casar import casar
    antes = copy.deepcopy(g.e)
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, espessura=19.0, enrijecer=False)
    lido = do_tekla(g.e, x)
    r = planejar(antes, lido)
    assert [t for q, t in r.linhas if q == "Cria" and "CT1" in t or q == "Não veio"] == ["ligação CT1: chapa de topo feita com um componente do Tekla, com 3 peça(s)"], r.linhas
    cmd.aplicar(antes, r.diferenca)
    antes.ponte_tekla = r.registro()
    [y] = antes.ligacoes_metalicas
    assert y.parametros["espessura"] == 19.0 and y.pecas == [g.v1.id, g.p1.id] and set(y.criadas) == set(x.criadas)
    assert {c.nome for c in antes.chapas_metalicas} == {"CT1.CH"}
    r = planejar(antes, lido)
    assert r.diferenca.vazia, r.linhas
    # o envio não repete nada do que o componente fez
    envio = edificio_para_tekla(antes)
    pronto = casar(envio, envio, lido, conhecidas=antes.ponte_tekla["pecas"])
    feitas = set(y.criadas.values())
    assert not feitas & {d["id"].split(":")[0] for k in ("pecas", "parafusos", "soldas") for d in pronto[k]}
    # mudada no Tekla: a ligação daqui acompanha (TK.5c)
    chapa = next(p for p in lido["pecas"] if p.get("componente"))
    for d in [chapa]:
        d["perfil"] = "PL25"
        d["width"] = 25.0
        for q in d["contorno"]:
            q["p"][0] += 3.0
    r = planejar(antes, lido)
    assert ("Muda", "ligação CT1: espessura 19 mm → 25 mm") in r.linhas, r.linhas


# --- como o Tekla 2025 fez (leitura de 25/12/2026, tools/bench/tekla_componentes.py) ---------------------------------------
def _chapa_lida(guid, componente, contorno, t, centro):
    """Uma placa do componente: os cantos no plano em que ele a lança, que pode não ser nem o meio nem a face dela."""
    lados = [sum((a - b) ** 2 for a, b in zip(p, q)) ** 0.5 for p, q in zip(contorno, contorno[1:])]
    return {"guid": guid, "id": "", "tipo": "", "pavimento": "", "base": None, "classe": "ContourPlate", "nome": "PLATE", "perfil": f"CH{t:g}", "material": "A36",
            "tipo_material": "STEEL", "tipo_perfil": "B", "height": min(lados), "width": t, "volume": lados[0] * lados[1] * t, "centro": centro, "linha": contorno,
            "contorno": [{"p": list(p), "chanfro": "CHAMFER_NONE"} for p in contorno], "minimo": [min(c) for c in zip(*contorno)], "maximo": [max(c) for c in zip(*contorno)],
            "cortes": [], "componente": componente}


def _grupo(componente, pontos, direcao, d=19.05, folga=2.0, so_furo=False):
    return {"guid": "PF", "id": "", "nome": "", "marca": "", "resumo": "", "diametro": d, "norma": "A325N", "folga": folga, "obra": True, "so_furo": so_furo, "comprimento": 44.45,
            "pontos": [list(p) for p in pontos], "direcao": direcao, "pecas": [], "componente": componente}


def _solda(guid, componente, a, b, perna=5.0, contorno=False, tipo="WELD_TYPE_FILLET"):
    return {"guid": guid, "id": "", "nome": "", "marca": "", "resumo": "", "principal": a, "secundaria": b, "obra": False, "tipo": tipo, "perna": perna,
            "perna_embaixo": perna, "contorno": contorno, "eletrodo": "", "componente": componente}


def _modelo(g, viga="V1", comeco=None):
    """A leitura do galpão sem ligação, com a ponta da viga onde o componente a corta."""
    lido = leitura(edificio_para_tekla(g.e), False)
    peca = {n: next(p for p in lido["pecas"] if p["guid"].split(":")[0] == x.id) for n, x in (("V1", g.v1), ("V3", g.v3), ("P1", g.p1))}
    if comeco:
        k, v = comeco
        peca[viga]["minimo"][k] = v
    return lido, peca


def test_chapa_mais_baixa_que_a_viga(g):
    """End plate (144) do Tekla na W 310: chapa de 290, de 3.700 a 3.990, e a viga de 3.690 a 4.000."""
    lido, p = _modelo(g, comeco=(0, 15.25))
    c = {"guid": "C", "numero": 144, "nome": "End plate", "pecas": [p["P1"]["guid"], p["V1"]["guid"]]}
    x = 10.25
    lido["pecas"].append(_chapa_lida("CH", c, [(x, -85, 3700), (x, 85, 3700), (x, 85, 3990), (x, -85, 3990)], 10.0, [x, 0, 3845]))
    lido["parafusos"].append(_grupo(c, [(15.25, y, z) for z in (3920, 3840, 3760) for y in (45, -45)], [-1, 0, 0]))
    lido["soldas"] += [_solda(f"S{k}", c, p["V1"]["guid"], "CH", perna) for k, perna in enumerate((4.0, 3.0, 4.0))]
    novo, avisos = tekla_para_edificio(lido)
    [y] = novo.ligacoes_metalicas
    v = y.parametros
    assert (v["sobra_cima"], v["sobra_baixo"], v["linhas"], v["passos"], v["borda"], v["gabarito"], v["largura"]) == (-10.0, -10.0, 3, "80", 70.0, 90.0, 170.0)
    assert (v["perna"], v["lados"]) == (3.0, ps.CONTORNO) and any("soldas de 3 a 4 mm, ficou a menor" in a for a in avisos)
    assert len(novo.soldas_metalicas) == 1                                # a da alma e as das mesas viram uma


def test_chapa_simples_fora_do_plano_e_viga_entre_as_mesas(g):
    """Shear plate simple (146): o contorno no eixo da viga e a chapa de 2,9 a 12,9 ao lado da alma; a viga a 10 mm da alma do pilar."""
    lido, p = _modelo(g, comeco=(0, 15.25))
    c = {"guid": "C", "numero": 146, "nome": "", "pecas": [p["P1"]["guid"], p["V1"]["guid"]]}
    lido["pecas"].append(_chapa_lida("CH", c, [(5.25, 0, 3955), (5.25, 0, 3725), (90.25, 0, 3725), (90.25, 0, 3955)], 10.0, [47.75, 7.9, 3840]))
    lido["parafusos"].append(_grupo(c, [(50.25, 0, z) for z in (3920, 3840, 3760)], [0, -1, 0]))
    lido["soldas"].append(_solda("S", c, p["P1"]["guid"], "CH"))
    novo, avisos = tekla_para_edificio(lido)
    [y] = novo.ligacoes_metalicas
    v = y.parametros
    assert v["dentro"] is True and (v["folga"], v["borda_h"], v["largura"], v["altura"], v["do_topo"], v["borda"]) == (10.0, 35.0, 85.0, 230.0, 45.0, 35.0)
    assert v["lado"] == lgm.UM_LADO and (v["linhas"], v["colunas"], v["passos"]) == (3, 1, "80")
    [(_i, a, _b, _n)] = y.cortes
    assert a[0] == pytest.approx(0.01525, abs=1e-5)


def test_recorte_lido_do_tekla(g):
    """End plate (144) entre a V3 e a V1, como o Tekla 2025 o fez em 26/12: chapa de 805 a 955, e o corte da mesa de 2,9 a 92,5 da V1, 20 mm abaixo do topo."""
    lido, p = _modelo(g, "V3")
    c = {"guid": "C", "numero": 144, "nome": "", "pecas": [p["V1"]["guid"], p["V3"]["guid"]]}
    p["V3"]["cortes"] = [{"classe": "ContourPlate", "contorno": [{"p": [3000, y, z]} for y, z in ((2.9, 3980), (92.5, 3980), (92.5, 4010), (2.9, 4010))]}]
    lido["pecas"].append(_chapa_lida("CH", c, [(2915, 7.9, 3805), (3085, 7.9, 3805), (3085, 7.9, 3955), (2915, 7.9, 3955)], 10.0, [3000, 7.9, 3880]))
    lido["parafusos"].append(_grupo(c, [(x, 12.9, z) for x in (2955, 3045) for z in (3840, 3920)], [0, -1, 0]))
    lido["soldas"].append(_solda("S", c, p["V3"]["guid"], "CH"))
    novo, avisos = tekla_para_edificio(lido)
    [y] = novo.ligacoes_metalicas
    v = y.parametros
    assert (v["recorte_cima"], v["recorte_comprimento"], v["recorte_baixo"]) == (20.0, 89.6, None)
    assert (v["sobra_cima"], v["sobra_baixo"], v["borda"], v["gabarito"], v["largura"]) == (-45.0, -5.0, 35.0, 90.0, 170.0)


# o Shear plate simple (146) na viga que sobe 1 m em 3 m, lido do Tekla 2025 em 26/12/2026: o lado soldado e o da ponta a prumo, as bordas com a viga
CANTOS_DO_146 = [(5.25, 1117.7), (5.25, 883.914), (90.25, 912.247), (90.25, 1146.034)]
FUROS_DO_146 = [(50.25, z) for z in (1095.807, 1015.807, 935.807)]
DO_146 = {"espessura": 10.0, "largura": 85.0, "do_topo": 45.0, "linhas": 3, "passos": "80", "borda": 35.0, "borda_h": 35.0, "folga": 10.0, "dentro": True, "inclinada": True}


def _inclinada(g, sentido=1):
    """A viga sai do P2 subindo (ou, com o sentido trocado, descendo) 1 m em 3 m."""
    from estructo.modelo import barras_metalicas as bm
    b = bm.BarraMetalica("I1", inicio=(6.0, 0.0, 2.0 - sentido), fim=(9.0, 0.0, 2.0), perfil="W 310 × 38,7", funcao="Viga")
    g.e.barras_metalicas.append(b)
    return b


def _inclinada_no_tekla(g, comeco=15.25, canto=841.699):
    b = _inclinada(g)
    lido, _p = _modelo(g)
    viga, pilar = (next(p for p in lido["pecas"] if p["guid"].split(":")[0] == x.id) for x in (b, g.p2))
    viga["minimo"][0], viga["minimo"][2] = 6000.0 + comeco, canto
    c = {"guid": "C", "numero": 146, "nome": "Shear plate simple", "pecas": [pilar["guid"], viga["guid"]]}
    lido["pecas"].append(_chapa_lida("CH", c, [(6000 + x, 0, z) for x, z in CANTOS_DO_146], 10.0, [6047.75, 7.9, 1014.974]))
    lido["parafusos"].append(_grupo(c, [(6000 + x, 0, z) for x, z in FUROS_DO_146], [0, -1, 0]))
    lido["soldas"].append(_solda("S", c, pilar["guid"], "CH"))
    return lido


def test_chapa_inclinada_com_a_viga_e_a_do_tekla(g):
    """TK.5g: com as mesmas medidas, a ligação daqui põe os cantos e os furos onde o Tekla os pôs."""
    [x] = fazer(g, lgm.SIMPLES, _inclinada(g), g.p2, **DO_146)
    [c] = [q for q in g.e.chapas_metalicas if q.id in x.criadas.values()]
    [pf] = [q for q in g.e.parafusos_metalicos if q.id in x.criadas.values()]

    def iguais(pontos, esperados):
        return sorted((1000 * p[0] - 6000, 1000 * p[2]) for p in pontos) == [pytest.approx(q, abs=0.02) for q in sorted(esperados)]
    assert iguais([c.ponto(*q) for q in c.contorno], CANTOS_DO_146) and iguais(pf.lugares, FUROS_DO_146)
    assert gl.gerar(g.e, x).vista.altura == pytest.approx(1117.7 - 883.914, abs=0.02)      # a cota do painel é a do lado a prumo


# o mesmo, com `nw` = 2 e `lwd` = 80, lido em 27/12/2026 na viga que sobe e na que desce; z a partir do começo do eixo da viga.
# Sem a linha de baixo, porque com as três a chapa entra 1,5 mm no raio da alma, e aqui isso não se faz: a chapa acaba 80 mm acima, como na sonda de `nb`
CANTOS_DE_DUAS = {1: [(5.25, 117.7), (5.25, -62.8), (170.25, -7.8), (170.25, 172.7)], -1: [(5.25, 140.9), (5.25, -39.6), (170.25, -94.6), (170.25, 85.9)]}
FUROS_DE_DUAS = {1: (95.8, 15.8), -1: (62.3, -17.7)}


@pytest.mark.parametrize("sentido, do_topo", ((1, 45.0), (-1, 45.0 - 80.0 / 10 ** 0.5)))
def test_duas_colunas_na_chapa_inclinada_como_no_tekla(g, sentido, do_topo):
    """TK.5g: as linhas de furos são horizontais, e a chapa cresce o que a viga anda entre as colunas (80/3 mm)."""
    b = _inclinada(g, sentido)
    [x] = fazer(g, lgm.SIMPLES, b, g.p2, **{**DO_146, "linhas": 2, "largura": 165.0, "colunas": 2, "passo_colunas": 80.0, "do_topo": do_topo})
    [c] = [q for q in g.e.chapas_metalicas if q.id in x.criadas.values()]
    [pf] = [q for q in g.e.parafusos_metalicos if q.id in x.criadas.values()]
    z0 = 1000.0 * b.inicio[2]
    for pontos, esperados in (([c.ponto(*q) for q in c.contorno], CANTOS_DE_DUAS[sentido]), (pf.lugares, [(u, z) for u in (50.25, 130.25) for z in FUROS_DE_DUAS[sentido]])):
        assert sorted((1000 * p[0] - 6000, 1000 * p[2] - z0) for p in pontos) == [pytest.approx(q, abs=0.1) for q in sorted(esperados)]
    novo, _avisos = importar(g.e, x)
    confere(novo, x, inclinada=True, colunas=2, passo_colunas=80.0, borda=35.0, do_topo=pytest.approx(do_topo, abs=0.1))


def test_componente_inclinado_vira_ligacao(g):
    novo, avisos = tekla_para_edificio(_inclinada_no_tekla(g))
    [y] = novo.ligacoes_metalicas
    assert {k: y.parametros[k] for k in DO_146} == DO_146 and y.parametros["altura"] == pytest.approx(233.79, abs=0.01)
    assert not any("não se mediu" in a or "soltas" in a for a in avisos), avisos


def test_folga_da_viga_inclinada_cortada_de_outro_jeito(g):
    """A ponta em esquadro com a viga: o canto de baixo não fica onde o corte a prumo o deixaria, e a folga não se mede."""
    novo, avisos = tekla_para_edificio(_inclinada_no_tekla(g, canto=858.0))
    [y] = novo.ligacoes_metalicas
    assert y.parametros["folga"] == 10.0 and any("a folga da viga não se mediu" in a for a in avisos)


@pytest.mark.parametrize("sobe, corte, folga", ((0.03, "esquadro", None), (0.05, "esquadro", None), (0.05, "prumo", 15.0), (0.01, "prumo", None)))
def test_folga_da_viga_pouco_inclinada(g, sobe, corte, folga):
    """W 310: o eixo da viga acaba a 15 mm da alma do pilar. No corte em esquadro o canto de baixo avança h/2·sen; no corte a prumo, não."""
    from estructo.modelo import barras_metalicas as bm
    b = bm.BarraMetalica("I1", inicio=(6.0, 0.0, 2.0), fim=(9.0, 0.0, 2.0 + 3 * sobe), perfil="W 310 × 38,7", funcao="Viga")
    g.e.barras_metalicas.append(b)
    [x] = fazer(g, lgm.SIMPLES, b, g.p2, dentro=True, linhas=2, passos="80", folga=15.0)
    lido, a = do_tekla(g.e, x), math.atan(sobe)
    viga = next(p for p in lido["pecas"] if p["guid"].split(":")[0] == b.id)
    recua, desce = (155.0 * math.sin(a), 155.0 * math.cos(a)) if corte == "esquadro" else (0.0, 155.0 / math.cos(a))
    viga["minimo"][0], viga["minimo"][2] = 6020.25 - recua, 2000.0 + 20.25 * sobe - desce
    novo, avisos = tekla_para_edificio(lido)
    [y] = novo.ligacoes_metalicas
    assert y.parametros["folga"] == pytest.approx(folga or 10.0, abs=0.05)
    assert any("a folga da viga não se mediu" in q for q in avisos) == (folga is None)


@pytest.mark.parametrize("sentido", (1, -1))
@pytest.mark.parametrize("inclinada", (True, False))
def test_chapa_simples_inclinada_vai_e_volta(g, sentido, inclinada):
    [x] = fazer(g, lgm.SIMPLES, _inclinada(g, sentido), g.p2, dentro=True, linhas=2, passos="80", colunas=2, passo_colunas=70.0, inclinada=inclinada, borda=40.0, chanfro=15.0)
    novo, avisos = importar(g.e, x)
    confere(novo, x, dentro=True, linhas=2, colunas=2, passo_colunas=70.0, passos="80", folga=10.0, inclinada=inclinada, borda=40.0, chanfro=15.0)


@pytest.mark.parametrize("sentido", (1, -1))
def test_folga_medida_na_viga_inclinada(g, sentido):
    """A caixa da viga cortada a prumo a 25 mm da alma: o canto é o de baixo na que sobe e o de cima na que desce, a h/2/cos do eixo."""
    [x] = fazer(g, lgm.SIMPLES, b := _inclinada(g, sentido), g.p2, dentro=True, inclinada=True, linhas=2, passos="80", folga=25.0)
    lido = do_tekla(g.e, x)
    viga = next(p for p in lido["pecas"] if p["guid"].split(":")[0] == b.id)
    eixo = 1000.0 * (2 - sentido) + sentido * (5.25 + 25.0) / 3
    viga["minimo"][0] = 6000.0 + 5.25 + 25.0
    viga["minimo" if sentido > 0 else "maximo"][2] = eixo - sentido * 155.0 * 10 ** 0.5 / 3
    novo, avisos = tekla_para_edificio(lido)
    confere(novo, x, folga=25.0, borda_h=x.parametros["borda_h"] or 40.0)
    assert not any("não se mediu" in a for a in avisos)


def test_placa_de_base_so_com_os_furos(g):
    """Base plate (1042): 500 × 450 × 12 no pé do pilar, com quatro furos de 26 mm sem parafuso."""
    lido, p = _modelo(g)
    c = {"guid": "C", "numero": 1042, "nome": "Base plate", "pecas": [p["P1"]["guid"]]}
    lido["pecas"].append(_chapa_lida("CH", c, [(-250, -225, 6), (250, -225, 6), (250, 225, 6), (-250, 225, 6)], 12.0, [0, 0, 6]))
    lido["parafusos"].append(_grupo(c, [(x, y, 12) for y in (175, -175) for x in (200, -200)], [0, 0, 1], 20.0, 6.0, True))
    lido["soldas"].append(_solda("S", c, p["P1"]["guid"], "CH", 6.0, True))
    novo, avisos = tekla_para_edificio(lido)
    [y] = novo.ligacoes_metalicas
    v = y.parametros
    assert (v["graute"], v["furo"], v["diametro"], v["passo_x"], v["passo_y"], v["largura"], v["comprimento"]) == (0.0, 26.0, '3/4"', 400.0, 350.0, 500.0, 450.0)
    [cb] = novo.parafusos_metalicos
    assert cb.chumbador and len(cb.lugares) == 4 and any("embutimento a conferir" in a for a in avisos)
    assert not any("furos sem parafuso" in a for a in avisos)


BISEL, PARCIAL = "WELD_TYPE_BEVEL_GROOVE_SINGLE_BEVEL_BUTT", "WELD_TYPE_SINGLE_BEVEL_BUTT_WITH_BROAD_ROOT_FACE"


def _soldada_do_tekla(g):
    """Welded column with stiffeners (128) na mesa do pilar, lido do Tekla 2025 em 26/12/2026: a viga a 2 mm da mesa, três soldas dela no pilar (as mesas e a
    alma) e quatro enrijecedores de 120 × 221,6 com três soldas cada, todas em bisel dos dois lados e sem medida."""
    g.p1.angulo = math.pi / 2
    lido, p = _modelo(g, comeco=(0, 125.0))
    c = {"guid": "C", "numero": 128, "nome": "Welded column with stiffeners", "pecas": [p["P1"]["guid"], p["V1"]["guid"]]}
    for k, (sy, z) in enumerate(((-1, 3695), (1, 3995), (1, 3695), (-1, 3995))):
        q = _chapa_lida(f"EN{k}", c, [(110.8, sy * 5.25, z), (110.8, sy * 125.25, z), (-110.8, sy * 125.25, z), (-110.8, sy * 5.25, z)], 10.0, [0, sy * 65.5, z])
        for n in (0, 3):
            q["contorno"][n].update(chanfro="CHAMFER_LINE", x=12, y=12)
        lido["pecas"].append(q)
        lido["soldas"] += [{**_solda(f"SE{k}{n}", c, p["P1"]["guid"], f"EN{k}", 0.0, tipo=BISEL), "tipo_embaixo": BISEL} for n in range(3)]
    lido["soldas"] += [{**_solda(f"S{n}", c, p["P1"]["guid"], p["V1"]["guid"], 0.0, tipo=BISEL), "tipo_embaixo": BISEL} for n in range(3)]
    return lido


def test_viga_soldada_de_penetracao_vira_ligacao(g):
    novo, avisos = tekla_para_edificio(_soldada_do_tekla(g))
    [y] = novo.ligacoes_metalicas
    assert (y.tipo, y.parametros["solda"], y.parametros["lados"], y.parametros["onde"]) == (lgm.VIGA_SOLDADA, ps.TOTAL, ps.CONTORNO, ps.FABRICA)
    [dela] = [s for s in novo.soldas_metalicas if s.id in y.criadas.values()]
    assert (dela.tipo, dela.perna) == (ps.TOTAL, 0.0)
    # os enrijecedores de lá têm outra medida: ficam soltos, com as soldas deles, também de penetração
    assert len(novo.chapas_metalicas) == 4 and {s.tipo for s in novo.soldas_metalicas} == {ps.TOTAL} and len(novo.soldas_metalicas) == 1 + 12
    assert any("com 4 chapa(s) solta(s)" in a and "a viga começa a 2 mm da face do pilar" in a for a in avisos), avisos


@pytest.mark.parametrize("tipo, pecas", ((lgm.TOPO, ("v1", "p1")), (lgm.SIMPLES, ("v3", "v1")), (lgm.VIGA_SOLDADA, ("v1", "p1")), (lgm.BASE, ("p1",)), (lgm.ENRIJECEDORES, ("v1",))))
def test_solda_de_penetracao_vai_e_volta(g, tipo, pecas):
    [x] = fazer(g, tipo, *(getattr(g, p) for p in pecas), solda=ps.TOTAL, perna=8.0)
    dela = [s for s in g.e.soldas_metalicas if s.id in x.criadas.values()]
    assert [(s.tipo, s.perna) for s in dela] == [(ps.TOTAL, 0.0)]                      # a perna só vale no filete
    novo, _avisos = importar(g.e, x)
    confere(novo, x, solda=ps.TOTAL, perna=None)


def test_enrijecedor_do_pilar_continua_de_filete(g):
    g.p1.angulo = math.pi / 2
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, solda=ps.TOTAL)
    tipos = {k: s.tipo for k, i in x.criadas.items() for s in g.e.soldas_metalicas if s.id == i}
    assert tipos == {"S": ps.TOTAL, "SE": ps.FILETE}


@pytest.mark.parametrize("muda, porque", ((PARCIAL, "penetração parcial"), ("WELD_TYPE_FILLET", "filete e solda de penetração")))
def test_solda_que_a_ligacao_nao_guarda_fica_solta(g, muda, porque):
    lido = _soldada_do_tekla(g)
    lido["soldas"][-1].update(tipo=muda, perna=6.0)
    novo, avisos = tekla_para_edificio(lido)
    assert not novo.ligacoes_metalicas and any(porque in a for a in avisos), avisos
    assert {s.tipo for s in novo.soldas_metalicas} == {ps.TOTAL, lt.tipo_de_solda(muda)}


def test_emenda_com_chapas_de_topo_pelo_mesmo_componente(g):
    """Joining plates (14): duas chapas de topo entre as vigas."""
    [x] = fazer(g, lgm.EMENDA_TOPO, g.v2, espessura=16.0, posicao=2000.0)
    NUMEROS[lgm.EMENDA_TOPO] = (14, "Joining plates")
    lido = do_tekla(g.e, x)
    # as peças que ela liga são as das soldas: cada viga na chapa dela
    vigas = sorted({s["principal"] for s in lido["soldas"] if s.get("componente")})
    for lista in ("pecas", "parafusos", "soldas"):
        for d in lido[lista]:
            if d.get("componente"):
                d["componente"]["pecas"] = vigas
    novo, avisos = tekla_para_edificio(lido)
    assert [q.tipo for q in novo.ligacoes_metalicas] == [lgm.EMENDA_TOPO], avisos


def test_parametros_novos_da_macro(g):
    """Chapa 30 mm mais baixa em cima e 50 mm embaixo, com a furação automática dentro dela: 230 mm de altura na W 310."""
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, sobra_cima=-30.0, sobra_baixo=-50.0)
    chapa = next(c for c in g.e.chapas_metalicas if c.id == x.criadas["CH"])
    zs = [1000 * chapa.ponto(*q)[2] for q in chapa.contorno]
    assert (min(zs), max(zs)) == (pytest.approx(3740.0), pytest.approx(3970.0))
    furos = [1000 * q[2] for q in next(q for q in g.e.parafusos_metalicos if q.id == x.criadas["PF"]).lugares]
    assert min(furos) >= 3740.0 + 38.0 - 0.1 and max(furos) <= 3970.0 - 38.0 + 0.1 and (min(furos) + max(furos)) / 2 == pytest.approx(3855.0)


# --- o que é diferente não entra em silêncio ---------------------------------------------------------------------------
def _do_componente(lido, lista="pecas"):
    return [d for d in lido[lista] if d.get("componente")]


def _solto(lido, motivo):
    novo, avisos = tekla_para_edificio(lido)
    assert not novo.ligacoes_metalicas and any(motivo in a for a in avisos if a.startswith("Por que ficaram soltas")), avisos
    return novo


def test_placa_de_base_lancada_como_barra(g):
    """A placa de 500 × 450 que o Tekla lança ao longo dos 450 mm, com `height` 450 e o perfil CH12*500 (lida no Tekla 2025)."""
    lido, p = _modelo(g)
    c = {"guid": "C", "numero": 1042, "nome": "", "pecas": [p["P1"]["guid"]]}
    lido["pecas"].append({**_chapa_lida("CH", c, [(0, -225, 6), (0, 225, 6), (0, 225, 6)], 12.0, [0, 0, 6]), "classe": "Beam", "perfil": "CH12*500", "height": 450.0,
                          "width": 12.0, "linha": [[0, -225, 6], [0, 225, 6]],
                          "inicio": [0, -225, 6], "fim": [0, 225, 6], "eixo_x": [0, 1, 0], "eixo_y": [-1, 0, 0], "contorno": [],
                          "minimo": [-250, -225, 0], "maximo": [250, 225, 12]})
    lido["parafusos"].append(_grupo(c, [(x, y, 12) for y in (175, -175) for x in (200, -200)], [0, 0, 1], 20.0, 6.0, True))
    lido["soldas"].append(_solda("S", c, p["P1"]["guid"], "CH", 6.0, True))
    novo, _a = tekla_para_edificio(lido)
    [y] = novo.ligacoes_metalicas
    assert [y.parametros[k] for k in ("largura", "comprimento", "borda", "passo_x", "passo_y")] == [500.0, 450.0, 50.0, 400.0, 350.0]


@pytest.mark.parametrize("caso", ("na viga", "nenhuma"))
def test_solda_noutro_lugar_fica_solta(g, caso):
    [x] = fazer(g, lgm.SIMPLES, g.v3, g.v1)
    lido = do_tekla(g.e, x)
    if caso == "nenhuma":
        lido["soldas"] = []
    for s in lido["soldas"]:
        s["principal"] = next(p["guid"] for p in lido["pecas"] if p["guid"].split(":")[0] == g.v3.id)
    novo = _solto(lido, "a solda une outras peças, ou não está no Tekla")
    assert len(novo.soldas_metalicas) == len(lido["soldas"])


def test_furo_a_mais_na_chapa_fica_solto(g):
    """Um furo de 30 mm que a ligação não faz."""
    [x] = fazer(g, lgm.SIMPLES, g.v3, g.v1)
    lido = do_tekla(g.e, x)
    lido["pecas"] = copy.deepcopy(lido["pecas"])
    _do_componente(lido)[0]["cortes"] = [{"classe": "Beam", "tipo_perfil": "RU", "perfil": "D30", "height": 30.0, "width": 30.0, "linha": [[2960, 70, 3900], [3030, 70, 3900]]}]
    assert [len(c.furos) for c in _solto(lido, "a chapa tem furos diferentes").chapas_metalicas] == [1]


def _com_enrijecedores(g):
    g.p1.angulo += math.pi / 2                                            # a viga chega à mesa do pilar
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    lido = do_tekla(g.e, x)
    lido["pecas"] = copy.deepcopy(lido["pecas"])
    enr = [p for p in _do_componente(lido) if ".EN" in p["nome"]]
    assert len(enr) == 4
    return lido, enr


def test_enrijecedor_de_outro_aco_fica_solto(g):
    lido, enr = _com_enrijecedores(g)
    for p in enr:
        p["material"] = "A572-GR.50"
    novo, avisos = tekla_para_edificio(lido)
    [y] = novo.ligacoes_metalicas
    assert not y.parametros["enrijecer"] and sorted(c.aco for c in novo.chapas_metalicas) == ["ASTM A36"] + 4 * ["ASTM A572 Gr. 50"]
    assert any("com 4 chapa(s) solta(s)" in a for a in avisos)


def test_nenhuma_chapa_se_perde(g):
    """Um enrijecedor a mais, 35 mm abaixo de um dos de cima: as seis chapas do Tekla continuam aqui."""
    lido, enr = _com_enrijecedores(g)
    q = copy.deepcopy(next(p for p in enr if p["nome"].endswith("C1")))
    q["guid"] = "A MAIS"
    for ponto in q["contorno"]:
        ponto["p"] = [*ponto["p"][:2], ponto["p"][2] - 35.0]
    if q.get("centro"):
        q["centro"] = [*q["centro"][:2], q["centro"][2] - 35.0]
    lido["pecas"].append(q)
    novo, _a = tekla_para_edificio(lido)
    assert len(novo.chapas_metalicas) == 6 and len(novo.ligacoes_metalicas) == 1


def test_perna_diferente_vai_para_a_lista(g):
    lido, enr = _com_enrijecedores(g)
    dos = {p["guid"] for p in enr}
    for s in lido["soldas"]:
        if dos & {s["principal"], s["secundaria"]}:
            s["perna"] = s["perna_embaixo"] = 12.0
    _novo, avisos = tekla_para_edificio(lido)
    assert any("solda de 12 mm no Tekla" in a for a in avisos), avisos


def test_viga_sem_o_recorte_vai_para_a_lista(g):
    [x] = fazer(g, lgm.SIMPLES, g.v3, g.v1)
    lido = do_tekla(g.e, x)
    for p in lido["pecas"]:
        p["cortes"] = []
    _novo, avisos = tekla_para_edificio(lido)
    assert any("as mesas são recortadas aqui, e no Tekla não" in a for a in avisos), avisos


@pytest.mark.parametrize("folga", (10.0, 25.0))
def test_folga_na_viga_fora_dos_eixos(g, folga):
    """O galpão girado 30° em planta."""
    c, s = math.cos(math.pi / 6), math.sin(math.pi / 6)
    for p in g.e.pilares:
        p.x, p.y, p.angulo = p.x * c - p.y * s, p.x * s + p.y * c, p.angulo + math.pi / 6
    for pav in g.e.pavimentos:
        for v in pav.vigas:
            v.pontos = [(a * c - b * s, a * s + b * c) for a, b in v.pontos]
    g.e.barras_metalicas = []
    [x] = fazer(g, lgm.SIMPLES, g.v3, g.v1, folga=folga, borda_h=45.0, largura=110.0)
    confere(importar(g.e, x)[0], x, folga=folga, borda_h=45.0, largura=110.0)


def test_talas_com_as_vigas_mais_afastadas(g):
    """As vigas a 30 mm uma da outra, com a furação de quem está a 10."""
    [x] = fazer(g, lgm.TALAS, g.v2, folga=10.0, borda=40.0, posicao=2000.0)
    lido = do_tekla(g.e, x)
    a, b = sorted((p for p in lido["pecas"] if p["guid"].split(":")[0] == g.v2.id), key=lambda p: p["minimo"][0])[:2]
    a["maximo"][0] -= 10.0
    b["minimo"][0] += 10.0
    _solto(lido, "as vigas estão a 30 mm uma da outra, e os furos pedem 10 mm")


def test_sem_o_nome_o_motivo_aparece(g):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    lido = do_tekla(g.e, x, nome="")
    lido["soldas"] = []
    _solto(lido, "componente 144: a solda une")


def test_atualizar_projeto_importado_solto_nao_dobra(g, monkeypatch):
    """O projeto que a TK.5 importou solto, com os furos da chapa em dois grupos de parafusos."""
    from estructo.tekla import receber_componentes as rc
    from estructo.tekla.atualizar import planejar
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, enrijecer=False)
    lido = do_tekla(g.e, x)
    [grupo] = [d for d in lido["parafusos"] if d.get("componente")]
    outro = {**copy.deepcopy(grupo), "guid": "PF2", "pontos": grupo["pontos"][2:]}
    grupo["pontos"] = grupo["pontos"][:2]
    lido["parafusos"].append(outro)
    with monkeypatch.context() as m:
        m.setattr(rc, "montar", lambda *a: None)
        solto, _a = tekla_para_edificio(copy.deepcopy(lido))
    assert len(solto.parafusos_metalicos) == 2 and not solto.ligacoes_metalicas
    assert planejar(solto, lido).diferenca.vazia


@pytest.mark.parametrize("caso", ("falta um", "outro aço"))
def test_atualizar_com_enrijecedor_solto_ao_lado(g, caso):
    """A ligação que entrou com enrijecedores soltos, e os furos em dois grupos no Tekla: a mesma leitura de novo não muda nada."""
    from estructo.tekla.atualizar import planejar
    lido, enr = _com_enrijecedores(g)
    if caso == "falta um":
        lido["pecas"].remove(enr[0])
    else:
        for p in enr:
            p["material"] = "A572-GR.50"
    [grupo] = [d for d in lido["parafusos"] if d.get("componente")]
    lido["parafusos"].append({**copy.deepcopy(grupo), "guid": "PF2", "pontos": grupo["pontos"][2:]})
    grupo["pontos"] = grupo["pontos"][:2]
    novo, _a = tekla_para_edificio(copy.deepcopy(lido))
    assert len(novo.ligacoes_metalicas) == 1 and len(novo.parafusos_metalicos) == 1
    r = planejar(novo, lido)
    assert r.diferenca.vazia, r.linhas


def test_recorte_longe_da_ligacao_nao_conta(g):
    [x] = fazer(g, lgm.SIMPLES, g.v3, g.v1)
    lido = copy.deepcopy(do_tekla(g.e, x))
    viga = next(p for p in lido["pecas"] if p["guid"].split(":")[0] == g.v3.id)
    for c in viga["cortes"]:
        for q in c["contorno"]:
            q["p"] = [q["p"][0], q["p"][1] + 4000.0, q["p"][2]]
    _novo, avisos = tekla_para_edificio(lido)
    assert any("as mesas são recortadas aqui, e no Tekla não" in a for a in avisos), avisos


@pytest.mark.parametrize("caso", ("falta um", "outro aço"))
def test_atualizar_viga_soldada_com_enrijecedor_solto(g, caso):
    """A viga soldada em três partes (alma e mesas) entra com uma solda só, e não volta a três na mesma leitura."""
    from estructo.modelo import comandos as cmd
    from estructo.tekla.atualizar import planejar
    g.p1.angulo += math.pi / 2
    [x] = fazer(g, lgm.VIGA_SOLDADA, g.v1, g.p1)
    lido = copy.deepcopy(do_tekla(g.e, x))
    enr = _do_componente(lido)
    guids = {p["guid"] for p in enr}
    [solda] = [s for s in lido["soldas"] if not guids & {s["principal"], s["secundaria"]}]
    lido["soldas"] += [{**copy.deepcopy(solda), "guid": f"PARTE{k}"} for k in (1, 2)]
    if caso == "falta um":
        lido["pecas"].remove(enr[0])
    else:
        enr[0]["material"] = "A572-GR.50"
    novo, _a = tekla_para_edificio(copy.deepcopy(lido))
    assert [y.tipo for y in novo.ligacoes_metalicas] == [lgm.VIGA_SOLDADA]
    for _vez in range(2):
        r = planejar(novo, copy.deepcopy(lido))
        assert r.diferenca.vazia, r.linhas
        cmd.aplicar(novo, r.diferenca)
        novo.ponte_tekla = r.registro()


@pytest.mark.parametrize("quais, medida", ((("em cima", "outra ponta"), True), (("em cima", "embaixo"), False)))
def test_folga_com_a_viga_recortada_fora_dos_eixos(quais, medida):
    """A caixa do sólido girado só dá a ponta se o canto dela é o de uma mesa inteira: com as duas recortadas, não se mede."""
    from types import SimpleNamespace

    import numpy as np

    from estructo.modelo import perfis_metalicos as pf
    from estructo.tekla.receber_componentes import _comeco
    nome, c = "W 310 × 38,7", math.sqrt(0.5)
    p = pf.perfil(nome)
    X, Y, Z = np.array([c, c, 0.0]), np.array([-c, c, 0.0]), np.array([0.0, 0.0, 1.0])
    cantos = np.array([s * X + y * Y + z * Z for s in (18.0, 5000.0) for y in (-p.b / 2, p.b / 2) for z in (-p.h / 2, p.h / 2)])
    lugar = {"em cima": 40.0 * X + 150.0 * Z, "embaixo": 40.0 * X - 150.0 * Z, "outra ponta": 4960.0 * X + 150.0 * Z}
    d = {"minimo": cantos.min(axis=0).tolist(), "maximo": cantos.max(axis=0).tolist(),
         "cortes": [{"classe": "ContourPlate", "contorno": [{"p": lugar[q].tolist()}]} for q in quais]}
    lida = _comeco(d, SimpleNamespace(nome=nome), np.zeros(3), X, Y, Z)
    assert lida == pytest.approx(18.0) if medida else lida is None


def test_largura_da_chapa_com_virgula_no_perfil():
    from estructo.tekla.receber_ligacoes import _secao_da_barra_chata
    assert _secao_da_barra_chata({"perfil": "PL12,7*500"}, [450.0, 12.7]) == (12.7, 500.0)
