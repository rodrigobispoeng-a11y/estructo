"""FR.9b (procedimento França 9503, avaliação prévia; D-1244): painel «Avaliação prévia» nos Relatórios.

Oráculos à mão:
- semelhança (índice de Jaccard com repetição, Jaccard, 1912): A = {V1, V2, L1}, B = {V1, V2, L1, V3} → |A ∩ B| = 3,
  |A ∪ B| = 4 → 0,75; A × C (C = A com a V2 desenhada de trás para a frente) → 3/3 = 1,00; A × D (D = A com 1 kN/m² a
  mais na L1) → |A ∩ D| = 2 (V1, V2), |A ∪ D| = 4 (V1, V2, L1 de A, L1 de D) → 0,50;
- taxa: 1000 kg de aço em 10 m³ = 100 kg/m³; preliminar 90 kg/m³: desvio 100/90 − 1 = +11,1 % ≤ 15 % → coerente;
  preliminar 80: 100/80 − 1 = +25 % > 15 % → fora da faixa; base kg/m²: 1000 kg em 125 m² = 8 kg/m²;
- picos: o maior valor absoluto de cada pavimento (Md da laje −12,0 → 12,0 na L2; viga V7 com −80 no apoio e 60 no vão
  → 80; Vd 55 e 70 → 70; pilar com Nd 900 e 1200 nos lances que chegam na planta → 1200).
"""
from __future__ import annotations

from collections import Counter
from types import SimpleNamespace as NS

import pytest

from estructo import avaliacao_previa as ap
from estructo import relatorios_resultados as rr
from estructo.modelo import Edificio, Laje, Pavimento, Viga
from estructo.modelo.elementos import CargaAplicada


def _planta(nome, cota, *, v3=False, v2_invertida=False, carga_l1=0.0):
    p = Pavimento(nome, cota, 3.0, "Tipo")
    p.vigas.append(Viga("V1", b=0.14, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0)]))
    pts = [(5.0, 0.0), (5.0, 4.0)]
    p.vigas.append(Viga("V2", b=0.14, h=0.50, pontos=pts[::-1] if v2_invertida else pts))
    if v3:
        p.vigas.append(Viga("V3", b=0.14, h=0.40, pontos=[(0.0, 4.0), (5.0, 4.0)]))
    laje = Laje("L1", contorno=[(0.0, 0.0), (5.0, 0.0), (5.0, 4.0), (0.0, 4.0)], espessura=0.12)
    if carga_l1:
        laje.cargas.append(CargaAplicada(valor=carga_l1))
    p.lajes.append(laje)
    return p


def _edificio():
    a, b = _planta("A", 3.0), _planta("B", 6.0, v3=True)
    c, d = _planta("C", 9.0, v2_invertida=True), _planta("D", 12.0, carga_l1=1.0)
    f = Pavimento("Fundação", -1.0, 1.0, "Fundação")
    f.vigas.append(Viga("VB1", b=0.14, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0)]))
    return Edificio("Aval", "Residencial", pavimentos=[f, a, b, c, d]), (a, b, c, d)


def test_semelhanca_jaccard_a_mao():
    assert ap.semelhanca(Counter("abc"), Counter("abcd")) == (0.75, 3, 0, 1)
    assert ap.semelhanca(Counter("aab"), Counter("ab")) == (pytest.approx(2 / 3), 2, 1, 0)
    assert ap.semelhanca(Counter(), Counter())[0] == 0.0


def test_pares_semelhantes_do_modelo():
    e, (a, b, c, d) = _edificio()
    assert ap.semelhanca(ap.assinaturas(e, a), ap.assinaturas(e, b))[0] == pytest.approx(0.75)
    assert ap.semelhanca(ap.assinaturas(e, a), ap.assinaturas(e, c))[0] == pytest.approx(1.0)
    assert ap.semelhanca(ap.assinaturas(e, a), ap.assinaturas(e, d))[0] == pytest.approx(0.5)
    pares = ap.pavimentos_semelhantes(e, 0.90)
    assert [(p.a, p.b, p.semelhanca) for p in pares] == [("C", "A", 1.0)]          # de cima para baixo
    assert pares[0].diferencas == ()
    pares = {(p.a, p.b): p for p in ap.pavimentos_semelhantes(e, 0.70)}
    assert pares[("B", "A")].semelhanca == pytest.approx(0.75)
    assert pares[("B", "A")].diferencas == ("1 viga",)
    assert ("D", "A") not in pares                                                  # 0,50 < 0,70
    assert all("Fundação" not in k for k in pares)


@pytest.mark.parametrize("prelim, situacao, desvio", [(90.0, ap.ATENDE, 100 / 90 - 1), (80.0, ap.AVISO, 0.25),
                                                      (0.0, ap.SEM_PRELIMINAR, None)])
def test_taxa_contra_o_preliminar(prelim, situacao, desvio):
    t = ap.comparar("Tipo", 1000.0, 10.0, 125.0, ap.Parametros(prelim, ap.BASES[0], 0.15))
    assert t.taxa == pytest.approx(100.0)
    assert t.situacao == situacao
    assert t.desvio == (None if desvio is None else pytest.approx(desvio))


def test_taxa_por_area_e_sem_aco():
    assert ap.comparar("x", 1000.0, 10.0, 125.0, ap.Parametros(8.0, ap.BASES[1], 0.15)).taxa == pytest.approx(8.0)
    t = ap.comparar("x", 0.0, 10.0, 125.0, ap.Parametros(90.0))
    assert t.taxa is None and t.situacao == ap.SEM_PRELIMINAR


def test_picos_por_pavimento(monkeypatch):
    from estructo import resultados_grupos as rgp
    from estructo import resumos_lajes_contencoes as rlc
    e, (a, b, _c, _d) = _edificio()
    lajes = {"l1": NS(nome="L1", r=NS(erro=None, armaduras=[NS(md=8.0, por_metro=True), NS(md=50.0, por_metro=False)])),
             "l2": NS(nome="L2", r=NS(erro=None, armaduras=[NS(md=-12.0, por_metro=True)])),
             "l3": NS(nome="L3", r=NS(erro="sem dimensionamento", armaduras=[]))}
    monkeypatch.setattr(rlc, "resumo_da_laje", lambda lp: lp.r)
    monkeypatch.setattr(rgp, "resumo_da_viga", lambda vp: vp.r)
    viga = NS(r=NS(erro=None, nome="V7", secoes=[NS(md=-80.0), NS(md=60.0)], vaos=[NS(vsd=55.0), NS(vsd=70.0)]))

    def lance(pav_id, nd):
        return NS(lance_id=pav_id, erro=None, resultado=NS(escolha=NS(resultado=NS(
            verificadas=[NS(secao=NS(n=nd)), NS(secao=NS(n=nd / 2))]))))
    pilares = {"p": NS(nome="P3", lances=[lance(a.id, 900.0), lance(f"{a.id}#2", 1200.0), lance(b.id, 500.0)])}
    res = NS(lajes={a.id: NS(lajes=lajes)}, vigas={b.id: NS(vigas={"v": viga})}, pilares=NS(pilares=pilares))
    picos = {p.nome: p for p in ap.picos_por_pavimento(e, res)}
    assert set(picos) == {"A", "B"}
    pa, pb = picos["A"], picos["B"]
    assert (pa.laje_md.valor, pa.laje_md.elemento) == (12.0, "L2")
    assert (pa.pilar_nd.valor, pa.pilar_nd.elemento) == (1200.0, "P3")
    assert (pb.viga_md.valor, pb.viga_vd.valor, pb.viga_md.elemento) == (80.0, 70.0, "V7")
    assert pb.pilar_nd.valor == 500.0 and pb.laje_md.valor is None
    assert [p.nome for p in ap.picos_por_pavimento(e, res)] == ["B", "A"]          # de cima para baixo
    assert ap.picos_por_pavimento(e, None) == []


def test_pagina_sem_processamento_e_criterios():
    from estructo.modelo import Criterio, Projeto
    e, _ = _edificio()
    proj = Projeto(edificios=[e])
    proj.criterios = [Criterio("avaliacao_taxa_preliminar", 95.0), Criterio("avaliacao_semelhanca_minima", 70.0)]
    par = ap.parametros_do_projeto(proj, e)
    assert (par.taxa_preliminar, par.base, par.tolerancia, par.semelhanca_minima) == (95.0, ap.BASES[0], 0.15, 0.70)
    ctx = rr.Contexto(e, None, projeto=proj)
    html = rr.pagina("avaliacao", ctx)
    assert "Avaliação prévia" in html and "Pavimentos semelhantes" in html
    assert "rode o Processamento global" in html
    assert "95,0 kg/m³ ± 15 %" in html
    assert html.count("Semelhante a") == 1 and "75 %" in html
    assert rr.trilha("avaliacao", ctx)[-1] == ("Avaliação prévia", None)
    assert "estructo:avaliacao" in rr.pagina("inicio", ctx)


def test_paredes_e_regioes_de_carga_entram_na_assinatura():
    """Revisão (M4): duas plantas iguais com uma parede a mais sobre a laje não são iguais."""
    from estructo.modelo.elementos import CargaLinearLaje
    e, (a, _b, c, _d) = _edificio()
    assert ap.semelhanca(ap.assinaturas(e, a), ap.assinaturas(e, c))[0] == 1.0
    c.lajes[0].cargas_lineares.append(CargaLinearLaje(pontos=[(1.0, 1.0), (1.0, 3.0)], valor=5.0))
    assert ap.semelhanca(ap.assinaturas(e, a), ap.assinaturas(e, c))[0] == pytest.approx(0.5)   # 2 vigas / 4


def test_taxa_do_pavimento_sem_o_concreto_dos_pilares():
    """Revisão (M1): por pavimento, o aço não tem os pilares e o concreto também não: 1000 kg / (12 − 2) m³ = 100."""
    pav = NS(nome="Tipo", repeticoes=1, aco_total=1000.0, concreto_total=12.0, concreto={"Pilares": 2.0}, area=125.0)
    consumo = NS(pavimentos=[pav], aco=1500.0, concreto=12.0, area=125.0)
    (t,), total = ap.taxas(consumo, ap.Parametros(100.0))
    assert t.taxa == pytest.approx(100.0) and t.desvio == pytest.approx(0.0) and t.situacao == ap.REFERENCIA
    assert total.taxa == pytest.approx(125.0) and total.situacao == ap.AVISO                   # 1500/12 = +25 %
