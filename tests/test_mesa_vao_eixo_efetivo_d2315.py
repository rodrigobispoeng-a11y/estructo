"""VI.11u (D-2315, 15/12/2026): o vão ℓ que dá o «a» da mesa colaborante (NBR 6118, 14.6.2.2: a = ℓ, 0,75·ℓ ou
0,60·ℓ) é medido entre os EIXOS EFETIVOS dos apoios (14.6.2.4: a face menos mín(t/2; 0,3·h)), como o «L» do RELGER do
TQS V26. Obra-padrão, Tipo, V1 vão 2: pilares de 40 cm a 5,00 m de eixo a eixo, h = 0,50, L = 5,00 − 2·(0,20 − 0,15)
= 4,90, a = 0,60·4,90 = 2,94, BCs = 0,15 + 0,294 = 0,44 no RELGER e no .GRE (seção 4, 0,4440). Critério
`portico_mesa_vao_eixo_efetivo` (padrão 1, como o TQS; 0 entre os centros dos apoios).

Conta à mão (mesmo arranjo do `test_mesa_meia_distancia_d1558`): viga 15 × 50 de 12 m entre pilares 40 × 20 (40 cm ao
longo da viga) nas pontas, sem continuidade (a = ℓ), laje de 10 cm entre a V1 e a V2 (b2 = 1,85; critério da meia
distância no padrão 0, só 0,1·a).
- eixos efetivos: a face interna menos mín(0,20; 0,3·0,50 = 0,15) = 0,15 → 0,05 dentro do centro de cada pilar;
- ℓ = 12,00 − 2·0,05 = 11,90; b1 = 0,1·a = 1,19 (entre os centros, 1,20).
Pilar de 2,00 m ao longo da viga (o P6 da V3 da obra-padrão): o eixo efetivo fica 1,00 − 0,15 = 0,85 dentro do centro.
- com P1 de 0,40 e P2 de 2,00 nas pontas: ℓ = 12,00 − 0,05 − 0,85 = 11,10; b1 = 1,11.
"""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio, Pavimento
from estructo.modelo import elementos as el

from test_portico_espacial import _pilar, _projeto, _secao


def _caso(eixo_efetivo=None, largura_p2=0.40):
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    for i, (x, y, b) in enumerate(((0.0, 0.0, 0.40), (12.0, 0.0, largura_p2), (0.0, 2.0, 0.40), (12.0, 2.0, 0.40)),
                                  start=1):
        _pilar(ed, f"P{i}", x, y, b, 0.20, fund, fund)
    va = el.Viga("V1", b=0.15, h=0.50, pontos=[(0.0, 0.0), (12.0, 0.0)])
    cob.vigas += [va, el.Viga("V2", b=0.15, h=0.50, pontos=[(0.0, 2.0), (12.0, 2.0)])]
    cob.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (12.0, 0.0), (12.0, 2.0), (0.0, 2.0)], espessura=0.10))
    # o `_projeto` dos testes do pórtico fixa o critério em 0 (contas entre os centros): aqui vale o padrão
    proj.criterios = [c for c in proj.criterios if c.chave != "portico_mesa_vao_eixo_efetivo"]
    if eixo_efetivo is not None:
        proj.criterios.append(Criterio("portico_mesa_vao_eixo_efetivo", eixo_efetivo, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    assert s.erros == []
    (b,) = s.barras_de(va.id)
    d = dict(_secao(s, b).dimensoes)
    return s, sorted((d["b_esq"], d["b_dir"]))


def test_padrao_entre_eixos_efetivos():
    s, abas = _caso()
    assert abas == pytest.approx([0.0, 1.19])
    assert {p.chave: p.valor for p in s.parametros}["portico_mesa_vao_eixo_efetivo"] == 1.0


def test_desligado_entre_os_centros():
    _s, abas = _caso(0.0)
    assert abas == pytest.approx([0.0, 1.20])


def test_pilar_largo_na_ponta():
    _s, abas = _caso(largura_p2=2.00)
    assert abas == pytest.approx([0.0, 1.11])
