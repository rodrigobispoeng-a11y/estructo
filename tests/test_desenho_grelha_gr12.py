"""GR.12: rótulos de carga das vigas no desenho da grelha como o TQS.

Oráculo: GRE0004 (Piso 2) e GRE0005 (Tipo) do EST-OBRA-PADRAO (TQS V26, 13/12/2026), lidos com `tqs.dwg_para_dxf` (os
arquivos do TQS não entram no repositório; os valores medidos estão escritos aqui):
- o valor sempre com duas casas: «.50(3)» (alvenaria de 0,50 tf/m, caso 3), não «.5(3)»;
- a viga é desenhada e rotulada por trecho entre os encontros com outras vigas e os apoios: na V1 do Tipo (y = 0) o
  TQS parte em x = 7,5 (onde chega a V9) e põe «.69» em (6,2; .0125) e (8,65; .0125), «.19(2)» em (6,125; .075) e
  (8,575; .075), «.50(3)» em (6,125; .1375) e (8,575; .1375); a V5 do Tipo (y = 5) parte no P16 em x = 7,5.
Na comparação completa (`tools/bench/comparar_desenho_grelha.py obra-padrao`), as linhas das vigas do Tipo, Piso 2 e
Cobertura saem iguais às do TQS em quantidade e comprimento por nível.
"""
import pytest

from estructo.analitico import desenho_grelha as dg


def test_valor_da_carga_com_duas_casas():
    assert [dg.numero_carga(v) for v in (0.5, 0.3, 1.95, 0.188, 0.69, 34.5)] == \
        [".50", ".30", "1.95", ".19", ".69", "34.50"]


@pytest.fixture(scope="module")
def obra():
    from tools.obra_padrao_tqs import projeto_padrao
    proj = projeto_padrao()
    return proj, proj.edificios[0]


def _desenho(obra, planta):
    proj, ed = obra
    pav = next(p for p in ed.pavimentos if p.nome == planta)
    return dg.desenho_do_pavimento(proj, ed, pav.id)


def test_v1_do_tipo_partida_na_v9_como_o_gre0005(obra):
    d = _desenho(obra, "Tipo")
    rotulos = sorted((t.texto, round(t.p[0], 4), round(t.p[1], 4)) for t in d.textos
                     if t.nivel == dg.N_CARGA_VIGA and abs(t.p[1]) < 0.2 and 4 < t.p[0] < 11)
    assert rotulos == [(".19(2)", 6.125, 0.075), (".19(2)", 8.575, 0.075), (".50(3)", 6.125, 0.1375),
                       (".50(3)", 8.575, 0.1375), (".69", 6.2, 0.0125), (".69", 8.65, 0.0125)]
    v5 = sorted((round(ln.a[0], 3), round(ln.b[0], 3)) for ln in d.linhas
                if ln.nivel in (4, 5, 6) and abs(ln.a[1] - 5.0) < 1e-6 and abs(ln.b[1] - 5.0) < 1e-6)
    assert (5.0, 7.5) in v5 and (7.5, 10.0) in v5


def test_piso_2_alvenaria_com_duas_casas(obra):
    d = _desenho(obra, "Piso 2")
    textos = [t.texto for t in d.textos if t.nivel == dg.N_CARGA_VIGA]
    assert textos.count(".50(3)") == 14 and ".5(3)" not in textos
