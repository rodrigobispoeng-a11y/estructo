"""K.3d3a: catálogo de fôrmas de laje nervurada e treliçada (decisão do Eng. Rodrigo em 12/11/2026: geometria por
catálogo de formas, como o TQS). Só a estrutura e a geometria da nervura; as fôrmas do catálogo (dimensões de
fabricante) entram quando o Eng. Rodrigo mandar a lista, sem valor inventado aqui.

Oráculo da seção T de uma nervura, por um método diferente do código (momentos em relação à base, por integração da
largura b(z) à mão, depois translação ao centroide): intereixo 0,60, vazio de 0,50 embaixo e 0,40 em cima, fôrma de
0,20, capa de 0,05. Nervura: 0,10 embaixo e 0,20 em cima.
"""
import pytest

from estructo.modelo.formas_nervura import FormaNervura, secao_da_nervura, validar_forma

E, A_INF, A_SUP, HF, HC = 0.60, 0.50, 0.40, 0.20, 0.05


def _forma(**kw):
    dados = dict(nome="Teste 60", fabricante="genérico", tipo="bidirecional", altura=HF,
                 intereixo_x=E, vazio_inferior_x=A_INF, vazio_superior_x=A_SUP,
                 intereixo_y=E, vazio_inferior_y=A_INF, vazio_superior_y=A_SUP)
    dados.update(kw)
    return FormaNervura(**dados)


def test_secao_t_da_nervura_por_momentos_na_base():
    b1, b2 = E - A_INF, E - A_SUP                      # 0,10 e 0,20
    # trapézio b(z) = b1 + (b2 − b1) z / HF, z de 0 a HF
    area_t = (b1 + b2) / 2 * HF                         # 0,03
    s_t = b1 * HF ** 2 / 2 + (b2 - b1) * HF ** 2 / 3    # ∫ b z dz = 0,0033333
    i_t = b1 * HF ** 3 / 3 + (b2 - b1) * HF ** 3 / 4    # ∫ b z² dz = 4,6667e-4
    # capa: retângulo E × HC de HF a HF + HC
    area_c = E * HC                                     # 0,03
    s_c = E * ((HF + HC) ** 2 - HF ** 2) / 2            # 0,00675
    i_c = E * ((HF + HC) ** 3 - HF ** 3) / 3            # 1,525e-3
    area = area_t + area_c                              # 0,06
    zc = (s_t + s_c) / area                             # 0,1680556
    inercia = i_t + i_c - area * zc ** 2                # ≈ 2,9711e-4 (Steiner às avessas)
    s = secao_da_nervura(_forma(), "x", capa=HC)
    assert s.bw_inferior == pytest.approx(0.10) and s.bw_superior == pytest.approx(0.20)
    assert s.bw_medio == pytest.approx(0.15)
    assert s.altura_total == pytest.approx(0.25) and s.largura_mesa == pytest.approx(E)
    assert s.area == pytest.approx(area, rel=1e-12)
    assert s.centroide == pytest.approx(zc, rel=1e-12)
    assert s.inercia == pytest.approx(inercia, rel=1e-12)
    assert s.inercia == pytest.approx(2.97107e-4, rel=1e-5)
    assert s.area_por_metro == pytest.approx(area / E) and s.inercia_por_metro == pytest.approx(inercia / E)


def test_direcao_y_usa_as_medidas_de_y():
    f = _forma(intereixo_y=0.80, vazio_inferior_y=0.70, vazio_superior_y=0.60)
    s = secao_da_nervura(f, "y", capa=HC)
    assert (s.bw_inferior, s.bw_superior, s.largura_mesa) == pytest.approx((0.10, 0.20, 0.80))


def test_unidirecional_so_tem_nervura_numa_direcao():
    """Treliçada (ou nervurada numa direção): nervura em x; em y não há nervura (só a capa, sem seção T)."""
    f = _forma(tipo="unidirecional", intereixo_y=0.0, vazio_inferior_y=0.0, vazio_superior_y=0.0)
    assert validar_forma(f) == []
    assert secao_da_nervura(f, "x", capa=HC) is not None
    assert secao_da_nervura(f, "y", capa=HC) is None


@pytest.mark.parametrize("campo,valor,trecho", [
    ("altura", 0.0, "altura"),
    ("vazio_inferior_x", 0.65, "nervura"),               # vazio maior que o intereixo: nervura negativa
    ("vazio_superior_x", 0.60, "nervura"),               # nervura de largura zero em cima
    ("tipo", "triangular", "tipo"),
    ("intereixo_y", 0.0, "intereixo"),                   # bidirecional sem a direção y
])
def test_validacao_das_formas(campo, valor, trecho):
    erros = validar_forma(_forma(**{campo: valor}))
    assert erros and any(trecho in e for e in erros)


def test_capa_invalida_e_forma_invalida():
    with pytest.raises(ValueError):
        secao_da_nervura(_forma(), "x", capa=0.0)
    with pytest.raises(ValueError, match="nervura"):
        secao_da_nervura(_forma(vazio_inferior_x=0.60, vazio_superior_x=0.60), "x", capa=HC)
