"""GR.11: o apoio elástico das lajes nos pilares (G11) desenhado como no GRE####.DWG do TQS.

Oráculo: os GRE0003 (Transição), GRE0004 (Piso 2), GRE0005 (Tipo) e GRE0006 (Cobertura) do EST-OBRA-PADRAO (TQS V26,
13/12/2026, a mesma rodada das validações da obra-padrão), lidos com `tqs.dwg_r10` e `tqs.dwg_para_dxf` (os arquivos do
TQS não entram no repositório; os valores medidos estão escritos aqui):
- o nó do G11 fica d/2 para dentro da face do pilar, ligado ao nó da face por uma barra rígida no nível 237 com o texto
  «S1M2» no nível 233 (Tipo: linha (.1; 4,2) → (.01; 4,2), texto em (.0992; 4,1992) a 180°, h .00833);
- o texto «ELA d/b/H/rot/z» de h .0125 a .0125 à direita e abaixo do nó: (.0225; 4,1875) com o nó em (.01; 4,2);
- o divisor da rotação no texto já vem dividido pelos lances: «ELA.18/.35/3/2/4» no Tipo (pilar continua acima),
  «ELA.15/.35/3/4/4» na Cobertura (sem lance acima), com o divisor 4 do critério;
- até três casas: «ELA.225/.35/3/2/4» (Transição), «ELA.195/.025/3/2/4» e «ELA.3/.372/3/2/4» (Piso 2).
Na comparação completa (ferramenta `tools/bench/comparar_desenho_grelha.py`), os 234 textos ELA/S1M2 e as 117 rígidas
dos quatro pavimentos saem iguais aos do TQS, posição a posição.
"""
import math
from types import SimpleNamespace as NS

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import desenho_grelha as dg


def test_texto_ela_com_tres_casas_como_o_tqs():
    assert dg.texto_ela(0.225, 0.35, 3.0, 2.0, 4.0) == "ELA.225/.35/3/2/4"
    assert dg.texto_ela(0.195, 0.025, 3.0, 2.0, 4.0) == "ELA.195/.025/3/2/4"
    assert dg.texto_ela(0.3, 0.372, 3.0, 2.0, 4.0) == "ELA.3/.372/3/2/4"


def _snap(medidas, rigida=False):
    nos = [NS(id=k, x=x, y=y) for k, (x, y) in {"F": (0.1, 4.2), "G": (4.99, 4.2), "E": (0.01, 4.2)}.items()]
    laje = ct.SecaoAnalitica("L", "Retangular", 0.04, 1e-4, 1e-4, 0, 0, 1e-4, False, (("b", 0.35), ("h", 0.12)))
    barras = [ct.BarraAnalitica("l", "grelha_laje", "F", "G", (0, 0, 1), "L", "C30", "eb", (False,) * 6,
                                (False,) * 6, None, None, None, None, (("grelha", (1, 1, 1, 1 / 6)),), "", (),
                                largura_tributaria=0.35)]
    no_apoio = "F"
    if rigida:                                   # o modelo já com a rígida até o nó de dentro (GR.2)
        barras.append(ct.BarraAnalitica("r", "elo_rigido", "E", "F", (0, 0, 1), "", "", "eb", (False,) * 6,
                                        (False,) * 6, None, None, None, None, (), "", ()))
        no_apoio = "E"
    origem = (ct.OrigemAnalitica("P1", 0, "apoio", None, 1, 1, "apoio_laje_grelha"),)
    regra = ct.MolaLigacao("G11", 1.0, 4.0, redmol_z=4.0, medidas_g11=medidas)
    vinc = [ct.Vinculo("V1", no_apoio, (False,) * 6, (), "", True, origem, regra)]
    return NS(nos=nos, secoes=[laje], barras=barras, casos=[], cargas=[], vinculos=vinc)


def _textos(d):
    return sorted((t.nivel, t.texto, round(t.p[0], 4), round(t.p[1], 4), round(t.altura, 5),
                   round(math.degrees(t.angulo)) % 360) for t in d.textos if t.texto in ("S1M2",) or
                  t.texto.startswith("ELA"))


def test_rigida_s1m2_e_ela_no_meio_do_pilar_ficticio_como_o_gre0005():
    d = dg.montar(_snap(((-1.0, 0.0, 0.35, 0.18, 3.0, 2.0, 4.0),)))
    assert [(ln.a, tuple(round(v, 6) for v in ln.b)) for ln in d.linhas if ln.nivel == dg.N_RIGIDA_LAJE] == \
        [((0.1, 4.2), (0.01, 4.2))]
    assert _textos(d) == [(dg.N_LAJE, "S1M2", 0.0992, 4.1992, 0.00833, 180),
                          (dg.N_ELA, "ELA.18/.35/3/2/4", 0.0225, 4.1875, 0.0125, 0)]
    ela = [ln for ln in d.linhas if ln.nivel == dg.N_ELA]
    assert ela and all(math.dist(ln.a, (0.01, 4.2)) < 0.1 for ln in ela)          # o bloco no nó de dentro


def test_canto_reentrante_tem_duas_rigidas_e_dois_ela():
    d = dg.montar(_snap(((-1.0, 0.0, 0.35, 0.18, 3.0, 2.0, 4.0), (0.0, 1.0, 0.35, 0.18, 3.0, 2.0, 4.0))))
    rig = sorted((ln.a, tuple(round(v, 6) for v in ln.b)) for ln in d.linhas if ln.nivel == dg.N_RIGIDA_LAJE)
    assert rig == [((0.1, 4.2), (0.01, 4.2)), ((0.1, 4.2), (0.1, 4.29))]
    assert sum(t.texto == "ELA.18/.35/3/2/4" for t in d.textos) == 2


def test_modelo_com_a_rigida_desenha_so_o_ela_no_apoio():
    d = dg.montar(_snap(((-1.0, 0.0, 0.35, 0.18, 3.0, 2.0, 4.0),), rigida=True))
    assert len([ln for ln in d.linhas if ln.nivel == dg.N_RIGIDA_LAJE]) == 1           # só a do modelo
    assert (dg.N_ELA, "ELA.18/.35/3/2/4", 0.0225, 4.1875, 0.0125, 0) in _textos(d)


def test_medidas_fora_do_hash():
    regra = ct.MolaLigacao("G11", 1.0, 4.0, redmol_z=4.0, coeficientes=(("UZ", "UZ", 1.0),))
    com = ct.MolaLigacao("G11", 1.0, 4.0, redmol_z=4.0, coeficientes=(("UZ", "UZ", 1.0),),
                         medidas_g11=((1.0, 0.0, 0.35, 0.18, 3.0, 2.0, 4.0),))
    assert ct._canonico_direto(regra) == ct._canonico_direto(com)
    assert ct._canonico(ct.asdict(regra)) == ct._canonico(ct.asdict(com))


@pytest.mark.parametrize("planta,esperado", [("Tipo", ("ELA.18/.35/3/2/4", 31)),
                                             ("Cobertura", ("ELA.15/.35/3/4/4", 31))])
def test_obra_padrao_ela_como_o_tqs(planta, esperado):
    """O gerador da grelha guarda as medidas: no Tipo e na Cobertura da obra-padrão todos os 31 ELA do TQS."""
    from estructo.analitico import grelha
    from tools.obra_padrao_tqs import projeto_padrao
    proj = projeto_padrao()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == planta)
    d = dg.montar(grelha.gerar(proj, ed, pav.id))
    ela = [t.texto for t in d.textos if t.texto.startswith("ELA")]
    assert (ela[0], len(ela)) == esperado and set(ela) == {esperado[0]}
    assert sum(1 for t in d.textos if t.texto == "S1M2") == 31
