"""D-2046 (OBRA-9, FOR0001.POR do TQS V26 em Modelo VI): a viga entre uma laje maciça e uma treliçada de capa fina
(0,04 < `portico_mesa_capa_minima`) sai RETANGULAR no pórtico, sem a mesa do lado da maciça, como a D-1557 no Modelo IV.
No .POR da OBRA-9 as 82 barras de viga com maciça de um lado e treliçada do outro são retangulares (V211: seção 40,
30 × 40, sem bf), nenhuma em L. Critério `portico_mesa_capa_fina_vi_retangular`, padrão 1.

Caso: o edifício da VI.5b (8 × 8 m, vigas 20 × 50, V6 em y = 4 no Piso 1 entre a L1 maciça de 12 cm e a L2), com a L2
treliçada de capa 0,04. Oráculo à mão:
- critério 1: V6 retangular, I = 0,20·0,50³/12 = 2,08333E-3 m⁴;
- critério 0: V6 em L, só a mesa da L1 (b1 = 0,1·8 = 0,80, hf = 0,12), igual à viga de borda da VI.5b:
  A = 0,100 + 0,096 = 0,196; ȳ = (0,100·0,25 + 0,096·0,06)/0,196 = 0,156939;
  I = 2,08333E-3 + 0,100·0,093061² + 0,8·0,12³/12 + 0,096·0,096939² = 3,9667E-3 m⁴.
"""
import pytest

from estructo.analitico import cargas, portico
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from estructo.modelo.elementos import FormaNervura

from test_vi5b_mesa_macica import _edificio


def _v6(criterio=None):
    proj, ed = _edificio("VI")
    piso = ed.pavimentos[1]
    l2 = next(lj for lj in piso.lajes if lj.nome == "L2")
    l2.tipo, l2.espessura = "Treliçada", 0.16
    l2.nervura = el.NervuraLaje(FormaNervura("TR12", "Teste", "unidirecional", 0.12, 0.42, 0.30, 0.33), 0.04, 0.0, 0.0)
    if criterio is not None:
        proj.criterios.append(Criterio("portico_mesa_capa_fina_vi_retangular", criterio, "edifício", ed.id))
    v6 = next(v for v in piso.vigas if v.nome == "V6")
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    secoes = {x.id: x for x in s.secoes}
    return {round(secoes[b.secao_id].iy, 9) for b in s.barras
            if b.tipo == "portico" and b.origem[0].elemento_id == v6.id}, s


def test_v6_entre_macica_e_trelicada_retangular_por_padrao():
    iy, s = _v6()
    assert len(iy) == 1
    assert next(iter(iy)) == pytest.approx(0.2 * 0.5 ** 3 / 12, rel=1e-6)
    assert any(d.codigo == "K2-MESA-TIPO" and "D-2046" in d.mensagem for d in s.diagnosticos)


def test_criterio_zero_mantem_a_mesa_da_macica():
    iy, _s = _v6(0.0)
    assert len(iy) == 1
    assert next(iter(iy)) == pytest.approx(3.9667e-3, rel=1e-4)
