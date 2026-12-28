"""AS.4o: tesoura de banzo curvo (D-3736). Vão de 12 m e flecha de 1,50 m: R = (6² + 1,5²)/(2·1,5) = 12,75 m, com o centro 12,75 m abaixo do meio do arco.
As posições, os comprimentos entre nós e o momento da força do banzo no desvio da curva são contas feitas aqui."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import E, G
from estructo.aco.secoes import secao
from estructo.analitico.solver import snapshot as ss
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from estructo.modelo.elementos import LancePilar, Pilar
from tests.test_macros_metalicas_met20d import PASSO, VAO, H, Pavimento, _das, _galpao, _por, _superiores, _tesoura
from tests.test_perfil_curvo_as4c import _da, _snap

R, TUBO, ALTURA = 12.75, "TC 114,30 × 6,30", 0.5
Z0 = H + ALTURA + 1.5 - R                                       # o centro do banzo superior
APOIO = math.asin(6.0 / R)                                      # rad: do meio do vão ao apoio


def _curva(e, **valores):
    return _tesoura(e, contorno=cj.ARCO_CURVO, **{"quantidade": 1, **valores})


def _raio_de(p, z0=Z0) -> float:
    return math.hypot(p[0] - VAO / 2, p[2] - z0)


# --- geometria ----------------------------------------------------------------------------------------------------------
def test_um_banzo_so_que_passa_em_todos_os_nos():
    _p, e = _galpao()
    b = _das(e, _curva(e))
    assert len(b) == 2 + 9 + 8                                  # 8 painéis de 1,50 m: os dois banzos, 9 montantes e 8 diagonais
    s, i = b["BS1"], b["BI1"]
    assert s.inicio == pytest.approx((0.0, 0.0, 6.5)) and s.fim == pytest.approx((VAO, 0.0, 6.5)) and s.perfil == TUBO
    assert bm.arco(s).raio == pytest.approx(R) and bm.arco(s).centro == pytest.approx((6.0, 0.0, Z0))
    assert bm.desenvolvimento(s) == pytest.approx(2 * R * APOIO) and not i.flecha and s.funcao == "Banzo"
    altos = [max(x.inicio, x.fim, key=lambda q: q[2]) for k, x in b.items() if k[0] == "M"]
    assert len(altos) == 9 and all(_raio_de(q) == pytest.approx(R, abs=1e-5) for q in altos)
    diagonais = [max(x.inicio, x.fim, key=lambda q: q[2]) for k, x in b.items() if k[0] == "D"]
    assert all(_raio_de(q) == pytest.approx(R, abs=1e-5) for q in diagonais)
    assert altos[4][2] == pytest.approx(8.0)


def test_a_alma_do_banzo_curvo_fica_no_plano_da_tesoura():
    """Mesmo com «Deitada» guardada do banzo reto: a altura do perfil I curvo aponta para o centro do arco."""
    _p, e = _galpao()
    b = _das(e, _curva(e, superior_curvo="W 150 × 22,5", alma="Deitada"))["BS1"]
    _s, _u, v = bm.eixos_locais(b.inicio, b.fim, b.angulo)
    assert abs(v[2]) == pytest.approx(1.0, abs=1e-6)


def test_os_nos_sao_os_do_arco_de_banzos_retos():
    pontos = []
    for contorno in (cj.ARCO, cj.ARCO_CURVO):
        _p, e = _galpao()
        b = _das(e, _tesoura(e, contorno=contorno, quantidade=1))
        pontos.append(sorted((x.inicio, x.fim) for k, x in b.items() if k[0] in "MD"))
    assert pontos[0] == pontos[1]


def test_banzo_inferior_no_mesmo_arco():
    _p, e = _galpao()
    b = _das(e, _curva(e, inferior=cj.PARALELO))
    i = b["BI1"]
    assert (i.flecha, i.inicio, i.fim) == (pytest.approx(1.5), (0.0, 0.0, 6.0), (VAO, 0.0, 6.0)) and i.funcao == "Banzo inferior"
    baixos = [min(x.inicio, x.fim, key=lambda q: q[2]) for k, x in b.items() if k[0] == "M"]
    assert all(_raio_de(q, Z0 - ALTURA) == pytest.approx(R, abs=1e-5) for q in baixos)


@pytest.mark.parametrize("beiral", [0.8, 1.0, 3.0])
def test_o_beiral_segue_no_mesmo_circulo(beiral):
    _p, e = _galpao()
    s = _das(e, _curva(e, beiral=beiral))["BS1"]
    z = Z0 + math.sqrt(R * R - (6 + beiral) ** 2)
    assert s.inicio == pytest.approx((-beiral, 0.0, z), abs=1e-6) and s.fim == pytest.approx((VAO + beiral, 0.0, z), abs=1e-6)
    assert bm.arco(s).raio == pytest.approx(R, abs=1e-5) and not s.articulada_inicio
    assert _raio_de(bm.ponto_em(s, 2.0)) == pytest.approx(R, abs=1e-5)


@pytest.mark.parametrize("valores, motivo", [
    ({"superior_curvo": "U 150 × 60 × 3,00"}, "perfil I ou tubo"), ({"inferior_do_curvo": 'L 2" × 3/16"'}, "perfil I ou tubo"),
    ({"flecha": 7.0}, "metade"), ({"flecha": 6.0, "beiral": 1.0}, "beiral")])
def test_recusa_com_motivo(valores, motivo):
    _p, e = _galpao()
    with pytest.raises(cm.ComandoRecusado, match=motivo):
        _curva(e, **valores)
    assert not e.barras_metalicas


def test_trocar_o_telhado_e_guardar_no_arquivo():
    p, e = _galpao()
    t = _curva(e)
    ids = {k: i for k, i in t.barras.items() if k[0] in "MD"}
    lido = de_dicionario(para_dicionario(p))
    x = next(b for b in lido.edificios[0].barras_metalicas if b.flecha)
    assert x.flecha == 1.5 and x.funcao == "Banzo"
    cm.aplicar(e, cj.lancar(e, replace(t, parametros={**t.parametros, "contorno": cj.ARCO})))
    b = _das(e, e.conjuntos_metalicos[0])
    assert sum(k.startswith("BS") for k in b) == 8 and not any(x.flecha for x in b.values())            # voltam as retas, com o perfil delas
    assert b["BS1"].perfil == "U 150 × 60 × 3,00" and {k: b[k].id for k in ids} == ids


# --- o que se apoia nela -------------------------------------------------------------------------------------------------
def _coberto(**valores):
    p, e = _galpao()
    t = _tesoura(e, contorno=cj.ARCO_CURVO, **valores)
    return p, e, t, _por(e, cj.TERCAS, base=_superiores(t)), _por(e, cj.COBERTURA, base=_superiores(t))


def test_tercas_e_contraventamento_nos_nos_do_banzo_curvo():
    _p, e, _t, tercas, cobertura = _coberto()
    b = _das(e, tercas)
    assert len(b) == 9 * 3
    linhas = {(round(x.inicio[0], 6), round(x.inicio[2], 6)): x for x in b.values()}
    for k in range(9):
        x = 1.5 * k
        z = Z0 + math.sqrt(R * R - (x - 6) ** 2)
        achada = next(v for (a, c), v in linhas.items() if abs(a - x) < 1e-5 and abs(c - z) < 1e-5)
        assert bm.eixos_locais(achada.inicio, achada.fim, achada.angulo)[2] == pytest.approx(((x - 6) / R, 0.0, (z - Z0) / R), abs=1e-5)
    # 2 painéis em cada vão extremo (12,5 m de arco por 5 m), em nós da treliça
    assert all(_raio_de(q) == pytest.approx(R, abs=1e-5) for x in _das(e, cobertura).values() for q in (x.inicio, x.fim))


# --- o cálculo ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("painel, paineis", [(1.5, 8), (0.6, 20)])
def test_o_momento_no_meio_do_painel_e_a_forca_vezes_o_desvio(painel, paineis):
    """Entre dois nós só há o peso próprio: pelo equilíbrio do pedaço, o momento no meio é a média dos das pontas mais N·e, com e = R·(1 − cos(α/2)), o
    desvio do arco em relação à corda, e o peso w·L²/8. Nos dois painéis junto ao meio do vão, com 8 e com 20 painéis (menos de 5° cada um)."""
    p, e = _galpao()
    t = _tesoura(e, contorno=cj.ARCO_CURVO, painel=painel)
    _por(e, cj.TERCAS, base=_superiores(t), variavel=2.0)
    snap = _snap(p, e)
    r = ss.resolver_snapshot(snap, "Variável")                   # sem o peso, que é do outro caso
    barras = _da(snap, t.barras["2|BS1"])
    a0, a1 = 0.0, math.asin(VAO / paineis / R)
    s0, s1 = R * (APOIO + a0), R * (APOIO + a1)
    no_painel = [b for b in barras if b.origem[0].intervalo[0] > s0 - 1e-3 and b.origem[0].intervalo[1] < s1 + 1e-3]
    assert len(no_painel) % 2 == 0 and no_painel
    metade = len(no_painel) // 2
    esf = [np.asarray(r.esforcos[b.id]) for b in no_painel]
    comeco, meio, fim = esf[0][4], esf[metade][4], -esf[-1][10]                # My nas pontas das barras
    n = -np.mean([x[0] for x in esf])
    desvio = R * (1 - math.cos((a1 - a0) / 2))
    assert abs(n) > 50.0
    assert abs(meio - (comeco + fim) / 2) == pytest.approx(abs(n) * desvio, rel=0.02)


def _verificada(p, e, t, chave="2|BS1"):
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    return next(x for x in r.perfis if x.elemento_id == t.barras[chave])


@pytest.mark.parametrize("alma", ["De pé", "Deitada"])
def test_flambagem_entre_os_nos_no_plano_e_entre_o_contraventamento_fora_dele(alma):
    """No plano, o maior painel do arco: o do apoio, R·(asen(6/R) − asen(4,5/R)) = 1,647 m. Fora do plano, do apoio ao nó do contraventamento no
    meio do vão: R·asen(6/R) = 6,247 m."""
    p, e, t, *_ = _coberto(superior_curvo="W 150 × 22,5")
    if alma == "Deitada":                                        # girado à mão: a macro deixa a alma sempre de pé
        for b in e.barras_metalicas:
            b.angulo += math.pi / 2 if b.flecha else 0.0
    x = _verificada(p, e, t)
    no_plano, fora = R * (APOIO - math.asin(4.5 / R)), R * APOIO
    assert (no_plano, fora) == (pytest.approx(1.647, abs=1e-3), pytest.approx(6.247, abs=1e-3))
    assert x.flambagem == pytest.approx((no_plano, fora) if alma == "De pé" else (fora, no_plano), abs=2e-3)
    assert x.verificado, x.motivo


def test_compressao_do_tubo_pela_carga_critica_do_trecho_curvo():
    """Timoshenko e Gere, 7.9: N = B·k²·(1 − θ²/π²)²/(1 + θ²·B/(π²·C)), com L = 6,247 m e θ = L/R; e a curva de compressão da NBR 8800:2024, 5.3.3. No tubo
    redondo B = E·I e C = G·J = 2·G·I, e a parcela do giro (r0) some."""
    p, e, t, *_ = _coberto()
    x = _verificada(p, e, t)
    s, L = secao(TUBO), R * APOIO
    k, a = math.pi / L, L / R
    critica = E * s.ix * k * k * (1 - (a / math.pi) ** 2) ** 2 / (1 + a * a * E / (math.pi ** 2 * 2 * G))
    fy = 1000 * s.area * _fy(x)
    lam2 = fy / (critica * 1000)
    chi = 0.658 ** lam2 if lam2 <= 2.25 else 0.877 / lam2
    v = next(v for v in x.verificacoes if v.nome == "Compressão")
    assert v.resistente == pytest.approx(chi * fy / 1.1, rel=0.02)             # a redução das paredes tira menos de 1 % aqui
    assert v.resistente <= chi * fy / 1.1 and x.ok


def _fy(x) -> float:
    from estructo.aco.materiais import aco
    return aco(x.aco).fy


def test_o_banzo_curvo_leva_a_mesma_forca_do_de_barras_retas():
    """No meio do vão, N = M/h não depende de o banzo ser reto ou curvo entre os nós. À mão: 2 kN/m² em 5 m são 10 kN/m, M = 10 · 12²/8 = 180 kN·m e, com 2 m
    entre os banzos, N = 90 kN."""
    forcas = []
    for contorno, perfil in ((cj.ARCO, "banzo_superior"), (cj.ARCO_CURVO, "superior_curvo")):
        p, e = _galpao()
        t = _tesoura(e, contorno=contorno, **{perfil: "W 150 × 22,5"})
        _por(e, cj.TERCAS, base=_superiores(t), variavel=2.0)
        snap = _snap(p, e)
        r = ss.resolver_snapshot(snap, "Variável")
        ids = {i for k, i in t.barras.items() if k.startswith("2|BS")}
        forcas.append(max(-r.esforcos[b.id][6] if r.esforcos[b.id][0] > 0 else r.esforcos[b.id][6] for b in snap.barras if b.origem and b.origem[0].elemento_id in ids))
    assert abs(forcas[0]) == pytest.approx(abs(forcas[1]), rel=0.05)
    assert [abs(n) for n in forcas] == pytest.approx([90.0, 90.0], rel=0.05)


def test_a_flecha_do_beiral_e_a_do_vao_entre_os_pilares():
    """Com os pilares até o banzo superior, o vão da flecha é a corda entre eles (12 m) e o do beiral, duas vezes o balanço (3 m): Tabela B.1."""
    p, e, t, *_ = _coberto(beiral=3.0, apoio="Banzo superior", montante_apoio=cj.SEM_MONTANTE)
    v = ve.Verificador(p, e, pdm.portico_resolvido(p, e))
    k = next(k for k, x in enumerate(v.pecas) if x.elemento.id == t.barras["2|BS1"])
    assert len(v.pecas[k].apoios) == 2
    x = np.union1d(np.linspace(0.0, v.pecas[k].L, 201), v.pecas[k].apoios)
    pontas = np.array([bm.ponto_em(v.pecas[k].elemento, s)[0] for s in x])
    desce = np.where(pontas < 0.0, -pontas * 0.01, 0.0)           # só o beiral da esquerda desce: 3 cm na ponta, em 3 m
    from types import SimpleNamespace
    pior = ve._Pior()
    ve._flecha(v.pecas[k], {"Q": desce}, [SimpleNamespace(nome="rara", parcelas=[("Q", 1.0)])], x, 250.0, pior)
    assert (pior["Flecha"].solicitante, pior["Flecha"].resistente) == (pytest.approx(30.0, rel=1e-3), pytest.approx(6000 / 250, rel=1e-3))


@pytest.mark.parametrize("beiral", [1.8, 2.5])
def test_a_flecha_do_beiral_com_a_tesoura_apoiada_pelo_banzo_inferior(beiral):
    """No arranjo padrão o pilar não chega ao banzo superior: o beiral se mede do último montante, com o limite de 2 · beiral/250 da Tabela B.1. De 1,8 m
    passa (cerca de 13 mm em 14,4); de 2,5 m, não (cerca de 42 mm em 20)."""
    p, e, t, *_ = _coberto(beiral=beiral)
    x = _verificada(p, e, t)
    v = next(v for v in x.verificacoes if v.nome == "Flecha")
    assert v.resistente == pytest.approx(2000 * beiral / 250, rel=1e-3) and x.ok == (beiral < 2.0) == (v.solicitante <= v.resistente)


def test_a_flecha_do_banzo_curvo_com_pilar_no_meio():
    """Pilar no meio do vão até o banzo inferior curvo: cada vão vai do apoio ao pilar, com 6 m de corda em planta e limite de 6.000/250 = 24 mm. Com 40 mm
    de descida no meio de um deles, a flecha é 40 mm; o vão inteiro ou o dobro do meio vão daria 48 mm e deixaria passar."""
    from types import SimpleNamespace
    p, e = _galpao()
    base, cobertura = e.pavimentos[0], e.pavimentos[1]
    topo = Pavimento("Topo", H + 1.5, 1.5, "Topo")
    e.pavimentos.append(topo)
    for j in range(4):
        q = Pilar(nome=f"M{j}", x=VAO / 2, y=j * PASSO, nasce_pavimento_id=base.id, morre_pavimento_id=topo.id)
        q.lances = [LancePilar(cobertura.id, perfil="HP 250 × 62,0"), LancePilar(topo.id, perfil="HP 250 × 62,0")]
        e.pilares.append(q)
    t = _tesoura(e, contorno=cj.ARCO_CURVO, inferior=cj.PARALELO)
    v = ve.Verificador(p, e, pdm.portico_resolvido(p, e))
    k = next(k for k, x in enumerate(v.pecas) if x.elemento.id == t.barras["2|BI1"])
    [meio] = v.pecas[k].apoios
    x = np.union1d(np.linspace(0.0, v.pecas[k].L, 201), [meio, meio / 2])
    desce = np.where(x < meio, 0.040 * np.sin(np.pi * x / meio), 0.0)
    pior = ve._Pior()
    ve._flecha(v.pecas[k], {"Q": desce}, [SimpleNamespace(nome="rara", parcelas=[("Q", 1.0)])], x, 250.0, pior)
    assert (pior["Flecha"].solicitante, pior["Flecha"].resistente) == (pytest.approx(40.0, rel=1e-3), pytest.approx(24.0, rel=0.02))


# --- fabricação e tela ----------------------------------------------------------------------------------------------------
def _trelicas(e):
    f = fb.fabricacao(e)
    return f, [m for m in f.marcas if isinstance(m.peca, fb.Trelica)]


def test_o_banzo_curvo_na_fabricacao():
    """O comprimento e o peso são os do desenvolvimento, 2 · R · asen(6/R), e não os da corda; a tesoura de banzo curvo não tem a forma da de banzo reto."""
    _p, e = _galpao()
    t = _curva(e)
    x = _trelicas(e)[1][0].peca
    banzo = _das(e, t)["BS1"]
    assert x.comprimento_da(banzo) == pytest.approx(2 * R * APOIO) and 2 * R * APOIO > VAO + 0.45
    assert x.peso_da(banzo) == pytest.approx(16.78 * 2 * R * APOIO, rel=2e-3)                 # π (114,3 − 6,3) 6,3 · 7.850 kg/m³
    reta = replace(x, barras=[(k, replace(b, flecha=0.0)) for k, b in x.barras])
    assert reta.forma != x.forma


def test_o_banzo_curvo_nas_pranchas():
    """Na perspectiva e nas elevações o tubo chega à cota do meio do arco mais meio diâmetro; no desenho do conjunto, os vértices do banzo ficam no arco."""
    from estructo.aplicacoes import metalica_cena as mc
    from estructo.aplicacoes import metalica_desenho as md
    _p, e = _galpao()
    _curva(e)
    peca = next(q for q in mc.montar(e, fb.fabricacao(e), fb.regras(e, ())).pecas if q.elemento == fb.TRELICA)
    assert peca.caixa[1][2] == pytest.approx(1000 * (Z0 + R) + 57.15, abs=1.5)
    doc = next(d for d in md.documentos(e)[0] if (d.aplicacao or {}).get("barras_do_desenho"))
    barra = next(q for q in doc.aplicacao["barras_do_desenho"] if q["tipo"] == "Banzo")
    linha = barra["linha"]
    assert len(linha) > 8 and all(math.hypot(x - 6.0, z - (0.5 + 1.5 - R)) == pytest.approx(R, abs=1e-3) for x, z in linha)
    from estructo.desenho import ferramentas_metalica as fm
    achadas = [q["tipo"] for q in fm.pecas_no_ponto(doc, (6.75, linha[len(linha) // 2][1] - 0.02))]
    assert "Banzo" in achadas                                     # a tag acha o banzo no arco, e não na corda
    textos = " ".join(q.anotacao.texto for q in doc.objetos if q.anotacao is not None)
    assert "raio de 12750 no eixo" in textos and "desenvolvimento de 12493,9" in textos


def test_a_folha_segue_o_arco_e_nao_a_corda():
    """O nome do perfil fica junto do arco, sem o triângulo de inclinação, e as terças, nos nós a cada 1,50 m, se acham sobre ele, a até 1,50 m da corda."""
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.aplicacoes import metalica_trelica as mt
    _p, e, *_ = _coberto()
    x = _trelicas(e)[1][0].peca
    assert mt.tercas(e, [x], x, (1.0, 0.0), VAO) == pytest.approx([1500.0 * k for k in range(9)], abs=1.0)
    doc = next(d for d in md.documentos(e)[0] if (d.aplicacao or {}).get("barras_do_desenho"))
    textos = [q.anotacao for q in doc.objetos if q.anotacao is not None]
    nomes = [q.pontos[0] for q in textos if q.texto == "TC 114,30 × 6,30"]
    fora = [math.hypot(a - VAO / 2, b - (0.5 + 1.5 - R)) - R for a, b in nomes]
    assert sum(0.057 < abs(v) < 0.25 for v in fora) == 1
    assert "1000" not in [q.texto for q in textos]


def test_painel_da_tesoura_de_banzo_curvo(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.show()
    p, e = _galpao()
    janela.definir_projeto(p)
    w = janela.abrir_macro_metalica(cj.TESOURA)
    qtbot.waitExposed(w)
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Pilares P1, P2"))
    campos = w.painel.campos
    assert campos["banzo_superior"].isVisible() and not campos["superior_curvo"].isVisible()
    campos["contorno"].definir_valor(cj.ARCO_CURVO)
    w.painel._ao_mudar()
    assert campos["superior_curvo"].isVisible() and campos["flecha"].isVisible() and not campos["banzo_superior"].isVisible()
    familias = campos["superior_curvo"].campos["familia"]
    assert not any("dobrado" in familias.itemText(k) or "antoneira" in familias.itemText(k) for k in range(familias.count())) and familias.count() >= 3
    tracos = w.quadro.previa_do_traco((0.0, 0.0, H), (VAO, 0.0, H))
    no_arco = [a for a, b in tracos if _raio_de(a) == pytest.approx(R, abs=1e-5) and _raio_de(b) == pytest.approx(R, abs=1e-5)]
    assert len(no_arco) >= 4 * 8                                 # a prévia mostra a curva, e não a corda
    assert w._lancar_macro(w._nova_macro([(0.0, 0.0, H), (VAO, 0.0, H)]))
    assert sum(1 for b in e.barras_metalicas if b.flecha) == 4 and w.macro.nome == "TS1"
    assert PASSO * 3 == max(b.inicio[1] for b in e.barras_metalicas)


def test_o_banzo_em_tubo_escolhido_no_3d(qtbot):
    """O tubo circular curvo só tem arestas nas pontas: o texto dele afasta meio diâmetro do eixo, e a pintura não falha."""
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.show()
    p, e = _galpao()
    t = _curva(e)
    janela.definir_projeto(p)
    w = janela.abrir_macro_metalica(cj.TESOURA)
    qtbot.waitExposed(w)
    w.resize(1600, 950)
    w.abrir_3d()
    w.definir_selecao([t.barras["BS1"]])
    q = w.quadro_3d
    q.enquadrar()
    assert q.camera.escala > 22.0                                # com o corpo dos perfis desenhado
    q.grab()
    x = next(x for x in q.conteudo.pecas if x.peca.id == t.barras["BS1"])
    a = q._t(x.peca.em(0.5))
    assert q._saliencia(q._linhas.get(id(x)), x.peca, a, (0.0, -1.0)) == pytest.approx(0.05715 * q.camera.escala, abs=0.5)
