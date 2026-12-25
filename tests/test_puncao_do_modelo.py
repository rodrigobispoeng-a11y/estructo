"""Fatia 1 de punção (P.6d1, 22/11/2026): pilar sob laje lisa maciça, das reações da grelha ao motor do CalcPunc.

O motor (contornos, tensões, armadura, detalhamento) tem os oráculos do próprio app em tests/calcpunc. Aqui só a
tradução, com oráculos sem o código do Estructo:

1. Equilíbrio: a soma das reações de todos os pilares numa combinação só com o peso próprio (fator 1,0) é o peso da
   laje, 25 kN/m³ · h · área (NBR 6120:2019, Tabela 1, concreto armado), sem a área sobre os pilares (a grelha não
   tem barra ali; essa carga vai direto ao pilar), com 0,1 % de tolerância numérica.
2. Simetria: laje quadrada com os pilares em grade 3 × 3 e a malha simétrica (origem 0, passo 0,5 m): o pilar central
   não tem momento desbalanceado; os pilares de borda opostos têm a mesma força e momentos de sinais contrários.
3. Sinal na borda (19.5.2.3): a reação da laje no pilar de borda se concentra do lado da laje (o momento de engaste da
   laje no pilar puxa a resultante para dentro), então a excentricidade vai para dentro da laje: positiva na
   convenção do CalcPunc, nos dois lados.
4. Contorno C′ do pilar interno, à mão pela NBR 6118:2023, 19.5.2.2 (c1 = 40, c2 = 30 cm, contorno a 2d):
   u = 2·(c1 + c2) + 4·π·d; Wp = c1²/2 + c1·c2 + 4·c2·d + 16·d² + 2·π·d·c1;
   τSd = FSd/(u·d) + K·MSd/(Wp·d), K da Tabela 19.2 (c1/c2 = 1,33: K = 0,60 + 0,10·0,33 = 0,633).
   d = (dx + dy)/2 (19.5.2.1), dx = h − c − φt − φ/2 e dy = dx − φ (estribo entre a face e as barras, 7.4.7.5).
   τRd1 = 0,13·(1 + √(20/d))·(100·ρ·fck)^(1/3) (19.5.3.2, σcp = 0), ρ = ρmín da Tabela 17.3.
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.lajes.processamento import cobrimento_da_laje
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.puncao import do_modelo as dm
from estructo.vigas import processamento as vp
from estructo.vigas.parametros import rho_min_tabela

from test_grelha_pavimento import _pilar

# oráculos escritos com a altura útil da camada real (antes da D-3020)
pytestmark = pytest.mark.usefixtures("puncao_altura_util_camadas")

H = 0.20
X0, X1, Y0, Y1 = -0.20, 12.20, -0.15, 12.15        # laje faceada com os pilares 40 × 30 das bordas


def caso(carga=None, viga_no_centro=False):
    ed = Edificio("Laje lisa", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                         Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed])
    proj.criterios.append(Criterio("grelha_espacamento_macica", 0.5, "edifício", ed.id))
    # L.7c2 (D-495): os oráculos deste arquivo usam a taxa mínima da Tabela 17.3 e o colapso «a conferir» (D-490);
    # com a laje lisa sem viga de contorno armada (L.10n7b), o padrão passaria a contar as barras reais. O oráculo não
    # muda: o projeto fixa «Não» (a contagem pelas barras tem oráculo próprio em test_puncao_lisa_macica_l7c2).
    proj.criterios.append(Criterio("puncao_rho_pelas_barras", False, "edifício", ed.id))
    fund, tipo = ed.pavimentos
    for i, (x, y) in enumerate([(a, b) for b in (0.0, 6.0, 12.0) for a in (0.0, 6.0, 12.0)], start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund, b=0.40, h=0.30)
    laje = el.Laje("L1", contorno=[(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)], espessura=H)
    if carga:
        laje.cargas.append(el.CargaAplicada(valor=carga, descricao="revestimento e uso"))
    tipo.lajes.append(laje)
    if viga_no_centro:
        tipo.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(3.0, 6.0), (9.0, 6.0)]))
    return proj, ed, tipo


def so_peso_proprio(proj, ed, tipo):
    proc = vp.resolver_grelha(proj, ed, tipo.id)
    proc.combinacoes = [cm.CombinacaoAnalise("PP", cb.ELU, (("PP", 1.0),), "teste")]
    return proc


@pytest.fixture(scope="module")
def pp():
    proj, ed, tipo = caso()
    proc = so_peso_proprio(proj, ed, tipo)
    res, avisos = dm.processar_pavimento(proj, ed, tipo.id, proc)
    return proj, ed, tipo, {r.nome: r for r in res}, avisos


def test_equilibrio_soma_das_reacoes_e_o_peso_da_laje(pp):
    _proj, _ed, _tipo, res, avisos = pp
    assert not avisos and len(res) == 9
    # a grelha não tem barra sobre os pilares: o peso da laje sobre eles vai direto ao pilar e não puncionaria
    peso = 25.0 * H * ((X1 - X0) * (Y1 - Y0) - 9 * 0.40 * 0.30)
    assert sum(r.esforcos[0].f for r in res.values()) == pytest.approx(peso, rel=0.001)


def test_posicao_pelo_contorno_da_laje(pp):
    res = pp[3]
    assert {n: r.posicao for n, r in res.items()} == {
        "P1": "canto_inf_esq", "P2": "borda_inferior", "P3": "canto_inf_dir",
        "P4": "borda_esquerda", "P5": "interno", "P6": "borda_direita",
        "P7": "canto_sup_esq", "P8": "borda_superior", "P9": "canto_sup_dir"}


def test_simetria_pilar_central_sem_momento_e_bordas_opostas(pp):
    res = pp[3]
    p5, p4, p6 = res["P5"].esforcos[0], res["P4"].esforcos[0], res["P6"].esforcos[0]
    assert abs(p5.m_dir_x) < 1e-3 * p5.f and abs(p5.m_dir_y) < 1e-3 * p5.f
    assert p4.f == pytest.approx(p6.f, rel=1e-6)
    assert p4.m_dir_x == pytest.approx(-p6.m_dir_x, rel=1e-6)


def test_sinal_na_borda_resultante_para_dentro_da_laje(puncao_laje_borda_na_face_d490):
    proj, ed, tipo = caso()
    res = {r.nome: r for r in dm.processar_pavimento(proj, ed, tipo.id, so_peso_proprio(proj, ed, tipo))[0]}
    assert res["P4"].esforcos[0].m_dir_x > 0.0 and res["P6"].esforcos[0].m_dir_x < 0.0   # sistema global
    for nome, eixo in (("P4", "myk"), ("P6", "myk"), ("P2", "mxk"), ("P8", "mxk")):
        assert getattr(res[nome].entrada.carregamentos[0], eixo) > 0.0, nome                 # convenção do CalcPunc


def test_contorno_aberto_perto_do_bordo_por_padrao(pp):
    """D-2736: o padrão passa o contorno da laje ao motor, com os momentos no sinal global; o pilar interno fica com o contorno fechado."""
    res = pp[3]
    assert all(r.entrada.contorno_laje is not None for r in res.values())
    assert res["P4"].entrada.carregamentos[0].myk * res["P6"].entrada.carregamentos[0].myk < 0.0
    c1 = {n: r.resultado.c1 for n, r in res.items()}
    fechado = 2.0 * (40.0 + 30.0) + 4.0 * math.pi * res["P5"].resultado.d
    assert c1["P5"].u == pytest.approx(fechado) and c1["P1"].u < c1["P4"].u < 0.8 * fechado


def test_vazio_entre_quatro_lajes_junto_do_pilar_interno():
    """D-2736: o vazio cercado por lajes vizinhas, encostado no P5, abre o contorno: C perde a face e C′ passa de fechado a aberto."""
    from dataclasses import replace
    proj, ed, tipo = caso(carga=5.0)
    laje, = tipo.lajes
    x0, y0, x1, y1 = X0, Y0, X1, Y1
    vazio = (6.2, 5.0, 8.5, 7.0)
    partes = ((x0, y0, vazio[0], y1), (vazio[2], y0, x1, y1), (vazio[0], y0, vazio[2], vazio[1]), (vazio[0], vazio[3], vazio[2], y1))
    tipo.lajes[:] = [replace(laje, id=f"q{k}", nome=f"L{k + 1}", contorno=[(a, b), (c, b), (c, d), (a, d)]) for k, (a, b, c, d) in enumerate(partes)]
    poli, _ = dm.secao_do_pilar(ed, tipo, next(p for p in ed.pilares if p.nome == "P5"))
    alvo = dm.laje_do_pilar(tipo, poli)
    contorno, vazios = dm.contorno_da_laje(tipo, alvo, (6.0, 6.0))
    assert len(contorno) == 4 and len(vazios) == 1
    assert dm._caixa(vazios[0]) == pytest.approx((20.0, 250.0, -100.0, 100.0), abs=0.2)
    furo, = dm.furos_dos_vazios(vazios, 40.0, 30.0, 17.0)
    assert (furo.xc, furo.largura) == pytest.approx((135.0, 230.0), abs=0.2)


def test_conversao_kn_tf_e_gama_f_unitario(pp):
    r = pp[3]["P5"]
    car, esf = r.entrada.carregamentos[0], r.esforcos[0]
    assert car.fk * 10.0 == pytest.approx(esf.f) and r.entrada.criterios.gama_f == 1.0
    assert car.myk * 10.0 == pytest.approx(esf.m_dir_x) and car.mxk * 10.0 == pytest.approx(esf.m_dir_y)
    assert (r.entrada.pilar.b, r.entrada.pilar.h) == (40.0, 30.0)


def test_contorno_c1_do_pilar_interno_a_mao(pp):
    _proj, ed, _tipo, res, _av = pp
    r = res["P5"]
    c = cobrimento_da_laje(ed) * 100.0
    dx = H * 100.0 - c - 0.8 - 1.0 / 2.0
    dy = dx - 1.0
    d = (dx + dy) / 2.0
    assert r.resultado.d == pytest.approx(d)
    c1, c2 = 40.0, 30.0
    u = 2.0 * (c1 + c2) + 4.0 * math.pi * d
    wp = c1 ** 2 / 2.0 + c1 * c2 + 4.0 * c2 * d + 16.0 * d ** 2 + 2.0 * math.pi * d * c1
    k = 0.60 + 0.10 * (c1 / c2 - 1.0)
    esf = r.esforcos[0]
    f = esf.f
    # MPa = 10 · kN/cm²; o momento na direção y é ≈ 0 por simetria (oráculo 2) e o da direção x também, mas entra
    tau = 10.0 * (f / (u * d) + k * abs(esf.m_dir_x) * 100.0 / (wp * d))
    assert r.resultado.c1.u == pytest.approx(u, rel=1e-6)
    assert r.resultado.c1.tau_sd == pytest.approx(tau, rel=0.01)
    fck = float(ed.fck)
    rho = rho_min_tabela(fck)
    trd1 = 0.13 * min(2.0, 1.0 + math.sqrt(20.0 / d)) * (100.0 * rho * fck) ** (1.0 / 3.0)
    assert r.resultado.tau_rd1 == pytest.approx(trd1, rel=1e-6)


def test_laje_com_viga_no_pilar_fica_fora():
    proj, ed, tipo = caso(viga_no_centro=True)
    pav = tipo
    nomes = [p.nome for p in dm.pilares_candidatos(ed, pav)]
    assert "P5" not in nomes and len(nomes) == 8


def test_pilar_interno_com_carga_gera_armadura_e_detalhe():
    proj, ed, tipo = caso(carga=8.0)
    res, _avisos = dm.processar_pavimento(proj, ed, tipo.id)
    p5 = next(r for r in res if r.nome == "P5")
    assert p5.resultado.precisa_armadura and p5.detalhamento is not None
    assert p5.ok
    assert any("colapso progressivo" in a for a in p5.avisos)
    rotulos = [p.rotulo for p in p5.detalhamento.posicoes]
    assert any("porta-estribo" in r for r in rotulos) and rotulos[0].split()[1] == "N1"


def test_duas_lajes_no_pilar_usa_a_menor_espessura():
    """D-490, revisão (fatia 2): quando duas lajes maciças de espessuras diferentes chegam ao pilar, a punção usa a
    menor h (menor d, τSd maior: conservador), não a primeira pelo nome. Oráculo à mão: pilar 40 × 30 em (6; 6),
    L1 (h = 20 cm) à esquerda de x = 6 e L2 (h = 16 cm) à direita; os dois contornos tocam o pilar, logo a laje
    escolhida é L2 (0,16 < 0,20), qualquer que seja a ordem dos nomes."""
    pav = Pavimento("Tipo", 3.0, 3.0, "Tipo")
    grossa = el.Laje("L1", contorno=[(0.0, 0.0), (6.0, 0.0), (6.0, 12.0), (0.0, 12.0)], espessura=0.20)
    fina = el.Laje("L2", contorno=[(6.0, 0.0), (12.0, 0.0), (12.0, 12.0), (6.0, 12.0)], espessura=0.16)
    pav.lajes += [grossa, fina]
    poli = [(5.8, 5.85), (6.2, 5.85), (6.2, 6.15), (5.8, 6.15)]
    assert dm.laje_do_pilar(pav, poli) is fina
    pav.lajes.reverse()
    assert dm.laje_do_pilar(pav, poli) is fina
    # uma laje só: a de sempre
    assert dm.laje_do_pilar(Pavimento("T", 3.0, 3.0, "Tipo", lajes=[grossa]), poli) is grossa


# --- P.6d4: pilar com viga (regra D43/D54/D55 do CalcPunc, aprovada pelo Eng. Rodrigo em 18/10/2026) ---------------
# Oráculo: a tabela de `importacao_tqs/montagem.tratamento_vigas` do CalcPunc 1.0.1 aplicada à mão ao P5 (40 × 30,
# b em x, h em y, C1/C2 = 1,33 ≥ 1,2):
# - viga em x passando pelo pilar: chega às faces esquerda e direita (comprimento h = 30 < b = 40, face CURTA) →
#   armar só em y (D55); as faces com viga viram borda livre uma a uma enquanto couberem no seletor 3 × 3 (D43):
#   entra a esquerda (primeira em LADOS), a direita não cabe (oposta) e fica com aviso;
# - viga em y passando pelo pilar: chega às faces inferior e superior (b = 40 > h = 30, face LONGA) → vigas
#   desconsideradas, armadura normal, posição só pelas bordas da laje (interno);
# - vigas nas duas direções: sem armadura de punção (D54), verificação só informativa, não reprova.
# Fk = reação total do pilar na grelha (viga + laje), como no CalcPunc (D47, conservador).

def _com_vigas(*vigas, carga=8.0):
    proj, ed, tipo = caso(carga=carga)
    for nome, pts in vigas:
        tipo.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    p5 = next(p for p in ed.pilares if p.nome == "P5")
    p5.puncao_obrigatoria = True
    res, avisos = dm.processar_pavimento(proj, ed, tipo.id)
    return next(r for r in res if r.nome == "P5"), avisos


VIGA_X = ("V1", [(3.0, 6.0), (9.0, 6.0)])
VIGA_Y = ("V2", [(6.0, 3.0), (6.0, 9.0)])


def test_faces_com_viga_pela_direcao_do_eixo():
    poli = [(5.8, 5.85), (6.2, 5.85), (6.2, 6.15), (5.8, 6.15)]
    pav = Pavimento("T", 3.0, 3.0, "Tipo")
    pav.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(6.0, 6.0), (9.0, 6.0)]))     # nasce no pilar, vai à direita
    assert dm.faces_com_viga(pav, poli, (6.0, 6.0)) == frozenset({"direita"})
    pav.vigas.append(el.Viga("V2", b=0.20, h=0.50, pontos=[(6.0, 3.0), (6.0, 6.0)]))     # chega por baixo
    assert dm.faces_com_viga(pav, poli, (6.0, 6.0)) == frozenset({"direita", "inferior"})


def test_viga_em_x_na_face_curta_arma_so_em_y():
    p5, _ = _com_vigas(VIGA_X)
    e = p5.entrada
    assert e.direcao_armadura == "y" and e.faces_viga == frozenset({"esquerda", "direita"})
    assert p5.posicao == "borda_esquerda" and not e.sem_puncao
    assert any("direita" in a and "não cabe" in a for a in p5.avisos)
    # D55 no motor: o trecho reto de C′ em frente à face com viga que não virou borda livre (a direita) sai
    assert any("face com viga (direita) saiu do contorno" in n for n in p5.resultado.notas)


def test_viga_em_y_na_face_longa_e_desconsiderada():
    p5, _ = _com_vigas(VIGA_Y)
    e = p5.entrada
    assert e.direcao_armadura == "xy" and e.faces_viga == frozenset() and p5.posicao == "interno"
    assert any("face longa" in a for a in p5.avisos)


def test_vigas_nas_duas_direcoes_sem_armadura_de_puncao():
    p5, _ = _com_vigas(VIGA_X, VIGA_Y)
    assert p5.entrada.sem_puncao and p5.resultado.nao_armado and p5.ok


def test_fsd_desconta_o_cortante_das_vigas_no_no_do_pilar():
    """D-491 item 5 (recomendação adotada): FSd da laje = reação do pilar − força vertical que as barras de viga
    entregam aos nós do pilar. Oráculo pelo equilíbrio do nó (Σ Fz = 0), com o cortante das pontas da viga lido por
    outro caminho, `combinacoes.esforcos_na_estacao` (Vz na ponta, eixos locais com z vertical), e a reação total
    pela soma direta das reações."""
    from estructo.analitico import combinacoes as cmb
    proj, ed, tipo = caso(carga=2.0)
    # a barra da viga chega ao nó do pilar (sem o trecho rígido da K.3d5k, que tem o próprio teste abaixo)
    proj.criterios.append(Criterio("grelha_trecho_rigido_vigas", 0.0, "edifício", ed.id))
    tipo.vigas.append(el.Viga(*VIGA_X[:1], b=0.20, h=0.50, pontos=VIGA_X[1]))
    p5 = next(p for p in ed.pilares if p.nome == "P5")
    p5.puncao_obrigatoria = True
    proc = so_peso_proprio(proj, ed, tipo)
    snap = proc.snapshot
    nos = set(dm.nos_do_pilar(snap, p5.id))
    viga = tipo.vigas[0]
    r_total = sum(proc.resultados["PP"].reacoes[n][2] for n in nos)
    v_vigas = 0.0
    for b in snap.barras:
        if b.tipo != "grelha_viga" or not any(o.elemento_id == viga.id for o in b.origem):
            continue
        for ponta, no in (("i", b.no_i), ("j", b.no_j)):
            if no not in nos:
                continue
            ests = cmb.estacoes(snap, b.id)
            est = ests[0] if ponta == "i" else ests[-1]
            n_, vy, vz, *_ = cmb.esforcos_na_estacao(snap, proc.resultados["PP"], est)
            ez = proc.resultados["PP"].eixos[b.id]
            # S(0) = −Fi (força do nó na barra em i); S(L) = Fj; a barra entrega ao nó o oposto da força do nó nela
            s = (n_, vy, vz)
            f_no_na_barra = [-c for c in s] if ponta == "i" else list(s)
            v_vigas += sum(f_no_na_barra[k] * ez[k][2] for k in range(3))
    assert v_vigas > 0.0 and r_total > v_vigas
    esf = dm.esforcos_do_pilar(proc, p5.id, (6.0, 6.0), vigas={viga.id})
    assert esf[0].f == pytest.approx(r_total - v_vigas, rel=1e-6)
    sem = dm.esforcos_do_pilar(proc, p5.id, (6.0, 6.0))
    assert sem[0].f == pytest.approx(r_total, rel=1e-9)


# --- P.6d3: punção aberta pelo pilar no editor de armaduras de lajes ----------------------------------------------------
def test_pilar_no_ponto_pela_secao_da_planta(pp):
    _proj, ed, tipo, _res, _ = pp
    assert dm.pilar_no_ponto(ed, tipo, (6.05, 5.95)).nome == "P5"        # dentro do 40 × 30 em (6; 6)
    assert dm.pilar_no_ponto(ed, tipo, (6.30, 6.0)) is None              # 10 cm além da face direita (x = 6,20)
    assert dm.pilar_no_ponto(ed, tipo, (6.0, 6.0), tolerancia=0.0).nome == "P5"


def test_resumo_da_puncao_para_a_janela(pp):
    """As linhas do resumo repetem os números do resultado (τSd ≤ τRd em C e C′, armadura) sem recalcular."""
    _proj, _ed, _tipo, res, _ = pp
    p5 = res["P5"]
    linhas = dict(dm.resumo(p5))
    r = p5.resultado
    assert linhas["Posição"] == "Pilar interno"
    assert linhas["Contorno C"] == f"τSd = {r.c.tau_sd:.2f} MPa ≤ τRd2 = {r.tau_rd2:.2f} MPa".replace(".", ",")
    assert linhas["Contorno C′"].startswith(f"τSd = {r.c1.tau_sd:.2f}".replace(".", ","))
    assert linhas["Situação"] in ("Atende", "Não atende")
    assert "Armadura" in linhas


def test_editor_de_lajes_abre_a_puncao_pelo_pilar(qtbot):
    """P.6d3: no editor de armaduras de lajes, «Punção no pilar» + clique no P5 abre a janela com o resumo; clique fora
    de pilar só avisa."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import documento as dc
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    proj, ed, tipo = caso(carga=8.0)
    doc = dc.DocumentoDesenho(tipo="armadura_laje", nome="Tipo - Armadura positiva", objetos=[],
                              niveis=[dc.NivelDesenho(n, t) for n, t in ld.NIVEIS])
    doc.aplicacao = {"tipo": "laje", "lajes": [la.id for la in tipo.lajes], "face": "inferior"}
    j = JanelaDocumentoProjeto(doc, projeto=proj, edificio=ed)
    qtbot.addWidget(j)
    assert "editor.puncao_pilar" in j.ribbon.botoes
    j.ferramenta_puncao()
    assert j._clique_faixa((3.0, 3.0), False)                # meio da laje: sem pilar
    assert "nenhum pilar" in j.mensagem.text()
    j.ferramenta_puncao()
    assert j._clique_faixa((6.0, 6.0), False)
    dlg = j._dialogo_puncao
    assert dlg.puncao.nome == "P5" and dict(dlg.linhas)["Posição"] == "Pilar interno"
    assert dict(dlg.linhas)["FSd (maior combinação)"].endswith(" tf")
    j.ferramenta_puncao()
    assert j._clique_faixa((0.0, 0.0), False)                # P1 de canto também abre
    assert j._dialogo_puncao.puncao.nome == "P1"


# --- pilar em L (D29 do CalcPunc) --------------------------------------------------------------------------------------
@pytest.mark.parametrize("orient,local", [
    # reentrância a nordeste: abas à esquerda (tx em x) e embaixo (ty em y)
    ("NE", [(0, 0), (60, 0), (60, 20), (20, 20), (20, 60), (0, 60)]),
    # reentrância a sudeste: aba vertical à esquerda, aba horizontal em cima
    ("SE", [(0, 0), (20, 0), (20, 40), (60, 40), (60, 60), (0, 60)]),
    # reentrância a noroeste: aba vertical à direita, horizontal embaixo
    ("NO", [(0, 0), (60, 0), (60, 60), (40, 60), (40, 20), (0, 20)]),
])
def test_secao_em_l_pelo_poligono(orient, local):
    """Oráculo à mão: L 60 × 60 com abas de 20 cm; CG pela soma das áreas (1200 cm² da aba de 60 × 20 e 800 cm² do
    resto da outra aba de 20 × 40): a 22 cm da quina externa nas duas direções (CalcPunc SecaoL.cg_local)."""
    poli = [(6.0 + x / 100.0, 6.0 + y / 100.0) for x, y in local]
    sec = dm.secao_em_l(poli)
    assert sec == (60.0, 60.0, 20.0, 20.0, orient)
    cp = dm.calc.Pilar("P", sec[0], sec[1], None, "interno", sec[2], sec[3], sec[4])
    xg, yg = cp.secao_l.cg_local
    assert (xg, yg) == pytest.approx((22.0, 22.0))


def test_retangulo_nao_e_l():
    assert dm.secao_em_l([(0, 0), (0.4, 0), (0.4, 0.3), (0, 0.3)]) is None


def test_pilar_em_l_do_modelo_entra_pelo_cg():
    """P5 «Em L» 60 × 60 com abas de 20 cm: a punção entra com a seção em L do CalcPunc e a origem no CG da seção
    (calculado à parte por `poligonos.centroide`, não pela caixa)."""
    from estructo.geometria import poligonos as pg
    proj, ed, tipo = caso(carga=8.0)
    p5 = next(p for p in ed.pilares if p.nome == "P5")
    el.definir_forma(p5, "Em L")
    for lc in p5.lances:
        el.definir_abas(p5, lc, [(0.60, 0.20), (0.60, 0.20)])
    res, avisos = dm.processar_pavimento(proj, ed, tipo.id)
    r = next(x for x in res if x.nome == "P5")
    assert r.entrada.pilar.em_l and (r.entrada.pilar.b, r.entrada.pilar.h) == (60.0, 60.0)
    assert (r.entrada.pilar.tx, r.entrada.pilar.ty) == (20.0, 20.0)
    assert r.centro == pytest.approx(pg.centroide(dm.secao_do_pilar(ed, tipo, p5)[0]))
    assert r.resultado is not None and r.posicao == "interno"
    # regra do Eng. Rodrigo (22/11): nenhum texto, linha de chamada ou cota sobre armadura no detalhe, também no L
    from estructo.aplicacoes import puncao_desenho as pd
    assert pd.colisoes(r) == []


# --- P.6d7: pilar girado (D-492) ---------------------------------------------------------------------------------------
def _ret_girado(c, b, h, ang):
    import math as m
    co, si = m.cos(ang), m.sin(ang)
    return [(c[0] + x * co - y * si, c[1] + x * si + y * co) for x, y in
            ((-b / 2, -h / 2), (b / 2, -h / 2), (b / 2, h / 2), (-b / 2, h / 2))]


def test_angulo_do_pilar_normalizado():
    import math as m
    assert dm.angulo_do_pilar(_ret_girado((6, 6), 0.4, 0.3, 0.0)) == 0.0
    assert dm.angulo_do_pilar(_ret_girado((6, 6), 0.4, 0.3, m.radians(30))) == pytest.approx(m.radians(30))
    # 120° = 30° com as faces trocadas de nome (o ângulo fica em (−45°, 45°])
    assert dm.angulo_do_pilar(_ret_girado((6, 6), 0.4, 0.3, m.radians(120))) == pytest.approx(m.radians(30))
    assert dm.angulo_do_pilar(_ret_girado((6, 6), 0.4, 0.3, m.radians(-60))) == pytest.approx(m.radians(30))
    assert dm.angulo_do_pilar([(0, 0), (1, 0), (0.5, 1)]) is None          # triângulo: faces não ortogonais


def test_esforcos_girados_a_mao():
    """F = 100 kN com e = (0,10; 0) m no global; sistema do pilar girado de 90°: e′ = (0; −0,10), logo F·ex′ = 0 e
    F·ey′ = −10 kN·m. Girado de 30°: F·ex′ = 10·cos 30° = 8,660 e F·ey′ = −10·sen 30° = −5,000."""
    import math as m
    e = [dm.EsforcoPilar("ELU1", 100.0, 10.0, 0.0)]
    g = dm.girar_esforcos(e, m.radians(90))[0]
    assert (g.f, g.m_dir_x, g.m_dir_y) == pytest.approx((100.0, 0.0, -10.0), abs=1e-9)
    g = dm.girar_esforcos(e, m.radians(30))[0]
    assert (g.m_dir_x, g.m_dir_y) == pytest.approx((8.660254, -5.0), abs=1e-6)
    assert dm.girar_esforcos(e, 0.0) is e


def test_pilar_girado_30_graus_no_modelo():
    """P5 40 × 30 girado de 30°: entra com b = 40 e h = 30 no sistema dele, interno, sem colisões; e o mesmo pilar
    girado de 90° + 30° = 120° dá o mesmo ângulo (30°) com b e h trocados (30 × 40)."""
    import math as m
    from estructo.aplicacoes import puncao_desenho as pd
    for graus, bh in ((30.0, (40.0, 30.0)), (120.0, (30.0, 40.0))):
        proj, ed, tipo = caso(carga=8.0)
        p5 = next(p for p in ed.pilares if p.nome == "P5")
        p5.angulo = m.radians(graus)
        res, _ = dm.processar_pavimento(proj, ed, tipo.id)
        r = next(x for x in res if x.nome == "P5")
        assert r.angulo == pytest.approx(m.radians(30.0))
        assert (r.entrada.pilar.b, r.entrada.pilar.h) == pytest.approx(bh)
        assert r.posicao == "interno" and r.resultado is not None
        assert any("girado 30,0°" in a for a in r.avisos)
        assert pd.colisoes(r) == []


def test_pilar_girado_de_canto_ve_as_bordas_no_sistema_dele():
    """P1 de canto (40 × 30 em (0; 0), laje de −0,20 a 12,20 em x e −0,15 a 12,15 em y) girado de 10°: os pontos a 2d
    das faces esquerda e inferior, voltados ao global, caem fora da laje (d ≈ 0,157 m, 2d ≈ 0,31 m > 0,20): canto
    inferior esquerdo, como sem giro."""
    import math as m
    proj, ed, tipo = caso(carga=8.0)
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    p1.angulo = m.radians(10.0)
    res, _ = dm.processar_pavimento(proj, ed, tipo.id)
    r = next(x for x in res if x.nome == "P1")
    assert r.posicao == "canto_inf_esq"


# --- P.6d9: memória de punção no memorial -------------------------------------------------------------------------------
def test_memoria_de_puncao_do_p5(pp):
    """Oráculo à mão do contorno C do P5 interno 40 × 30 sem momento (simetria): u = 2·(40 + 30) = 140 cm e
    τSd = FSd/(u·d), com FSd em kN e u·d em cm² → ×10 para MPa (NBR 6118:2023, 19.5.2.1)."""
    from estructo import memoria as me
    from estructo.puncao import memoria_puncao as mp
    _proj, _ed, _tipo, res, _ = pp
    p5 = res["P5"]
    r = p5.resultado
    m = mp.memoria(p5)
    assert m.elemento == "Punção P5" and m.categoria == "Lajes"
    titulos = [s.titulo for s in m.secoes]
    assert titulos[:4] == ["Dados", "Esforços (ELU, grelha do pavimento)", "Contorno C (face do pilar)",
                           "Contorno C′ (sem armadura)"]
    vc = next(b for b in m.secoes[2].blocos if isinstance(b, me.Verificacao))
    f = max(e.f for e in p5.esforcos)
    assert r.c.u == pytest.approx(140.0)
    assert vc.solicitante == pytest.approx(f * 10.0 / (140.0 * r.d), rel=1e-3)
    assert vc.resistente == pytest.approx(r.tau_rd2, rel=1e-6)
    assert r.precisa_armadura and p5.ok and m.situacao == me.ATENDE     # C′ sem armadura pede armadura, não reprova
    assert "Armadura de punção" in titulos
    # a memória vai e volta pelo dicionário (gravação no projeto)
    assert me.Memoria.de_dict(m.para_dict()).para_dict() == m.para_dict()
    # colapso «a conferir» vira pendência, não reprova
    assert len([x for x in m.pendencias if "colapso" in x]) == 1
    assert not any(h.startswith(dm.AVISO_COLAPSO) for h in m.hipoteses)       # RE.3: uma vez só no pilar


def test_memorias_do_pavimento_um_por_pilar(pp):
    from estructo.puncao import memoria_puncao as mp
    proj, ed, tipo, res, _ = pp
    ms = mp.memorias_do_pavimento(proj, ed, tipo.id, so_peso_proprio(proj, ed, tipo))
    assert sorted(m.elemento for m in ms) == sorted(f"Punção {n}" for n in res)


# --- P.6d8: pilares em U e em T (D-493) --------------------------------------------------------------------------------
@pytest.mark.parametrize("forma, abas, b, h, area", [
    ("Em U", [(0.80, 0.20), (0.50, 0.20), (0.50, 0.20)], 80.0, 50.0, 2800.0),     # alma 80 × 20 + 2 abas 20 × 30
    ("Em T", [(0.60, 0.20), (0.60, 0.20)], 60.0, 60.0, 2000.0)])                # mesa 60 × 20 + alma 20 × 40
@pytest.mark.parametrize("armadura", ["Estribos fechados", "Pente", "Conectores tipo stud"])
def test_pilar_em_u_e_t_do_modelo(forma, abas, b, h, area, armadura):
    """P5 «Em U» e «Em T»: a punção entra com a seção real no sistema do pilar, origem no CG (calculado à parte por
    `poligonos.centroide`), o retângulo envolvente em b × h e a área das partes somadas à mão; o detalhe sai sem
    textos sobre armadura (regra do Eng. Rodrigo, 22/11) nos três estilos."""
    from estructo.aplicacoes import puncao_desenho as pd
    from estructo.geometria import poligonos as pg
    from estructo.modelo import Criterio
    proj, ed, tipo = caso(carga=3.0)
    proj.criterios.append(Criterio("puncao_armadura", armadura, "edifício", ed.id))
    p5 = next(p for p in ed.pilares if p.nome == "P5")
    el.definir_forma(p5, forma)
    for lc in p5.lances:
        el.definir_abas(p5, lc, abas)
    res, _ = dm.processar_pavimento(proj, ed, tipo.id)
    r = next(x for x in res if x.nome == "P5")
    pil = r.entrada.pilar
    assert pil.em_poligono and pil.forma == forma[-1] and (pil.b, pil.h) == (b, h)
    assert pil.secao_l.area == pytest.approx(area)
    assert r.centro == pytest.approx(pg.centroide(dm.secao_do_pilar(ed, tipo, p5)[0]))
    assert r.resultado is not None and r.posicao == "interno" and r.detalhamento is not None
    assert pd.colisoes(r) == []


def test_secao_ortogonal_reconhece_u_e_t_e_recusa_o_l():
    u = [(0, 0), (0.8, 0), (0.8, 0.5), (0.6, 0.5), (0.6, 0.2), (0.2, 0.2), (0.2, 0.5), (0, 0.5)]
    t = [(0.2, 0), (0.4, 0), (0.4, 0.4), (0.6, 0.4), (0.6, 0.6), (0, 0.6), (0, 0.4), (0.2, 0.4)]
    assert dm.secao_ortogonal(u) == u and dm._forma_de(u) == "U"
    assert dm.secao_ortogonal(t) == t and dm._forma_de(t) == "T"
    assert dm.secao_ortogonal([(0, 0), (0.6, 0), (0.6, 0.2), (0.2, 0.2), (0.2, 0.6), (0, 0.6)]) is None


def test_fsd_desconta_o_cortante_da_viga_pelo_trecho_rigido():
    """K.3d5k2 (D-1078): com o trecho rígido da viga dentro do pilar (`grelha_trecho_rigido_vigas`), a barra da viga
    nasce a 0,20 − 0,3 × 0,50 = 0,05 m do eixo do pilar 40 × 30, na ponta de um elo rígido sem carga. Oráculo pelo
    equilíbrio do pilar: as barras de viga que nascem em qualquer nó DENTRO do pilar (procurados pela geometria, não
    pelo elo) entregam o cortante; FSd = reação total − esse cortante."""
    from estructo.analitico import combinacoes as cmb
    proj, ed, tipo = caso(carga=2.0)
    proj.criterios.append(Criterio("grelha_trecho_rigido_vigas", 1.0, "edifício", ed.id))
    tipo.vigas.append(el.Viga(*VIGA_X[:1], b=0.20, h=0.50, pontos=VIGA_X[1]))
    p5 = next(p for p in ed.pilares if p.nome == "P5")
    p5.puncao_obrigatoria = True
    proc = so_peso_proprio(proj, ed, tipo)
    snap = proc.snapshot
    nos_pilar = set(dm.nos_do_pilar(snap, p5.id))
    dentro = {n.id for n in snap.nos if 5.8 - 1e-9 <= n.x <= 6.2 + 1e-9 and 5.85 - 1e-9 <= n.y <= 6.15 + 1e-9}
    assert any(b.tipo == "elo_rigido" and {b.no_i, b.no_j} & nos_pilar for b in snap.barras)
    viga = tipo.vigas[0]
    r_total = sum(proc.resultados["PP"].reacoes[n][2] for n in nos_pilar)
    v_vigas = 0.0
    for b in snap.barras:
        if b.tipo != "grelha_viga" or not any(o.elemento_id == viga.id for o in b.origem):
            continue
        for ponta, no in (("i", b.no_i), ("j", b.no_j)):
            if no not in dentro:
                continue
            assert no not in nos_pilar                       # a barra nasce na ponta do elo, não no nó do apoio
            ests = cmb.estacoes(snap, b.id)
            est = ests[0] if ponta == "i" else ests[-1]
            n_, vy, vz, *_ = cmb.esforcos_na_estacao(snap, proc.resultados["PP"], est)
            ez = proc.resultados["PP"].eixos[b.id]
            s = (n_, vy, vz)
            f_no_na_barra = [-c for c in s] if ponta == "i" else list(s)
            v_vigas += sum(f_no_na_barra[k] * ez[k][2] for k in range(3))
    assert v_vigas > 0.0 and r_total > v_vigas
    esf = dm.esforcos_do_pilar(proc, p5.id, (6.0, 6.0), vigas={viga.id})
    assert esf[0].f == pytest.approx(r_total - v_vigas, rel=1e-6)


def test_memorial_do_pilar_com_vigas_nas_duas_direcoes_nao_reprova():
    """AUD (24/12/2026): com vigas nas duas direções a verificação é informativa (D54, D-491) e a punção «Atende»; o
    memorial trazia τSd > τRd como «NÃO ATENDE» e levava a reprovação para a síntese."""
    from estructo import memoria as me
    from estructo.puncao import memoria_puncao as mp
    from dataclasses import replace
    p5, _ = _com_vigas(VIGA_X, VIGA_Y)
    # com as vigas no nó do pilar a laje quase não descarrega nele: a força que passa de τRd1 e τRd2 é posta à mão
    e = p5.entrada
    p5.resultado = r = dm.calc.calcular(replace(e, carregamentos=[replace(e.carregamentos[0], fk=300.0)]))
    assert r.c.tau_sd > r.tau_rd2
    assert r.c1.tau_sd > r.tau_rd1 and r.nao_armado and p5.ok        # o caso que reprovava no papel
    m = mp.memoria(p5)
    assert m.falhas() == [] and m.situacao != me.NAO_ATENDE
    c1 = next(s for s in m.secoes if s.titulo.startswith("Contorno C′"))
    v = next(b for b in c1.blocos if isinstance(b, me.Verificacao))
    assert v.situacao == me.RESSALVA and v.solicitante == pytest.approx(r.c1.tau_sd)      # os números continuam à vista
