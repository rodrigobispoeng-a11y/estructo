"""Fatia 1 de lajes (21/11/2026): laje maciça retangular apoiada em vigas, armada em uma direção, da grelha do
pavimento à solução de barras.

Oráculos (sem o código do Estructo):

1. Momento na grelha: laje 3,00 × 12,00 m (λ = 4) sobre vigas muito rígidas (20 × 300) e só o peso próprio
   (25 kN/m³ · 0,10 m = 2,5 kN/m²). Laje armada em uma direção calculada como viga biapoiada de vão lx
   (Bares, tabelas de placas, λ → ∞: μ = 12,5, m = p·lx²/8; Carvalho e Figueiredo Filho, 4ª ed., item 3.4):
   m = 1,0 · 2,5 · 3,0²/8 = 2,8125 kN·m/m na combinação só com o peso próprio. A grelha (malha de 35 cm, D-131) não é
   a placa: a carga da faixa da laje sobre a viga (meia largura) vai para a primeira linha da malha e a carga se
   concentra nos nós, o que dá alguns por cento a mais. Tolerância de 6 %, declarada antes da comparação final.
2. Flexão por metro (NBR 6118:2023 17.2.2, retângulo simplificado λ = 0,8, αc = 0,85, γc = 1,4, γs = 1,15):
   x = (d/0,8)·(1 − √(1 − 2·Md/(αc·fcd·b·d²))), z = d − 0,4·x, As = Md/(z·fyd).
3. Mínimas (Tabela 19.1, ρmín = 0,150 % da Tabela 17.3 para C30): principal ρmín·h·100; secundária
   máx(20 % da principal, 0,9 cm²/m, 0,5·ρmín·h·100); borda sem continuidade 0,67·ρmín·h·100.
4. Barras (20.1 e 19.3.3.2): ponta na face externa da viga menos o cobrimento dela (3,0 cm, CAA II, Tabela 7.2), dobra
   h − 2c = 10 − 2·2,5 = 5 cm; negativo de borda até 0,15·lx além da face da viga.
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.lajes import dimensionamento as dm
from estructo.lajes import esforcos as es
from estructo.lajes import painel as pn
from estructo.lajes import processamento as lp
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.vigas import processamento as vp

from test_grelha_pavimento import _pilar

# D-1396: oráculos escritos com o %M1/%M2 antigo (0,90/0,05)
pytestmark = pytest.mark.usefixtures("linha_na_face_antes_d2304", "faixas_d444")



def padrao_tqs(proj, ed) -> None:
    """Os testes das fatias 1 a 4 conferem o padrão TQS (negativo com a ponta dobrada h − 2c, qualquer cm inteiro de
    espaçamento, φ5 no negativo); o padrão do escritório (prancha 016, D-960), que virou o padrão em 28/11/2026, tem os
    testes próprios em test_lajes_padrao_escritorio.py."""
    from estructo.modelo import Criterio
    proj.criterios += [Criterio("lajes_macica_negativo_dobra_no_vao", True, "edifício", ed.id),
                       Criterio("lajes_espacamentos", "Qualquer cm inteiro (TQS)", "edifício", ed.id),
                       Criterio("lajes_negativo_bitola_minima", 0.0, "edifício", ed.id)]
    borda_015(proj, ed)


def borda_015(proj, ed) -> None:
    """Regra anterior ao D-1032 (29/11/2026): negativo de borda até 0,15·lx além da face, mínima de borda 0,67·ρmín e
    negativos sem ℓb,nec. Os
    oráculos à mão escritos com essa regra continuam valendo com ela; a regra nova tem os testes próprios em
    test_laje_lisa_macica_l7c1.py."""
    from estructo.modelo import Criterio
    proj.criterios += [Criterio("lajes_negativo_borda_fracao", 0.15, "edifício", ed.id),
                       Criterio("lajes_negativo_continuidade_ancoragem", False, "edifício", ed.id),
                       Criterio("lajes_negativo_borda_minima", "0,67·ρmín (Tabela 19.1)", "edifício", ed.id)]


def caso(lx=3.0, ly=7.0, hv=0.60, h=0.10, carga=None, peso_vigas=True, tqs=True):
    ed = Edificio("Fatia laje", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                          Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed])
    if tqs:
        padrao_tqs(proj, ed)
    fund, ter = ed.pavimentos
    cantos = [(0.0, 0.0), (ly, 0.0), (ly, lx), (0.0, lx)]
    for i, (x, y) in enumerate(cantos, start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    for i, (a, b) in enumerate(zip(cantos, cantos[1:] + cantos[:1]), start=1):
        ter.vigas.append(el.Viga(f"V{i}", b=0.20, h=hv, pontos=[a, b], sem_peso_proprio=not peso_vigas))
    laje = el.Laje("L1", contorno=list(cantos), espessura=h)
    if carga:
        laje.cargas.append(el.CargaAplicada(valor=carga, descricao="revestimento"))
    ter.lajes.append(laje)
    return proj, ed, ter, laje


def test_painel_direcao_principal_e_lambda():
    proj, ed, ter, laje = caso()
    p = pn.painel(ed, ter, laje, lambda v: 0.03)
    assert (p.lx, p.ly) == (3.0, 7.0)
    assert p.lam == pytest.approx(7 / 3)
    assert p.uma_direcao and p.direcao_principal == "y"
    assert {lado: a.viga for lado, a in p.apoios.items()} == {"y0": "V1", "x1": "V2", "y1": "V3", "x0": "V4"}
    assert p.faces("x") == pytest.approx((0.1, 6.9))


def test_painel_recusa_borda_sem_viga():
    proj, ed, ter, laje = caso()
    ter.vigas.pop(1)
    with pytest.raises(pn.ErroPainel):
        pn.painel(ed, ter, laje, lambda v: 0.03)


def test_momento_da_grelha_contra_laje_em_uma_direcao():
    proj, ed, ter, laje = caso(lx=3.0, ly=12.0, hv=3.0, peso_vigas=False)
    proc = vp.resolver_grelha(proj, ed, ter.id)
    proc.combinacoes = [cm.CombinacaoAnalise("PP", cb.ELU, (("PP", 1.0),), "teste")]
    p = pn.painel(ed, ter, laje, lambda v: 0.03)
    mom = es.momentos(proc, p, 0.35)
    oraculo = 2.5 * 3.0 ** 2 / 8
    assert mom.positivo["y"] == pytest.approx(oraculo, rel=0.06)
    # a direção longa trabalha só perto das bordas curtas (região de placa); sem oráculo, só a ordem
    assert mom.positivo["x"] < mom.positivo["y"]
    # bordas: a grelha dá negativo pequeno (torção das vigas e cantos), sem oráculo; menor que o positivo
    assert all(0.0 <= v < mom.positivo["y"] for v in mom.negativo.values())


def _as_mao(md_knm, d_cm, fck=30.0, fyk=500.0):
    fcd = fck / 1.4 / 10            # kN/cm²
    fyd = fyk / 1.15 / 10
    md = md_knm * 100               # kN·cm por metro
    x = d_cm / 0.8 * (1 - math.sqrt(1 - 2 * md / (0.85 * fcd * 100 * d_cm ** 2)))
    return md / ((d_cm - 0.4 * x) * fyd)


def test_flexao_por_metro_e_minimas():
    proj, ed, ter, laje = caso()
    p = pn.painel(ed, ter, laje, lambda v: 0.03)
    mom = es.MomentosLaje(positivo={"y": 10.0, "x": 0.5}, negativo={k: 0.0 for k in p.apoios})
    par = dm.ParametrosLaje(fck=30.0, cobrimento=0.025)
    dim = dm.dimensionar(p, mom, par)
    pr, sec = dim.camada(dm.PRINCIPAL), dim.camada(dm.SECUNDARIA)
    # principal: φ8 (6,3 daria s < 10 cm); d = 10 − 2,5 − 0,4 = 7,1 cm
    assert pr.bitola == 8.0 and pr.d == pytest.approx(0.071)
    as_ = _as_mao(10.0, 7.1)
    assert pr.as_calc == pytest.approx(as_, rel=1e-3)
    assert pr.espacamento == pytest.approx(math.floor(math.pi * 0.8 ** 2 / 4 / as_ * 100) / 100)
    assert pr.as_min == pytest.approx(0.0015 * 10 * 100)
    # secundária: 20 % da principal efetiva manda (> 0,9 e > 0,75)
    as_ef = math.pi * 0.8 ** 2 / 4 / pr.espacamento
    assert sec.as_min == pytest.approx(max(0.2 * as_ef, 0.9, 0.75))
    assert sec.d == pytest.approx(0.10 - 0.025 - 0.008 - sec.bitola / 2000)
    assert sec.espacamento <= 0.33
    # negativo de borda: 0,67·ρmín·h → 1,005 cm²/m; φ5: s = piso(0,19635/1,005·100) = 19 cm
    neg = dim.camada(dm.NEGATIVA_BORDA, "y0")
    assert neg.as_min == pytest.approx(0.67 * 1.5)
    assert (neg.bitola, neg.espacamento) == (5.0, 0.19)
    assert dim.ok


def test_espacamento_maximo_20_cm_e_2h():
    proj, ed, ter, laje = caso(h=0.08)
    p = pn.painel(ed, ter, laje, lambda v: 0.03)
    mom = es.MomentosLaje(positivo={"y": 0.1, "x": 0.0}, negativo={k: 0.0 for k in p.apoios})
    dim = dm.dimensionar(p, mom, dm.ParametrosLaje(fck=30.0, cobrimento=0.025))
    assert dim.camada(dm.PRINCIPAL).espacamento <= 0.16 + 1e-9         # 2h = 16 cm
    assert dim.camada(dm.PRINCIPAL).bitola <= 80 / 8                     # φ ≤ h/8 = 10 mm


def test_fatia_do_pavimento_ate_as_barras():
    proj, ed, ter, laje = caso(carga=2.0)
    res = lp.processar_pavimento(proj, ed, ter.id)
    lpj = res.lajes[laje.id]
    assert lpj.ok, lpj.erro
    arm = lpj.armacao
    n1 = arm.posicoes[0]
    assert (n1.nome, n1.papel, n1.direcao, n1.face) == ("N1", dm.PRINCIPAL, "y", dm.INFERIOR)
    # ponta: eixo ∓ (10 − 3,0) cm → reta 300 + 2·7 = 314; dobras 5
    assert n1.trechos == [5, 314, 5] and n1.comprimento_cm == 324
    s = n1.espacamento
    assert n1.quantidade == math.ceil((6.8 - s) / s - 1e-9) + 1
    n2 = arm.posicoes[1]
    # a secundária fica sobre a principal: dobra até o cobrimento de cima = h − 2c − ø da principal, para baixo
    # (Eng. Rodrigo, 22/11/2026): 10 − 2·2,5 − ø/10 < 5 → 4
    assert n1.bitola > 0 and (n2.papel, n2.direcao) == (dm.SECUNDARIA, "x") and n2.trechos == [4, 714, 4]
    # negativos de borda: y0/y1 (barras em y) e x0/x1 (barras em x) com 0,15·3,00 = 45 cm além da face
    negs = [p for p in arm.posicoes if p.papel == dm.NEGATIVA_BORDA]
    # as quatro bordas dão a mesma barra (7 + 10 + 45 = 62): uma posição, quatro faixas
    # e o C = 5 + 62 + 5 = 72 sobe ao menor submúltiplo de 1200 cm não menor que 100 (critério, D-441): reta 90
    # dobra que entra na viga com pelo menos 15 cm (critério do escritório, 22/11/2026): 15 + 62 + 5 = 82 sobe a 100,
    # reta 80
    assert len(negs) == 1 and negs[0].trechos == [15, 80, 5] and negs[0].comprimento_cm == 100
    assert sorted(f.lado for f in negs[0].faixas) == ["x0", "x1", "y0", "y1"]
    assert all(p.trechos[2] == 5 for p in negs)          # a ponta dentro da laje: h − 2c
    # a envoltória de ELU dá o positivo maior que o da borda
    assert lpj.momentos.positivo["y"] > lpj.momentos.positivo["x"]


def test_plantas_positiva_e_negativa_com_seta_aberta():
    """Uma planta por face; uma barra por faixa com a quantidade da faixa; a soma das faixas dá a quantidade da posição;
    faixa com a seta aberta (dois traços em cada ponta) e a largura entre parênteses (escolha de 21/11/2026)."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import ferro_desenho as fd
    proj, ed, ter, laje = caso(carga=2.0)
    docs, avisos = ld.documentos(proj, ed)
    assert [d.nome for d in docs] == ["Térreo - Armadura positiva", "Térreo - Armadura negativa"]
    arm = lp.processar_pavimento(proj, ed, ter.id).lajes[laje.id].armacao
    for doc, face in zip(docs, (dm.INFERIOR, dm.SUPERIOR)):
        ferros = [o.ferro for o in doc.objetos if o.ferro is not None]
        esperado = {i + 1: p.quantidade for i, p in enumerate(arm.da_face(face))}
        assert {m: sum(f.faixa[3] for f in ferros if f.marca == m) for m in esperado} == esperado
        for f in (f for f in ferros if f.faixa_desenhada):      # canto (L.7c5) não desenha a faixa
            rep = fd.representacao(f, 50, fd.FORMATO_LAJE)
            assert len([p for p in rep.faixa if p.tipo == "Linha"]) == 5        # linha + 2 traços em cada ponta
            larg = round(math.dist(f.faixa[0], f.faixa[1]) * 100)
            assert f"({larg})" in [t.texto for t in rep.textos]
    n1 = next(o.ferro for o in docs[0].objetos if o.ferro is not None and o.ferro.marca == 1)
    assert fd.texto_chamada(n1, formato=fd.FORMATO_LAJE).endswith(f"C={arm.posicoes[0].comprimento_cm}")


def test_detalhar_verificar_e_emitir(tmp_path):
    """O fluxo pelo modelo: Detalhar (lajes) → Verificar → folha «Armação de lajes» A1 com carimbo → emitir DXF e PDF;
    o detalhe vai como bloco com os ferros na camada FERRO."""
    import ezdxf

    from estructo.aplicacoes import detalhar as dt
    from estructo.desenho import arvore_detalhes as ad
    from estructo.desenho import emitir as emt
    from estructo.desenho import verificacao as vf
    from estructo.modelo import comandos as cmd
    from estructo.modelo import emissao as em
    proj, ed, ter, laje = caso(carga=2.0)
    hist = cmd.Historico(proj)
    res = dt.detalhar(proj, ed, ("lajes",))
    assert sorted(res.novos) == ["Térreo - Armadura negativa", "Térreo - Armadura positiva"], res.resumo()
    hist.executar(res.diferenca)
    docs = [d for d in ed.documentos if d.tipo == "armadura_laje"]
    for d in docs:
        assert d.pavimento_id == ter.id and d.verificacao == vf.GERADA
        hist.executar(vf.verificar(ed, d.id))
    folha = em.Folha("Det. arm. lajes", "Armação de lajes", "A1", ter.id)
    ed.folhas.append(folha)
    r = ad.puxar_com_continuacao(ed, folha.id, [d.id for d in docs], max_folhas=2)
    assert not r.nao_couberam and not r.novas
    hist.executar(r.diferenca)
    em.salvar_folha(folha)
    saida = emt.emitir(proj, ed, [folha.id], tmp_path, "21/11/2026")
    assert sorted(p[-3:].lower() for p in saida.arquivos) == ["dxf", "pdf"]
    assert saida.folhas[0].status == em.EMITIDA
    dxf = next(p for p in saida.arquivos if p.lower().endswith(".dxf"))
    camadas = {e.dxf.layer for b in ezdxf.readfile(dxf).blocks if "Armadura" in b.name for e in b}
    assert "FERRO" in camadas


def test_submultiplo_da_barra_de_usina():
    # 1200/n exato e ≥ mínimo (D-441), conta à mão: 1200/12 = 100, 1200/10 = 120, 1200/8 = 150, 1200/6 = 200
    from estructo.lajes.armacao import submultiplo_usina
    assert submultiplo_usina(72) == 100
    assert submultiplo_usina(101) == 120
    assert submultiplo_usina(121) == 150
    assert submultiplo_usina(151) == 200
    assert submultiplo_usina(601) == 1200
    assert submultiplo_usina(1250) == 1250           # acima da barra de usina: o calculado
    assert submultiplo_usina(72, minimo_cm=150) == 150


def test_aviso_bitola_maior_em_cima():
    # boas práticas (montagem das lajes): bitola maior embaixo. Momento grande na direção secundária (y) e pequeno na
    # principal (x, menor vão): a secundária sai com bitola maior que a principal, que fica embaixo → aviso
    from estructo.lajes import dimensionamento as dmm
    apoios = {l: pn.Apoio(l, "v", "V", 0.20, 0.025) for l in ("x0", "x1", "y0", "y1")}
    painel = pn.Painel("l", "L1", 0.0, 0.0, 3.0, 7.0, 0.12, apoios, 2.0)
    mom = es.MomentosLaje(positivo={"x": 0.5, "y": 14.0}, negativo={}, barras=1)
    par = dmm.ParametrosLaje(fck=30.0, cobrimento=0.025, negativo_de_borda=False)
    res = dmm.dimensionar(painel, mom, par)
    p, s = res.camadas[0], res.camadas[1]
    assert p.direcao == "x" and s.bitola > p.bitola
    assert any("ordem das camadas" in a for a in res.avisos)
