"""AS.4m: o perfil de aço curvo na ponte com o Tekla. Corda de 6 m com flecha de 1 m: R = 5 m e meio ângulo asen(0,6), do triângulo 3-4-5."""
from __future__ import annotations

import copy
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.geometria.solidos import solidos_do_elemento
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cmd
from estructo.modelo import perfis_metalicos as pm
from estructo.tekla import curvas
from estructo.tekla.atualizar import planejar
from estructo.tekla.casar import casar
from estructo.tekla.enviar import edificio_para_tekla
from estructo.tekla.marca import LIMITE
from estructo.tekla.receber import tekla_para_edificio
from estructo.tekla.simular import leitura
from tests.tekla_de_mentira import edificio_metalico

W, TR, TC = "W 310 × 38,7", "TR 100 × 50 × 3,00", "TC 60,30 × 2,00"
VOLTA = math.pi / 2
PLANOS = {"de pé": ((0.0, 0.0, 5.0), (6.0, 0.0, 5.0)), "deitada em diagonal": ((1.0, 1.0, 4.0), (5.0, 4.0, 4.0)), "no espaço": ((0.0, 0.0, 4.0), (4.0, 3.0, 6.0)),
          "a prumo": ((2.0, 1.0, 0.0), (2.0, 1.0, 4.0))}


def _laminado(forma):
    return next(p.nome for p in pm.catalogo().values() if p.forma == forma and p.familia in pm.FAMILIAS_DE_ACO and p.familia not in pm.DOBRADOS)


def _obra(perfil=W, **k):
    e = edificio_metalico()
    dados = {"inicio": (0.0, 0.0, 5.0), "fim": (6.0, 0.0, 5.0), "perfil": perfil, "flecha": 1.0, "curva_para": bm.ACIMA, "funcao": "Viga de cobertura", **k}
    e.barras_metalicas.append(bm.BarraMetalica("B9", id="CURVA", **dados))
    return e


def _so(lido, ident="CURVA"):
    return next(p for p in lido["pecas"] if p["id"].startswith(ident))


def _crua(lido):
    """Como a ponte devolve: sem o que `curvas.completar` acrescenta."""
    return {**lido, "pecas": [{k: v for k, v in p.items() if k not in ("arco", "quarto")} for p in lido["pecas"]]}


def _curva(e, nome="B9"):
    return next(b for b in e.barras_metalicas if b.nome == nome)


def _mesmo_perfil(a, b):
    """O mesmo sólido: pontas, meio do arco, caixa e centro."""
    p, q = curvas.pontos(bm.arco_montado(a)), curvas.pontos(bm.arco_montado(b))
    assert np.allclose(p, q, atol=2e-5)
    for x, y in zip(_do_3d(a)[:2], _do_3d(b)[:2]):
        assert np.allclose(x, y, atol=1e-4)


def _do_3d(b, partes=0):
    """(caixa, centro e volume) da malha do 3D, pelos tetraedros: outra conta, por trechos retos."""
    from estructo.geometria import solidos_metalicos as sm
    antes = sm.PEDACOS_DO_ARCO
    sm.PEDACOS_DO_ARCO = partes or antes
    try:
        e = _obra()
        e.barras_metalicas[-1] = replace(b, id="CURVA")
        s, = solidos_do_elemento(e, "CURVA")
    finally:
        sm.PEDACOS_DO_ARCO = antes
    v = np.array(s.vertices)
    o = v.mean(0)
    t = v[np.array(s.triangulos)] - o
    vol = np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])) / 6
    return np.array([v.min(0), v.max(0)]), (t.sum(1) / 4 * vol[:, None]).sum(0) / vol.sum() + o, abs(vol.sum())


# --- a ida ------------------------------------------------------------------------------------------------------------------
def test_vai_como_peca_curva_de_tres_pontos():
    e = _obra()
    envio = edificio_para_tekla(e)
    d = _so(envio)
    assert d["classe"] == "PolyBeam" and d["contorno"] == [[0, 0, 5000], [3000, 0, 6000], [6000, 0, 5000]]
    assert d["perfil"] == "HI310-5.8-9.7*165" and d["tipo"] == "Barra:Viga de cobertura"
    # na ponta, a altura aponta para fora do centro (3, 0, 1): (−3; 4)/5
    assert d["altura"] == pytest.approx([-0.6, 0, 0.8]) and d["tangente"] == pytest.approx([0.8, 0, 0.6])
    # no alto, a flecha mais meia altura do perfil; nas pontas, o canto de baixo sai h/2·0,8 da linha
    assert d["caixa"][1][2] == pytest.approx(6155, abs=0.1) and d["caixa"][0][2] == pytest.approx(5000 - 155 * 0.8, abs=0.1)
    assert d["caixa"][1][0] == pytest.approx(6000 + 155 * 0.6, abs=0.1) and d["caixa"][1][1] == pytest.approx(82.5)
    assert not [a for a in envio["avisos"] if "urv" in a]
    assert all(len(t) <= LIMITE for t in d["base"])


@pytest.mark.parametrize("forma", ["I", "U", "L", "TR", "TC"])
@pytest.mark.parametrize("plano", PLANOS)
@pytest.mark.parametrize("lado, giro", [(bm.ACIMA, 0.0), (bm.DIREITA, 0.0), (bm.ABAIXO, VOLTA), (bm.ESQUERDA, 2 * VOLTA)])
def test_caixa_e_centro_sao_os_do_3d(forma, plano, lado, giro):
    a, z = PLANOS[plano]
    b = bm.BarraMetalica("B9", inicio=a, fim=z, perfil=_laminado(forma) if forma in "IUL" else TR if forma == "TR" else TC, flecha=0.7, curva_para=lado, angulo=giro)
    d = curvas.para_o_tekla(b)
    caixa, centro, volume = _do_3d(b, 400)
    if forma in ("TR", "TC"):                                          # a malha do tubo não separa o furo: o centro e o volume saem à mão
        p, arco = pm.perfil(b.perfil), bm.arco_montado(b)
        area = math.pi * (p.h - p.tw) * p.tw if forma == "TC" else p.h * p.b - (p.h - 2 * p.tw) * (p.b - 2 * p.tw)
        volume, alfa = area / 1e6 * arco.raio * arco.abertura, arco.abertura / 2
        # o centro da área a R·sen(α)/α do centro do arco, mais i²/R, com i < 5 cm: 0,5 mm neste raio
        centro = np.array(arco.centro) + arco.raio * math.sin(alfa) / alfa * np.array(arco.n)
        assert volume == pytest.approx(d["volume"] / 1e9, rel=0.03)      # os cantos do tubo retangular são arredondados
        assert np.allclose(np.array(d["centro"]) / 1000, centro, atol=8e-4) and np.allclose(np.array(d["caixa"]) / 1000, caixa, atol=2e-4)
        return
    assert np.allclose(np.array(d["caixa"]) / 1000, caixa, atol=2e-4)
    assert np.allclose(np.array(d["centro"]) / 1000, centro, atol=2e-4)
    assert d["volume"] / 1e9 == pytest.approx(volume, rel=1e-3)


def test_curva_muito_aberta_avisa():
    """O Tekla desenha reta a curva com 1 − cos(θ) < 2·10⁻⁶ entre as metades: θ ≅ 4f/L, ou seja, f < L/2000 = 3 mm."""
    assert [any("pode desenhar o perfil reto: B9" in a for a in edificio_para_tekla(_obra(flecha=f))["avisos"]) for f in (0.0028, 0.0032)] == [True, False]


# --- a volta ----------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("identificada", [True, False])
@pytest.mark.parametrize("forma", ["I", "U", "L", "TR", "TC"])
@pytest.mark.parametrize("plano", PLANOS)
def test_ida_e_volta(forma, plano, identificada):
    a, z = PLANOS[plano]
    perfil = _laminado(forma) if forma in "IUL" else TR if forma == "TR" else TC
    for lado, giro in ((bm.ACIMA, 0.0), (bm.DIREITA, VOLTA), (bm.ABAIXO, 2 * VOLTA), (bm.ESQUERDA, -VOLTA)):
        e = _obra(perfil, inicio=a, fim=z, flecha=0.7, curva_para=lado, angulo=giro, pos_altura=bm.ABAIXO, desloc_lateral=0.03, ponta_fim=0.1, funcao="Barra")
        novo, avisos = tekla_para_edificio(_crua(leitura(edificio_para_tekla(e), identificada)))
        b = _curva(novo)
        assert b.perfil == perfil and not bm.erro_da_curva(b)
        _mesmo_perfil(_curva(e), b)
        assert not [x for x in avisos if "B9" in x]


def test_ponto_do_arco_em_qualquer_lugar_e_viga_com_raio():
    """A pessoa clica o ponto do meio onde quiser; a «Viga curva» do Tekla traz a linha de centro em vários pontos."""
    lido = _crua(leitura(edificio_para_tekla(_obra())))
    d = _so(lido)
    fora_do_meio = [3000 + 5000 * math.sin(0.3), 0.0, 1000 + 5000 * math.cos(0.3)]
    d["contorno"][1]["p"] = fora_do_meio
    _mesmo_perfil(_curva(_obra()), _curva(tekla_para_edificio(lido)[0]))
    linha = [[3000 + 5000 * math.sin(a), 0.0, 1000 + 5000 * math.cos(a)] for a in np.linspace(-math.asin(0.6), math.asin(0.6), 9)]
    d.update(classe="Beam", linha=linha, inicio=linha[0], fim=linha[-1])
    _mesmo_perfil(_curva(_obra()), _curva(tekla_para_edificio(lido)[0]))


@pytest.mark.parametrize("giro", [15, 45, 60, 135, -45, -135])
def test_volta_com_o_giro_fora_do_esquadro(giro):
    """A 45° o quadro da posição está na divisa de duas voltas: o lado da curva sai do giro já arredondado."""
    for lado in bm.LADOS_DA_CURVA:
        for pos in ({}, {"pos_altura": bm.ABAIXO, "ponta_fim": 0.15}):
            e = _obra(angulo=math.radians(giro), curva_para=lado, fim=(5.0, 2.0, 5.5), **pos)
            _mesmo_perfil(_curva(e), _curva(tekla_para_edificio(_crua(leitura(edificio_para_tekla(e))))[0]))
            lido, la = _mudar(e, flecha=0.6)
            cmd.aplicar(e, planejar(e, lido).diferenca)
            _mesmo_perfil(la, _curva(e))


def test_por_no_arco_desfaz_o_arco_montado():
    sorte = np.random.default_rng(4)
    for _ in range(3000):
        a, z = sorte.uniform(-5, 5, (2, 3))
        corda = math.dist(a, z)
        if corda < 1.5:
            continue
        b = bm.BarraMetalica("B9", inicio=tuple(a), fim=tuple(z), perfil=W, flecha=corda * sorte.uniform(0.02, 0.3), curva_para=str(sorte.choice(bm.LADOS_DA_CURVA)),
                             angulo=float(sorte.choice([0, 1, 2, 3])) * VOLTA / 2 + sorte.uniform(-0.05, 0.05), pos_altura=str(sorte.choice(bm.NA_ALTURA)),
                             pos_plano=str(sorte.choice(bm.NO_PLANO)), ponta_inicio=sorte.uniform(-0.1, 0.2), ponta_fim=sorte.uniform(-0.1, 0.2))
        outra = replace(b)
        curvas.por_no_arco(outra, bm.arco_montado(b), curvas.quarto_real(b))
        assert np.allclose(curvas.pontos(bm.arco_montado(outra)), curvas.pontos(bm.arco_montado(b)), atol=1e-4), b


@pytest.mark.parametrize("forma", ["I", "U", "L", "TR"])
@pytest.mark.parametrize("lado", bm.LADOS_DA_CURVA)
@pytest.mark.parametrize("invertida", [False, True])
def test_cortada_no_tekla_nao_gira(forma, lado, invertida):
    """O corte de prumo a 40 cm da ponta muda a caixa e o centro da peça, não a posição da seção."""
    e = _obra(_laminado(forma) if forma != "TR" else TR, curva_para=lado, funcao="Barra")
    lido = _crua(leitura(edificio_para_tekla(e)))
    d = _so(lido)
    d["cortes"] = [{"classe": "CutPlane"}]
    if invertida:
        d["contorno"].reverse()
    d["maximo"] = [5600.0, *d["maximo"][1:]]
    d["centro"] = [d["centro"][0] - 200.0, d["centro"][1], d["centro"][2] + 40.0]
    assert planejar(e, lido).linhas == [("Resultado", "nada mudou no Tekla")]
    assert invertida or not casar(edificio_para_tekla(e), edificio_para_tekla(e), lido)["mudadas_no_tekla"]


def test_o_que_nao_se_curva_aqui_fica_fora_com_o_motivo():
    lido = _crua(leitura(edificio_para_tekla(_obra()), identificada=False))
    d = next(p for p in lido["pecas"] if p["nome"] == "B9")
    d.update(perfil="CC200-3-25-75", tipo_perfil="C")
    novo, avisos = tekla_para_edificio(lido)
    assert not any(b.flecha for b in novo.barras_metalicas) and any("não são curvados" in a for a in avisos)


# --- atualizar ----------------------------------------------------------------------------------------------------------------
def _mudar(e, **k):
    """O modelo do Tekla depois de a curva ser mudada lá."""
    base = _so(edificio_para_tekla(e))["base"]
    la = copy.deepcopy(e)
    for c, v in k.items():
        setattr(_curva(la), c, v)
    lido = _crua(leitura(edificio_para_tekla(la)))
    _so(lido)["base"] = base
    return lido, _curva(la)


def test_nada_mudou():
    e = _obra(pos_altura=bm.ABAIXO)
    assert planejar(e, _crua(leitura(edificio_para_tekla(e)))).linhas == [("Resultado", "nada mudou no Tekla")]


@pytest.mark.parametrize("muda", [{"flecha": 0.6}, {"fim": (6.5, 0.4, 5.2)}, {"curva_para": bm.DIREITA}, {"angulo": VOLTA}, {"perfil": "W 200 × 35,9"},
                                  {"flecha": 0.0}])
def test_a_mudanca_no_tekla_vem(muda):
    # apoiado por cima da linha, com o perfil passando 20 cm dela: a posição fica, e o perfil vai aonde está no Tekla
    e = _obra(desloc_altura=-0.2, ponta_fim=0.2)
    lido, la = _mudar(e, **muda)
    r = planejar(e, lido)
    assert [q[0] for q in r.linhas] == ["Resultado", "Muda"], r.linhas
    cmd.aplicar(e, r.diferenca)
    b = _curva(e)
    assert (b.perfil, b.desloc_altura, b.ponta_fim) == (la.perfil, -0.2, 0.2)
    if la.flecha:
        _mesmo_perfil(la, b)
    else:
        assert not b.flecha and np.allclose(bm.eixo_montado(b), bm.eixo_montado(la), atol=1e-5)


def test_reta_curvada_no_tekla():
    e = _obra(flecha=0.0)
    lido, la = _mudar(e, flecha=0.8)
    cmd.aplicar(e, planejar(e, lido).diferenca)
    _mesmo_perfil(la, _curva(e))


def test_terca_curvada_no_tekla_nao_vem():
    e = _obra(flecha=0.0, funcao="Terça")
    lido, _la = _mudar(e, flecha=0.8)
    r = planejar(e, lido)
    assert r.diferenca.vazia and any(t == "Não veio" and "só barra, viga de cobertura e banzo" in x for t, x in r.linhas)


def test_o_que_nao_vem_diz_por_que_e_nao_parte_a_barra():
    e = _obra()
    lido, _la = _mudar(e)
    _so(lido)["contorno"][1]["chanfro"] = "CHAMFER_NONE"                # a pessoa tirou o arco: ficam dois trechos retos
    r = planejar(e, lido)
    assert r.diferenca.vazia and ("Não veio", "B9: no Tekla ela tem vários trechos; mude aqui se for o caso") in r.linhas
    lido, _la = _mudar(e)
    _so(lido)["contorno"][1]["p"] = [3000.0, 0.0, 8300.0]
    r = planejar(e, lido)
    assert r.diferenca.vazia and any(t == "Não veio" and "mais de meia volta" in x for t, x in r.linhas)


def test_importar_a_terca_curvada_la_nao_traz_barra_invalida():
    lido, _la = _mudar(_obra(flecha=0.0, funcao="Terça"), flecha=0.8)
    novo, avisos = tekla_para_edificio(lido)
    assert not any(b.nome == "B9" for b in novo.barras_metalicas) and any("B9" in a and "só barra, viga de cobertura e banzo" in a for a in avisos)


def test_recuada_ate_sobrar_uma_reta_vai_reta():
    e = _obra(flecha=0.0011, ponta_fim=-0.6)
    lido = _crua(leitura(edificio_para_tekla(e)))
    assert _so(lido)["classe"] == "Beam" and planejar(e, lido).diferenca.vazia


@pytest.mark.parametrize("antes, depois", [(0.0, 1.0), (1.0, 0.0)])
def test_feita_no_tekla_e_curvada_aqui_e_enviada(antes, depois):
    lido = _crua(leitura(edificio_para_tekla(_obra(flecha=antes, fim=(6.0, 0.0, 6.0))), identificada=False))
    novo = tekla_para_edificio(lido)[0]
    b = _curva(novo)
    b.flecha = depois
    envio = edificio_para_tekla(novo)
    feita = casar(envio, envio, lido, conhecidas=novo.ponte_tekla["pecas"])
    assert [p["nome"] for p in feita["pecas"]] == ["B9"] and any("apague-a lá" in a for a in feita["avisos"]) and not feita["mudadas_no_tekla"]


@pytest.mark.parametrize("forma", ["I", "U", "L"])
@pytest.mark.parametrize("giro", [k * VOLTA for k in range(4)])
def test_lancada_no_outro_sentido_e_a_mesma(forma, giro):
    e = _obra(_laminado(forma), curva_para=bm.DIREITA, angulo=giro)
    lido = _crua(leitura(edificio_para_tekla(e)))
    _so(lido)["contorno"].reverse()
    assert planejar(e, lido).diferenca.vazia


@pytest.mark.parametrize("antes, depois", [(0.0, 1.0), (1.0, 0.0)])
def test_a_peca_de_antes_de_curvar_nao_volta(antes, depois):
    """O Tekla não troca a peça reta pela curva: a nova é criada, e a antiga fica lá com a identificação dela."""
    e = _obra(flecha=antes)
    velha = {**_so(leitura(edificio_para_tekla(e))), "guid": "VELHA"}
    _curva(e).flecha = depois
    lido = leitura(edificio_para_tekla(e))
    lido["pecas"].insert(0, velha)
    e.ponte_tekla = {"envios": [], "pecas": {p["guid"]: {"ids": [p["id"]], "envio": "", "marca": None} for p in lido["pecas"] if p["guid"] != "VELHA"}}
    r = planejar(e, _crua(lido))
    assert r.diferenca.vazia and any(t == "Só no Tekla" and x.startswith("B9") for t, x in r.linhas), r.linhas


# --- o reenvio -----------------------------------------------------------------------------------------------------------------
def test_reenvio_reconhece_a_curva_e_nao_a_troca_pela_reta():
    e = _obra()
    envio = edificio_para_tekla(e)
    feita = casar(envio, envio, _crua(leitura(envio, identificada=False)))
    assert feita["reconhecidas"] == len(envio["pecas"]) and not feita["pecas"]
    reta = edificio_para_tekla(_obra(flecha=0.0))
    feita = casar(envio, envio, _crua(leitura(reta, identificada=False)))
    assert [p["nome"] for p in feita["pecas"]] == ["B9"]


def test_mudada_no_tekla_fica_como_la():
    e = _obra()
    lido, _la = _mudar(e, flecha=0.6)
    envio = edificio_para_tekla(e)
    assert casar(envio, envio, lido)["mudadas_no_tekla"] == ["B9"]


def test_curva_com_ligacoes_prende_as_pecas_e_volta_sem_mudar():
    """As chapas, os parafusos e as soldas (TK.5) no perfil curvo, que para na face da chapa de topo, a 16 mm do pilar."""
    from estructo.modelo import ligacoes_modelo as lgm
    from tests.test_macros_de_ligacao_met28 import fazer
    g = _ligada()
    fazer(g, lgm.TOPO, g.arco, g.p1, espessura=16.0)
    envio = edificio_para_tekla(g.e)
    d = _so(envio, g.arco.id)
    [(p, n)] = d["planos"]
    assert p[1] == pytest.approx(139.0, abs=0.01) and n == pytest.approx([0, -1, 0], abs=1e-9)
    assert any(p["tipo"] == "Chapa metálica" for p in envio["pecas"])
    presos = [i for q in envio["parafusos"] + envio["soldas"] for i in (q.get("pecas") or [q.get("principal"), q.get("secundaria")])]
    assert d["id"] in presos
    assert planejar(g.e, _crua(leitura(envio))).linhas == [("Resultado", "nada mudou no Tekla")]


# --- os cortes das ligações (AS.4u) ------------------------------------------------------------------------------------------
# O arco de `test_ligacoes_do_curvo_as4f`: corda de 5 m em Y, flecha de 0,50 m, R = 6,5 m e o centro em (y, z) = (2,5; −1,0). Contas de círculo.
R, ALTO, FACE, MEIA = 6.5, -1.0, 0.123, 0.155
EM_CIMA = ALTO + math.sqrt(R * R - (2.5 - FACE) ** 2)                    # onde o eixo do arco chega à face do pilar


def _ligada(*tipos, **campos):
    """O galpão com o arco de pilar a pilar e uma ligação de cada tipo, a primeira no começo e a segunda no fim."""
    from tests.test_macros_de_ligacao_met28 import fazer, galpao
    g = galpao()
    g.arco = bm.BarraMetalica("VC2", **{"inicio": (0.0, 0.0, 5.0), "fim": (0.0, 5.0, 5.0), "perfil": W, "funcao": "Barra", "flecha": 0.5, **campos})
    g.e.barras_metalicas.append(g.arco)
    for tipo, pilar in zip(tipos, (g.p1, g.e.pilares[3])):
        fazer(g, tipo, g.arco, pilar)
    return g


def _soldada(**campos):
    from estructo.modelo import ligacoes_modelo as lgm
    return _ligada(lgm.VIGA_SOLDADA, lgm.VIGA_SOLDADA, **campos)


def _andou(d, *v):
    """A peça lida, movida no Tekla."""
    v = np.array(v, float)
    for q in d["contorno"]:
        q["p"] = (np.array(q["p"]) + v).tolist()
    for k in ("minimo", "maximo", "centro"):
        d[k] = (np.array(d[k]) + v).tolist()
    d["bruto"] = [(np.array(q) + v).tolist() for q in d["bruto"]]


def test_as_pontas_ligadas_vao_com_o_plano_do_corte():
    g = _soldada()
    envio = edificio_para_tekla(g.e)
    d = _so(envio, g.arco.id)
    assert not any("VC2" in a for a in envio["avisos"])
    (p0, n0), (p1, n1) = d["planos"]
    assert p0 == pytest.approx([0, 1000 * FACE, 1000 * EM_CIMA], abs=0.01) and n0 == pytest.approx([0, -1, 0], abs=1e-9)
    assert p1 == pytest.approx([0, 5000 - 1000 * FACE, 1000 * EM_CIMA], abs=0.01) and n1 == pytest.approx([0, 1, 0], abs=1e-9)
    # a peça segue no mesmo círculo até a mesa de baixo, a que chega por último, passar 20 mm do plano; não vai mais até o eixo do pilar
    pontos = np.array(d["contorno"]) / 1000
    assert np.hypot(pontos[:, 1] - 2.5, pontos[:, 2] - ALTO) == pytest.approx(R, abs=1e-5)
    seno = (2.5 - pontos[0][1]) / R
    assert 2.5 - (R - MEIA) * seno == pytest.approx(FACE - 0.02, abs=0.0015)
    assert 0.0 < pontos[0][1] < FACE and pontos[1] == pytest.approx([0.0, 2.5, 5.5], abs=1e-5)
    # a caixa e o centro são os da peça antes dos planos, como a ponte a confere
    assert d["caixa"][0][1] == pytest.approx(1000 * (2.5 - (R + MEIA) * seno), abs=0.1)


@pytest.mark.parametrize("chapa, graute", [(25.0, 30.0), (16.0, 0.0)])
def test_os_dois_pes_do_arco_pleno_terminam_na_chapa(chapa, graute):
    """O corte é na horizontal, a 1,6° ou menos do esquadro do arco. Com a chapa fina, os 20 mm de sobra passariam de meia volta: vai a que couber."""
    from estructo.modelo import ligacoes_modelo as lgm
    from tests.test_macros_de_ligacao_met28 import fazer
    g = _ligada(inicio=(1.0, 2.0, 0.0), fim=(5.0, 2.0, 0.0), flecha=2.0)
    fazer(g, lgm.BASE, g.arco, espessura=chapa, graute=graute)
    envio = edificio_para_tekla(g.e)
    d = _so(envio, g.arco.id)
    fora, z = 1000 * math.sqrt(4.0 - ((chapa + graute) / 1000) ** 2), chapa + graute
    if d.get("planos"):
        assert [n for _p, n in d["planos"]] == [pytest.approx([0, 0, -1], abs=1e-9)] * 2
        assert [p for p, _n in d["planos"]] == [pytest.approx([3000 - s * fora, 2000, z], abs=0.01) for s in (1, -1)]
        assert all(-0.01 <= q[2] < z for q in (d["contorno"][0], d["contorno"][2]))
    else:
        assert d["contorno"][0] == pytest.approx([3000 - fora, 2000, z], abs=0.01)
    assert not any("VC2" in a for a in envio["avisos"])
    assert planejar(g.e, _crua(leitura(envio))).linhas == [("Resultado", "nada mudou no Tekla")]


def test_emenda_na_tangente_acaba_no_corte_sem_plano():
    from estructo.modelo import ligacoes_modelo as lgm
    from tests.test_macros_de_ligacao_met28 import fazer
    g = _ligada()
    g.e.barras_metalicas.append(r := bm.BarraMetalica("VR", inicio=(0.0, 5.0, 5.0), fim=(0.0, 7.4, 4.0), perfil=W, funcao="Barra"))
    fazer(g, lgm.EMENDA_TOPO, g.arco, r, espessura=19.0)
    d = _so(edificio_para_tekla(g.e), g.arco.id)
    # o eixo do arco para onde a reta tangente ao fim dele anda 19 mm: R·sen(a) = 19
    y, z = 5.0 - 2.5, 6.0
    a = math.atan2(y, z) - math.asin(0.019 / R)
    assert not d.get("planos") and d["contorno"][0] == [0, 0, 5000]
    assert d["contorno"][2] == pytest.approx([0, 2500 + 6500 * math.sin(a), -1000 + 6500 * math.cos(a)], abs=0.01)


def test_recuada_pela_ligacao_ate_quase_reta_vai_reta_e_cortada():
    g = _soldada(flecha=0.00105)
    d = _so(edificio_para_tekla(g.e), g.arco.id)
    assert d["classe"] == "Viga" and "arco" not in d
    assert sorted((d["inicio"][1], d["fim"][1])) == pytest.approx([123.0, 4877.0], abs=0.01) and not d.get("planos")
    assert planejar(g.e, _crua(leitura(edificio_para_tekla(g.e)))).linhas == [("Resultado", "nada mudou no Tekla")]


def test_plano_que_pegaria_o_resto_do_arco_nao_vai():
    """Corte muito inclinado no arco quase pleno: o plano atravessa a outra perna. A peça vai inteira, e o envio avisa."""
    from estructo.modelo.ligacoes_modelo import NoPerfil
    b = bm.BarraMetalica("B9", inicio=(0.0, 0.0, 0.0), fim=(4.0, 0.0, 0.0), perfil=W, flecha=1.95)
    assert curvas.cortada(b, NoPerfil(cortes=[((0.05, 0.0, 0.3), (0.0, 0.0, 0.0), (-0.6, 0.0, 0.8))])) is None
    arco, planos = curvas.cortada(b, NoPerfil(cortes=[((0.05, 0.0, 0.3), (0.0, 0.0, 0.0), (0.6, 0.0, 0.8))]))
    assert len(planos) == 1 and planos[0][1] == pytest.approx((-0.6, 0.0, -0.8))


def test_o_envio_avisa_da_curva_que_foi_sem_os_cortes(monkeypatch):
    monkeypatch.setattr(curvas, "cortada", lambda b, x=None: None)
    g = _soldada()
    envio = edificio_para_tekla(g.e)
    d = _so(envio, g.arco.id)
    assert any("sem todos os cortes" in a and "VC2" in a for a in envio["avisos"])
    assert not d.get("planos") and d["contorno"][0] == [0, 0, 5000] and d["contorno"][2] == [0, 5000, 5000]


# --- a volta da peça cortada
def test_cortada_pelas_ligacoes_volta_sem_mudar():
    g = _soldada()
    lido = _crua(leitura(edificio_para_tekla(g.e)))
    assert len(_so(lido, g.arco.id)["cortes"]) == 2
    _so(lido, g.arco.id)["centro"][2] += 9.0                             # o centro de gravidade lido é o da peça já cortada
    assert planejar(g.e, lido).linhas == [("Resultado", "nada mudou no Tekla")]


@pytest.mark.parametrize("invertida", [False, True])
def test_movida_no_tekla_a_linha_continua_de_eixo_a_eixo(invertida):
    g = _soldada()
    lido = _crua(leitura(edificio_para_tekla(g.e)))
    d = _so(lido, g.arco.id)
    _andou(d, 0.0, 0.0, 300.0)
    if invertida:
        d["contorno"].reverse()
    cmd.aplicar(g.e, planejar(g.e, lido).diferenca)
    b = _curva(g.e, "VC2")
    assert b.inicio == pytest.approx((0.0, 0.0, 5.3), abs=1e-4) and b.fim == pytest.approx((0.0, 5.0, 5.3), abs=1e-4)
    assert b.flecha == pytest.approx(0.5, abs=1e-4) and b.curva_para == bm.ACIMA


def test_uma_ponta_ligada_so_ela_ganha_a_sobra():
    from estructo.modelo import ligacoes_modelo as lgm
    g = _ligada(lgm.VIGA_SOLDADA)
    d = _so(edificio_para_tekla(g.e), g.arco.id)
    assert len(d["planos"]) == 1 and d["contorno"][2] == [0, 5000, 5000]
    lido = _crua(leitura(edificio_para_tekla(g.e)))
    _andou(_so(lido, g.arco.id), 0.0, 0.0, 200.0)
    cmd.aplicar(g.e, planejar(g.e, lido).diferenca)
    b = _curva(g.e, "VC2")
    assert b.inicio == pytest.approx((0.0, 0.0, 5.2), abs=1e-4) and b.fim == pytest.approx((0.0, 5.0, 5.2), abs=1e-4)


def test_endireitada_no_tekla_cada_ponta_anda_o_que_faltava_do_arco():
    g = _soldada()
    envio = edificio_para_tekla(g.e)
    base, sobra = _so(envio, g.arco.id)["base"], _so(envio, g.arco.id)["contorno"][0][1]
    la = copy.deepcopy(g.e)
    la.ligacoes_metalicas.clear()
    b = _curva(la, "VC2")
    b.flecha, b.inicio, b.fim = 0.0, (0.0, sobra / 1000, 5.0), (0.0, 5.0 - sobra / 1000, 5.0)
    lido = _crua(leitura(edificio_para_tekla(la)))
    _so(lido, g.arco.id)["base"] = base
    cmd.aplicar(g.e, planejar(g.e, {**lido, "parafusos": [], "soldas": []}).diferenca)
    b = _curva(g.e, "VC2")
    # a ponta anda na reta o comprimento do arco que faltava até o eixo do pilar, que é maior que a projeção dele
    falta = R * (math.asin(2.5 / R) - math.asin((2.5 - sobra / 1000) / R))
    assert not b.flecha and b.inicio == pytest.approx((0.0, sobra / 1000 - falta, 5.0), abs=1e-4)


def test_a_curva_feita_no_tekla_que_aqui_ganhou_ligacoes_e_a_mesma():
    """De eixo a eixo lá, com as pontas cortadas aqui: mais de 10 cm de diferença em cada ponta, no mesmo círculo."""
    inteira, cortada = edificio_para_tekla(_ligada().e), edificio_para_tekla(_soldada().e)
    ident = next(p["id"] for p in cortada["pecas"] if p["nome"] == "VC2")
    feita = casar(cortada, cortada, _crua(leitura(inteira, identificada=False)))
    assert ident not in [p["id"] for p in feita["pecas"]]


@pytest.mark.parametrize("de, ate, mesmo", [(-0.35, 0.35, True), (-0.39, 0.30, True), (0.45, 0.9, False), (0.2, 0.9, False)])
def test_mesmo_lugar_no_mesmo_circulo(de, ate, mesmo):
    def tres(a, b, r=6.5):
        return [(0.0, r * math.sin(q), r * math.cos(q)) for q in (a, (a + b) / 2, b)]
    assert curvas.no_mesmo_lugar(tres(-0.4, 0.4), tres(de, ate)) is curvas.no_mesmo_lugar(tres(ate, de), tres(-0.4, 0.4)) is mesmo
    assert not curvas.no_mesmo_lugar(tres(-0.4, 0.4), tres(-0.4, 0.4, 6.7))


@pytest.mark.parametrize("perfil", [W, 'U 6" × 12,20', TR, 'L 2" × 1/4"'])
@pytest.mark.parametrize("lado", [bm.ACIMA, bm.ABAIXO])
@pytest.mark.parametrize("sobe", [0.0, 0.8])
def test_a_peca_enviada_sem_o_que_os_planos_tiram_e_a_do_3d(perfil, lado, sobe):
    """As quinas da seção correm nos círculos delas a partir da ponta enviada; o que fica dentro dos planos tem a caixa do sólido do 3D."""
    from estructo.modelo import ligacoes_modelo as lgm
    g = _ligada(lgm.ENCONTRO, lgm.ENCONTRO, perfil=perfil, curva_para=lado, fim=(0.0, 5.0, 5.0 + sobe))
    d = _so(edificio_para_tekla(g.e), g.arco.id)
    assert len(d["planos"]) == 2
    a, m, b = (np.array(q) for q in d["contorno"])
    n = np.cross(m - a, b - a)
    n /= np.linalg.norm(n)
    # o centro do círculo por três pontos: nas duas mediatrizes, no plano deles
    c = np.linalg.solve([m - a, b - a, n], [(m @ m - a @ a) / 2, (b @ b - a @ a) / 2, n @ a])
    altura = np.array(d["altura"])
    quinas = np.array(pm.contorno(pm.perfil(perfil))) @ np.array([np.cross(altura, d["tangente"]), altura]) * 1000 + a - c
    volta = np.arccos((a - c) @ (b - c) / np.linalg.norm(a - c) / np.linalg.norm(b - c))
    sinal = 1.0 if np.cross(a - c, m - c) @ n > 0 else -1.0
    t = np.linspace(0, volta, 8001)[:, None, None]
    pontos = c + quinas * np.cos(t) + sinal * np.cross(n, quinas) * np.sin(t) + np.outer(quinas @ n, n) * (1 - np.cos(t))
    dentro = np.all([(pontos - np.array(p)) @ np.array(q) <= 0 for p, q in d["planos"]], axis=0)
    assert not dentro[0].any() and not dentro[-1].any()                  # as duas tampas saem inteiras
    s, = solidos_do_elemento(g.e, g.arco.id)
    v = 1000 * np.array(s.vertices)
    assert pontos[dentro].min(0) == pytest.approx(v.min(0), abs=1.5) and pontos[dentro].max(0) == pytest.approx(v.max(0), abs=1.5)


def _na_viga(inicio, fim, perfil=W, movida=(0.2, 0.0, 0.0), **campos):
    """Um corte só, no começo (plano a 15 cm da ponta, a 20° do esquadro); a peça anda `movida` no Tekla e a mudança vem. (como era, como ficou)"""
    from estructo.modelo.ligacoes_modelo import LigacaoMetalica
    e = _obra(perfil, inicio=inicio, fim=fim, **{"funcao": "Barra", **campos})
    b = _curva(e)
    arco = bm.arco_montado(b)
    a = arco.a0 + 0.15 / arco.raio
    t, lado = np.array(arco.girar(arco.x, a)), np.array(arco.girar(arco.n, a))
    n = math.cos(math.radians(20)) * t + math.sin(math.radians(20)) * lado
    e.ligacoes_metalicas.append(LigacaoMetalica(tipo="", pecas=[], cortes=[(b.id, arco.ponto(a), arco.ponto(arco.a0), tuple(n.tolist()))]))
    antes = copy.deepcopy(b)
    envio = edificio_para_tekla(e)
    assert len(_so(envio)["planos"]) == 1
    lido = _crua(leitura(envio))
    _andou(_so(lido), *(1000 * np.array(movida)))
    plano = planejar(e, lido)
    antes.inicio, antes.fim = (tuple(p + q for p, q in zip(r, movida)) for r in (antes.inicio, antes.fim))
    cmd.aplicar(e, plano.diferenca)
    return antes, _curva(e)


@pytest.mark.parametrize("forma", ["I", "U", "L"])
@pytest.mark.parametrize("lado", bm.LADOS_DA_CURVA)
@pytest.mark.parametrize("flecha", [0.05, 0.5])
@pytest.mark.parametrize("plano", [((1.0, 2.0, 1.0), (1.0, 2.0, 6.0)), ((1.0, 2.0, 6.0), (1.0, 2.0, 1.0)), ((0.0, 0.0, 4.0), (4.0, 3.0, 4.0))])
def test_cortada_numa_ponta_e_movida_nao_vira(forma, lado, flecha, plano):
    """A prumo a corda não tem direção em planta: um ruído nas pontas não pode mudar o quadro da seção nem o lado da curva."""
    _mesmo_perfil(*_na_viga(*plano, _laminado(forma), flecha=flecha, curva_para=lado))


@pytest.mark.parametrize("vao", [2.0, 3.0, 5.0, -3.0])
@pytest.mark.parametrize("forma", ["I", "U", "L"])
def test_cortada_e_movida_ao_longo_do_eixo_nao_vira(forma, vao):
    _mesmo_perfil(*_na_viga((0.0, 0.0, 5.0), (0.0, 5.0, 5.0), _laminado(forma), movida=(0.0, vao, 0.0), flecha=0.5))


@pytest.mark.parametrize("partes", [2, 3, 4])
def test_as_partes_de_um_anel_sao_pecas_diferentes(partes):
    def parte(k, sobra=0.0):
        a, b = 2 * math.pi * k / partes + sobra, 2 * math.pi * (k + 1) / partes - sobra
        return [(3 * math.sin(q), 0.0, 3 * math.cos(q)) for q in (a, (a + b) / 2, b)]
    for i in range(partes):
        for j in range(partes):
            assert curvas.no_mesmo_lugar(parte(i), parte(j)) is (i == j), (i, j)
            assert curvas.no_mesmo_lugar(parte(i), parte(j, 0.1)[::-1]) is (i == j), (i, j)
