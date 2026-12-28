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


def test_curva_com_ligacoes_vai_inteira_com_aviso_e_volta_sem_mudar():
    """A main já envia as ligações (TK.5): as chapas e os parafusos vão, e o perfil curvo, sem os cortes, com aviso (D-3732)."""
    from estructo.modelo import ligacoes_modelo as lgm
    from tests.test_macros_de_ligacao_met28 import fazer, galpao
    g = galpao()
    arco = bm.BarraMetalica("VC2", inicio=(0.0, 0.0, 5.0), fim=(0.0, 5.0, 5.0), perfil=W, funcao="Barra", flecha=0.5)
    g.e.barras_metalicas.append(arco)
    sem = edificio_para_tekla(g.e)
    assert not any("curvos foram inteiros" in a for a in sem["avisos"])
    fazer(g, lgm.TOPO, arco, g.p1, espessura=16.0)
    envio = edificio_para_tekla(g.e)
    assert any("curvos foram inteiros" in a and "VC2" in a for a in envio["avisos"])
    antes, depois = _so(sem, arco.id), _so(envio, arco.id)
    assert antes["contorno"] == depois["contorno"] and not depois.get("cortes")
    assert any(p["tipo"] == "Chapa metálica" for p in envio["pecas"])
    presos = [i for q in envio["parafusos"] + envio["soldas"] for i in (q.get("pecas") or [q.get("principal"), q.get("secundaria")])]
    assert depois["id"] in presos
    assert planejar(g.e, _crua(leitura(envio))).linhas == [("Resultado", "nada mudou no Tekla")]
