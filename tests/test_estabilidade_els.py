"""S.11d: deslocamentos horizontais no ELS pelo vento (NBR 6118:2023, 13.3, Tabela 13.3: topo H/1700, entre pavimentos
hi/850, combinação frequente com ψ1 = 0,3 do vento, Tabela 11.2).

Oráculo 1: IBRACON, Estruturas de Concreto Armado, vol. 2 (2024), cap. B12, 12.7.7 (Exemplo 1, p. 205–206), Tabelas
12.4 (X) e 12.5 (Y). Cotas 2,7, 5,4, 8,1 e 10,8 m (as desta seção; a 12.7.6 usa 2,8 m por piso), deslocamentos d do
pórtico com 0,3·vento (FTOOL, inércia bruta, Ecs), diferenças entre pisos impressas e limites H/1700 = 10,8/1700 e
h/850 = 2,7/850 = 0,003176 m. Todos os pisos «ok».
- X: d = 0,0007, 0,0014, 0,0020, 0,0024; entre pisos 0,0007, 0,0007, 0,0006, 0,0004.
- Y: d = 0,0007, 0,0014, 0,0016, 0,0020; entre pisos 0,0007, 0,0007, 0,0002, 0,0004.
- O texto de 12.7.7.1 diz «0,0027 m» no topo em X, mas a tabela dá 0,0024 na cota 10,8 (deslize; o teste usa a tabela).
  Em 12.7.7.2 o texto diz «0,0026 m» no topo em Y e a Tabela 12.5 dá 0,0020 (outro deslize; vale a tabela).
  O livro arredonda H/1700 a 0,0064 m; a conta dá 0,006353.

Oráculo 2 (à mão): pilar em balanço 20 × 40, C30, pisos a 3 e 6 m (`test_estabilidade_alfa._balanco`), forças F3 = 8 e
F6 = 5 kN em X nos nós dos pisos. ELS: inércia bruta (conjunto ELS, sem os redutores de 15.7.3) e E = Ecs
(critério `els_fator_modulo`, padrão 1, hipótese D-371): Ecs = 0,875·5600·√30 = 26 838,40 MPa (8.2.8);
I = 0,40·0,20³/12 = 2,6667e-4 m⁴; EI = 7156,91 kN·m². Viga em balanço com força F a uma altura a (Timoshenko & Gere,
Mechanics of Materials): u(z) = F·z²·(3a − z)/(6EI) para z ≤ a e u(z) = F·a²·(3z − a)/(6EI) para z ≥ a.
- u3 = 0,3·[8·27/(3EI) + 5·9·(18 − 3)/(6EI)] = 0,3·(72 + 112,5)/EI = 55,35/7156,91 = 0,0077338 m
- u6 = 0,3·[8·9·(18 − 3)/(6EI) + 5·216/(3EI)] = 0,3·(180 + 360)/EI = 162/7156,91 = 0,022635 m
- A base do pilar tem a mola horizontal padrão do pórtico (critério `portico_mola_base_horizontal`, 500 000 kN/m, sem
  mola de rotação): translação rígida u0 = 0,3·(8 + 5)/500 000 = 7,8e-6 m, somada aos dois pisos (o deslocamento do
  piso é o absoluto, conservador; o relativo do 1º piso é sobre a base).
- entre pisos: 0,0077338 e 0,014902, acima do limite 3/850 = 0,0035294; topo 0,022635 acima de 6/1700 = 0,0035294 (o
  pilar isolado é flexível: nada passa, o que também testa o «não ok»).
"""
import math
from dataclasses import replace

import pytest

from estructo.analitico import cargas, portico
from estructo.analitico import contrato as ct
from estructo.analitico import estabilidade as es
from estructo.fundacoes.blocos import cargas as cb
from test_estabilidade_alfa import _balanco

pytestmark = pytest.mark.usefixtures("servico_modulo_norma_antes_d2603")          # D-2603
COTAS = (2.7, 5.4, 8.1, 10.8)


@pytest.mark.norma("NBR 6118", "13.3")
@pytest.mark.parametrize("d, entre", [((0.0007, 0.0014, 0.0020, 0.0024), (0.0007, 0.0007, 0.0006, 0.0004)),
                                      ((0.0007, 0.0014, 0.0016, 0.0020), (0.0007, 0.0007, 0.0002, 0.0004))])
def test_ibracon_exemplo_1_deslocamentos(d, entre):
    v = es.verificar_deslocamentos(COTAS, d)
    assert [p.relativo for p in v.pisos] == pytest.approx(entre, abs=1e-9)
    assert [p.limite for p in v.pisos] == pytest.approx([0.003176] * 4, abs=1e-6)
    assert all(p.ok for p in v.pisos)
    assert v.htot == pytest.approx(10.8)
    assert v.limite_topo == pytest.approx(10.8 / 1700)
    assert round(v.limite_topo, 4) == 0.0064                          # o valor impresso no livro
    assert v.topo == pytest.approx(d[-1]) and v.ok_topo and v.ok


def test_verificar_bordas():
    v = es.verificar_deslocamentos([3.0, 6.0], [0.004, 0.0045], z0=0.0)
    assert [p.ok for p in v.pisos] == [False, True]                   # 0,004 > 3/850 = 0,00353
    assert not v.ok_topo and not v.ok                                  # 0,0045 > 6/1700
    assert es.verificar_deslocamentos([3.0], [-0.001]).pisos[0].relativo == pytest.approx(-0.001)
    assert es.verificar_deslocamentos([3.0], [-0.004]).pisos[0].ok is False      # o módulo é o que conta
    # último nível pequeno (caixa d'água) que desloca menos que o de baixo: vale o maior (D-371)
    v = es.verificar_deslocamentos([3.0, 6.0, 8.0], [0.002, 0.005, 0.004])
    assert v.topo == pytest.approx(0.005) and v.limite_topo == pytest.approx(8.0 / 1700) and not v.ok_topo   # 0,005 > 0,0047
    with pytest.raises(ValueError):
        es.verificar_deslocamentos([3.0, 6.0], [0.0])
    with pytest.raises(ValueError):
        es.verificar_deslocamentos([3.0, 3.0], [0.0, 0.0])


def _modelo():
    proj, ed = _balanco()
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    nos = {round(n.z, 6): n.id for n in s.nos}
    casos = (ct.CasoAnalise("Vento 0°", "ELU_horizontal", "teste", tipo=cb.VENTO),)
    nodais = tuple(ct.CargaNodal(f"F{z:g}", "Vento 0°", nos[z], (f, 0.0, 0.0), (0.0, 0.0, 0.0), ())
                   for z, f in ((3.0, 8.0), (6.0, 5.0)))
    return ct.com_hash(replace(s, casos=casos, cargas=(), cargas_concentradas=(), cargas_nodais=nodais))


ECS = 0.875 * 5600.0 * math.sqrt(30.0) * 1000.0           # kN/m²
EI = ECS * 0.40 * 0.20 ** 3 / 12.0


@pytest.mark.norma("NBR 6118", "13.3")
def test_balanco_a_mao():
    assert EI == pytest.approx(7156.91, rel=1e-5)
    u3, u6 = 0.3 * (8 * 27 / 3 + 5 * 9 * 15 / 6) / EI, 0.3 * (8 * 9 * 15 / 6 + 5 * 216 / 3) / EI
    assert (u3, u6) == pytest.approx((0.0077338, 0.022635), rel=1e-4)
    u0 = 0.3 * 13.0 / 500000.0
    s = _modelo()
    r = es.deslocamentos_els(s, "Vento 0°", (1.0, 0.0), z0=0.0)
    assert (r.caso, r.psi1, r.fator_modulo) == ("Vento 0°", pytest.approx(0.3), pytest.approx(1.0))
    assert [p.cota for p in r.verificacao.pisos] == pytest.approx([3.0, 6.0])
    assert [p.deslocamento for p in r.verificacao.pisos] == pytest.approx([u3 + u0, u6 + u0], rel=1e-6)
    assert [p.relativo for p in r.verificacao.pisos] == pytest.approx([u3, u6 - u3], rel=1e-6)
    assert [p.limite for p in r.verificacao.pisos] == pytest.approx([3 / 850, 3 / 850])
    assert r.verificacao.limite_topo == pytest.approx(6 / 1700)
    assert not r.verificacao.ok
    # o módulo do pórtico (1,1·Ecs) pelo critério: deslocamentos 1/1,1
    r11 = es.deslocamentos_els(s, "Vento 0°", (1.0, 0.0), z0=0.0, fator_modulo=1.1)
    assert r11.verificacao.topo == pytest.approx(u6 / 1.1 + u0, rel=1e-6)          # a mola não muda com o E
    # ψ1 de outra tabela
    assert es.deslocamentos_els(s, "Vento 0°", (1.0, 0.0), z0=0.0, psi1=1.0).verificacao.topo == \
        pytest.approx((u6 + u0) / 0.3, rel=1e-6)


def test_relatorio_do_edificio_tem_os_deslocamentos():
    proj, ed = _balanco()
    rel = es.do_edificio(proj, ed)
    [d] = rel.deslocamentos
    assert d.caso == "Vento 0°" and d.psi1 == pytest.approx(0.3) and d.fator_modulo == pytest.approx(1.0)
    assert [p.cota for p in d.verificacao.pisos] == pytest.approx([3.0, 6.0])
    assert d.verificacao.topo > 0.0


def test_explicacao():
    r = es.deslocamentos_els(_modelo(), "Vento 0°", (1.0, 0.0), z0=0.0)
    textos = [n.texto for n in es.explicar_deslocamentos(r).percorrer()]
    assert textos[0] == "Deslocamentos de serviço do Vento 0° (13.3, Tabela 13.3): NÃO atende"
    assert any("Tabela 11.2" in t for t in textos) and any("E = 1·Ecs" in t for t in textos)
    assert any(t.startswith("Topo: d = 2,264 cm") and "EXCEDE" in t for t in textos)
    assert any(t.startswith("3 m: hi = 3 m") and "limite hi/850 = 0,353 cm → EXCEDE" in t for t in textos)
