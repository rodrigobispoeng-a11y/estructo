"""P.12e1c2 (24/12/2026, D-2833): o consolo dimensionado com a reação da viga e desenhado no processamento global.

Oráculos à mão. Viga de um vão L com carga w e momentos M0 e M1 nas pontas: V0 = wL/2 + (M1 − M0)/L; articulada, wL/2. No pórtico da
PRE.5b, a viga 20 × 60 pesa 3 kN/m; no vão de 8 m entre eixos, a reação de cálculo é 1,4 · 3 · 4 = 16,8 kN.
"""
import math

import pytest

from estructo.aplicacoes import consolos_do_modelo as cm
from estructo.aplicacoes import detalhar as dt
from estructo.aplicacoes import impossivel_dimensionar as imp
from estructo.concreto import consolo as cc
from estructo.modelo.elementos import NA_MONTAGEM
from estructo.vigas.diagramas import Apoio, Curva, DiagramasViga, Grandeza
from tests.test_apoio_viga_pre5b import com_consolos


def diagramas(m0: float, m1: float, w=10.0, vao=8.0, tipo="ELU"):
    xs = [vao * k / 80 for k in range(81)]
    v0 = w * vao / 2 + (m1 - m0) / vao
    v = [v0 - w * x for x in xs]
    m = [m0 + v0 * x - w * x * x / 2 for x in xs]
    g = {"V": Grandeza("V"), "M": Grandeza("M")}
    g["V"].curvas.append(Curva("C1", tipo, tuple(xs), tuple(v)))
    g["M"].curvas.append(Curva("C1", tipo, tuple(xs), tuple(m)))
    apoios = [Apoio("P1", "PILAR", -0.2, 0.2), Apoio("P2", "PILAR", vao - 0.2, vao + 0.2)]
    return DiagramasViga("v", "V1", vao, 0.2, 0.6, apoios, [("C1", tipo)], g)


@pytest.mark.parametrize("m0,m1,esq,dir_", (
    (0.0, 0.0, 40.0, 40.0),             # articulada: wL/2 = 40 dos dois lados
    (-80.0, 0.0, 50.0, 40.0),           # engaste à esquerda: 40 + 80/8 = 50; à direita o diagrama dá 30, e vale a articulada
    (0.0, -80.0, 40.0, 50.0)))
def test_reacao_e_a_maior_entre_o_diagrama_e_a_articulada(m0, m1, esq, dir_):
    d = diagramas(m0, m1)
    assert cm.reacao_da_peca(d, d.apoios[0], "depois") == pytest.approx(esq, abs=0.01)
    assert cm.reacao_da_peca(d, d.apoios[1], "antes") == pytest.approx(dir_, abs=0.01)


def pre_moldado_continuo(xs, comprimento, consolos, repeticoes=1, largura=0.4, ligacao=None):
    """Pilares nos `xs`, viga pré-moldada 20 x 60 contínua de 0 a `comprimento`; `consolos`: (pilar, direção em graus).
    `ligacao`: a da viga com os apoios (PRE.6a); sem ela, a do programa, com o peso próprio articulado em cada vão."""
    from estructo.modelo import consolos as cs
    from tests.test_apoio_viga_pre5b import continuar
    from tests.test_peca_pre_moldada_pre4 import portico
    p, e = portico(pontos=((0.0, 0.0), (comprimento, 0.0)), xs=xs, repeticoes=repeticoes)
    continuar(e)
    if ligacao is not None:
        e.pavimentos[1].vigas[0].capa_ligacao = ligacao
    f = cs.FamiliaConsolo("CS1", b=0.4, comprimento=0.4, h_ponta=0.2, h_misula=0.2)
    e.familias_consolo.append(f)
    for n, (i, graus) in enumerate(consolos, 1):
        e.pavimentos[1].consolos.append(cs.Consolo(f"C{n}", familia_id=f.id, hospedeiro_id=e.pilares[i].id, rebaixo=0.61,
                                                   direcao=math.radians(graus)))
    return p, e


def test_apoio_do_meio_dois_vaos_iguais():
    """Ligada na montagem com o fator 1, a viga é contínua já no peso próprio. w = 1,4 · 3 = 4,2 kN/m. A viga engastada nos três pilares por simetria não gira no do meio: V no meio fica entre a
    articulada, wL/2 = 16,8, e a do vão com o pilar de fora solto. Esse pilar leva o apoio no eixo, com o braço rígido de 0,4667 m; do lado do meio a
    peça assenta a 0,4667 m do eixo, e a carga desse trecho desce ali (D-2838): V < 5w(8 − 0,4667)/8 + 0,4667w = 21,74. O consolo não pode sair
    abaixo de 16,8. (PRE.6d: com o C40 das peças a reação passou de 20,90 a 21,01; o limite antigo, 5wL/8 = 21,0, supunha os apoios nos eixos.)"""
    p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, ((0, 0), (1, 180), (1, 0), (2, 180)), ligacao=NA_MONTAGEM)
    e.pavimentos[1].vigas[0].articulacoes = [{"s": s, "lado": lado, "flexao": 1.0} for s in (0.0, 8.0, 16.0) for lado in ("inicio", "fim")]
    c1, c2, c3, c4 = cm.calcular(p, e, {})
    assert c1.reacao == pytest.approx(16.8, rel=0.01) and c4.reacao == pytest.approx(16.8, rel=0.01)
    assert c2.reacao == pytest.approx(c3.reacao, rel=0.01) and 16.8 < c2.reacao <= 21.74


def test_apoio_do_meio_com_o_peso_proprio_articulado():
    """PRE.6a: só com o peso próprio, cada vão é biapoiado, e os quatro consolos recebem wL/2 = 16,8 kN."""
    p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, ((0, 0), (1, 180), (1, 0), (2, 180)))
    assert [x.reacao for x in cm.calcular(p, e, {})] == [pytest.approx(16.8, rel=0.01)] * 4


def test_vaos_desiguais_nenhum_consolo_abaixo_da_articulada():
    p, e = pre_moldado_continuo((0.0, 4.0, 12.0, 15.0), 15.0, ((0, 0), (1, 180), (1, 0), (2, 180), (2, 0), (3, 180)))
    r = cm.calcular(p, e, {})
    for x, vao in zip(r, (4.0, 4.0, 8.0, 8.0, 3.0, 3.0)):
        assert not x.aviso and x.reacao >= 4.2 * vao / 2 * 0.99
    # equilíbrio de cada vão: as duas reações do diagrama somam wL, então a maior delas não passa de wL + ΔM/L
    assert r[1].reacao < 4.2 * 4.0 and r[2].reacao < 4.2 * 8.0


def test_balanco():
    """Balanço de 2 m, que pede a ligação já na montagem: estático, V = 4,2 · 2 = 8,4 kN no eixo; no vão de 8 m com os dois lados iguais, 16,8."""
    p, e = pre_moldado_continuo((2.0, 10.0), 12.0, ((0, 180), (0, 0), (1, 180), (1, 0)), ligacao=NA_MONTAGEM)
    assert [x.reacao for x in cm.calcular(p, e, {})] == [pytest.approx(v, rel=0.01) for v in (8.4, 16.8, 16.8, 8.4)]


@pytest.mark.parametrize("x", (7.7, 7.5, 7.0))
def test_carga_concentrada_junto_do_pilar_dos_dois_lados(x):
    """100 kN permanentes (140 de cálculo) em x e, na viga espelhada, em 16 − x: articulada de eixo a eixo, R = 16,8 + 140·x/8 no
    apoio do meio, do lado carregado. A leitura não pode ficar abaixo dela nem depender do lado. PRE.6b (D-2837): a peça assenta a
    e = 0,20 + 0,6667 · 0,40 = 0,4667 m de cada eixo, vão 8 − 2e; por momentos no apoio do meio, a carga dá ao de fora
    140 · (8 − e − x)/(8 − 2e), negativa com a carga além do ponto de apoio, e o resto ao do meio."""
    from estructo.modelo import elementos as el
    consolos = ((0, 0), (1, 180), (1, 0), (2, 180))
    lidas = []
    for s in (x, 16.0 - x):
        p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, consolos)
        e.pavimentos[1].cargas_pontuais.append(el.CargaPontual(pontos=[(s, 0.0)], permanente=[0.0, 0.0, 100.0, 0.0, 0.0]))
        lidas.append([c.reacao for c in cm.calcular(p, e, {})])
    antes, depois = lidas
    assert antes == pytest.approx(depois[::-1], rel=1e-3)
    assert 16.8 + 140.0 * x / 8.0 <= antes[1] < 16.8 * 1.25 + 140.0
    e = 0.20 + 0.6667 * 0.40
    de_fora = 140.0 * (8.0 - e - x) / (8.0 - 2 * e)
    assert antes[0] == pytest.approx(16.8 + de_fora, rel=1e-3) and antes[1] == pytest.approx(16.8 + 140.0 - de_fora, rel=1e-3)


def test_salto_espalhado_dentro_do_pilar_nao_entra():
    """w = 10, dois vãos de 8 m, 5wL/8 = 50 dos dois lados do meio, com o salto entre 7,9 e 8,1 (estações dentro do pilar)."""
    from estructo.vigas.diagramas import Apoio as A
    xs = [0.1 * k for k in range(161)]
    v = [30.0 - 10.0 * x if x < 7.95 else 0.0 if x < 8.05 else 50.0 - 10.0 * (x - 8.0) for x in xs]
    m = [30.0 * x - 5.0 * x * x if x <= 8.0 else 30.0 * (16.0 - x) - 5.0 * (16.0 - x) ** 2 for x in xs]
    g = {"V": Grandeza("V"), "M": Grandeza("M")}
    g["V"].curvas.append(Curva("C1", "ELU", tuple(xs), tuple(v)))
    g["M"].curvas.append(Curva("C1", "ELU", tuple(xs), tuple(m)))
    apoios = [A("P1", "PILAR", -0.2, 0.2), A("P2", "PILAR", 7.8, 8.2), A("P3", "PILAR", 15.8, 16.2)]
    d = DiagramasViga("v", "V1", 16.0, 0.2, 0.6, apoios, [("C1", "ELU")], g)
    assert cm.reacao_da_peca(d, apoios[1], "antes") == pytest.approx(50.0) == cm.reacao_da_peca(d, apoios[1], "depois")
    assert cm.reacao_da_peca(d, apoios[0], "depois") == pytest.approx(40.0)          # diagrama 30, articulada 40


def test_aco_do_consolo_no_consumo_e_repeticoes_uma_vez_so():
    from estructo import consumo
    from estructo.modelo.comandos import Historico
    p, e, _v = com_consolos()
    e.pavimentos[1].repeticoes = 3
    r = dt.detalhar(p, e, ("consolos",))
    Historico(p).executar(r.diferenca)
    doc = next(d for d in e.documentos if d.tipo == "armadura_consolo")
    assert doc.multiplicador == 2
    # à mão: Σ n · C · πφ²/4 · 7850 de um consolo, com 7,5 % de perdas; dois consolos, três pavimentos
    um = 1.075 * sum(n * c / 100 * math.pi * (phi / 1000) ** 2 / 4 * 7850 for _a, phi, n, c in doc.aplicacao["aco"])
    total = consumo.consumo_do_edificio(e)
    assert total.aco_por_grupo["Pilares"] == pytest.approx(6 * um, rel=0.01) and not total.detalhes_fora
    # por peça, o concreto e o aço do consolo na mesma linha: 0,4 · 0,4 · (0,2 + 0,4)/2 = 0,048 m³ por pavimento
    c1, = [x for x in consumo.consumo_por_elemento(e) if x.nome == "C1"]
    assert (c1.concreto, c1.aco, c1.pavimento) == (pytest.approx(3 * 0.048), pytest.approx(3 * um, rel=0.01), e.pavimentos[1].nome)


@pytest.mark.parametrize("alvo", (0, 1))
def test_mudar_qualquer_consolo_do_grupo_desatualiza_a_folha(alvo):
    from estructo.desenho import gerar_folhas as gf
    from estructo.modelo import comandos as cmd
    p, e, _v = com_consolos()
    h = cmd.Historico(p)
    h.executar(dt.detalhar(p, e, ("consolos",)).diferenca)
    r = gf.gerar(e, (gf.PRE_MOLDADOS,), None, p.criterios_pranchas)
    e.folhas.extend(r.novas)
    cmd.aplicar(e, r.diferenca)
    folha, = e.folhas
    assert not folha.desatualizada
    h.executar(cmd.alterar(e, e.pavimentos[1].consolos[alvo].id, rebaixo=0.8))
    assert e.folhas[0].desatualizada


def test_so_as_combinacoes_do_elu():
    d = diagramas(0.0, 0.0, tipo="ELS-RARA")
    assert cm.reacao_da_peca(d, d.apoios[0], "depois") == 0.0


def test_consolo_com_a_reacao_da_viga():
    p, e, _v = com_consolos()
    a, b = cm.calcular(p, e, {})
    assert (a.vigas, b.vigas) == (("V1",), ("V1",)) and not (a.aviso or a.motivo or b.aviso or b.motivo)
    assert a.reacao == pytest.approx(16.8, rel=0.01) and b.reacao == pytest.approx(16.8, rel=0.01)
    d = a.dados
    # pilar de 40; carga a (2 + 40)/2 = 21 cm da face; Vd = γn · 16,8
    assert (d.pilar, d.a, d.b, d.h, d.gama_n) == (0.40, 0.21, 0.40, 0.40, 1.2)
    assert a.resultado.vd == pytest.approx(1.2 * 16.8, rel=0.01) and a.resultado.hd == pytest.approx(0.165 * 1.2 * 16.8, rel=0.01)


def test_carga_maior_pede_a_armadura_da_calculadora(monkeypatch):
    """Reação de 280 kN de cálculo: Fk = 200 kN, a mesma resposta da calculadora com os mesmos dados e o cobrimento medido até o estribo (D-3700)."""
    monkeypatch.setattr(cm, "reacao_na_barra_rigida", lambda *_: 280.0)
    p, e, _v = com_consolos()
    a, _b = cm.calcular(p, e, {})
    direto = cc.calcular(cc.DadosConsolo("C1", 0.4, 0.4, 0.2, 0.2, 0.21, 0.4, a.dados.cobrimento, a.dados.fck, fg=200.0, fq=0.0, hq=0.0,
                                         almofada=None, cobrimento_no_estribo=True))
    assert a.resultado.descricao == direto.descricao and a.resultado.as_tir == pytest.approx(direto.as_tir)
    assert a.resultado.as_tir > a.resultado.as_min


def test_desenho_igual_sai_uma_vez_e_o_global_o_pede():
    from estructo import execucao_global as eg
    p, e, _v = com_consolos()
    docs, avisos = dt.gerar(p, e, ("consolos",))
    doc, = docs
    assert (doc.nome, doc.multiplicador, doc.tipo, doc.pasta) == ("C1=C2", 2, "armadura_consolo", "pre_moldados") and not avisos
    assert doc.pavimento_id == e.pavimentos[1].id
    from estructo.aplicacoes import consolo_desenho as cd
    r = cm.calcular(p, e, {})[0].resultado
    totais = [str(2 * i.n * i.comprimento) for i in cd.itens(r)]           # a tabela soma os dois consolos
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]
    assert "C1=C2 (x2)" in textos and set(totais) <= set(textos)
    assert "consolos" in eg.tipos_a_detalhar(("vigas",))


def test_consolo_que_nao_atende_sai_com_a_tarja(monkeypatch):
    monkeypatch.setattr(cm, "reacao_na_barra_rigida", lambda *_: 5000.0)
    p, e, _v = com_consolos()
    docs, avisos = dt.gerar(p, e, ("consolos",))
    assert len(docs) == 1 and imp.eh_impossivel(docs[0]) and docs[0].tipo == "armadura_consolo"
    assert len(avisos) == 2 and all("impossível dimensionar" in a for a in avisos)


def test_consolo_sem_viga_e_consolo_na_viga_ficam_com_aviso():
    p, e, v = com_consolos()
    e.pavimentos[1].consolos[0].direcao += 1.5707963267948966
    e.pavimentos[1].consolos[1].hospedeiro_id = v.id
    docs, avisos = dt.gerar(p, e, ("consolos",))
    assert not docs and len(avisos) == 2 and all("nenhuma viga" in a for a in avisos)


def test_edificio_sem_consolo_nao_calcula_nada(monkeypatch):
    from tests.test_apoio_viga_pre5a import vao
    from estructo.aplicacoes import vigas_do_modelo as vm
    monkeypatch.setattr(vm, "_dimensionadas", lambda *_a, **_k: pytest.fail("não devia processar"))
    p, e, _v = vao()
    assert dt.gerar(p, e, ("consolos",)) == ([], [])


def test_detalhar_troca_o_desenho_e_vai_para_a_folha_de_pre_moldados():
    from estructo.desenho import gerar_folhas as gf
    from estructo.modelo.comandos import Historico
    p, e, _v = com_consolos()
    h = Historico(p)
    h.executar(dt.detalhar(p, e, ("consolos",)).diferenca)
    assert [d.nome for d in e.documentos] == ["C1=C2"]
    assert dt.detalhar(p, e, ("consolos",)).iguais == ["C1=C2"]
    r = gf.gerar(e, (gf.PRE_MOLDADOS,), None, p.criterios_pranchas)
    assert len(r.novas) == 1 and not r.nao_couberam
