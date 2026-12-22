"""D-1816 (11/12/2026, OBRA-9 e OBRA-10): no pórtico do Modelo VI a viga flete no plano do piso com a inércia da alma
retangular, h·bw³/12, integral (sem a redução de 15.7.3 e sem o diafragma P16).

Oráculo: o pórtico do TQS V22 em Modelo VI de duas obras (ESPACIAL/FOR0001.POR e .RSX, caso «Todas permanentes e
acidentais dos pavimentos - VTN», pasta privada). Para cada barra de viga sem offset, pela equação da barra no plano,
    M_i = 2·E·I/L·(2·θ_i + θ_j − 3·ψ),
com os giros θ (rz) dos nós e a rotação da corda ψ do .RSX e o momento M_i (Mz local) da mesma barra, I/(h·bw³/12) dá
1,000 em 123 barras da OBRA-9 (E = 3,067·10⁶ tf/m² do campo MATERIAIS) e em 76 da OBRA-10, inclusive nas seções que
o .POR marca com o «10» da inércia lateral fixa (P16): 19/100 da Cobertura da OBRA-9, barra 1061, M = 0,909 tf·m,
Δθ = 0,249 mrad em 0,515 m → I = 5,72·10⁻⁴ m⁴ = 1,00 × 5,716·10⁻⁴. No Modelo IV (OBRA-2, TQS V22) as mesmas seções
marcadas ficam com 10,0 m⁴ (razão 10,00 em 10 barras): lá vale o P16, e por isso o padrão é «pelo modelo».

Caso de teste: Fundação 0, Piso 1 a 3 m. P1 (0; 0) e P2 (6; 0), 20 × 20. VA (0; 0)–(6; 0), 19 × 50. À mão:
    Iz da alma = 0,50 × 0,19³/12 = 2,857917·10⁻⁴ m⁴, igual em ELS e ELU (sem o 0,4 das vigas).
"""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

IZ_MAO = 0.50 * 0.19 ** 3 / 12


def _gerar(modelo: str, modo: float | None, sem_laje_alma: float = 0.0):
    ed = Edificio("D-1816", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    ed.modelo_estrutural = modelo
    fund = ed.pavimentos[0]
    for nome, x in (("P1", 0.0), ("P2", 6.0)):
        p = el.Pilar(nome, x=x, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.20
        ed.pilares.append(p)
    ed.pavimentos[1].vigas.append(el.Viga("VA", b=0.19, h=0.50, pontos=[(0.0, 0.0), (6.0, 0.0)]))
    crit = [] if modo is None else [Criterio("portico_inercia_lateral_vigas", modo, "edifício", ed.id)]
    # D-2012: a viga sem laje do Modelo IV com a alma inteira é critério à parte; aqui fica em 0 (a regra da D-1936)
    crit.append(Criterio("portico_inercia_lateral_sem_laje_alma", sem_laje_alma, "edifício", ed.id))
    return portico.gerar(Projeto(edificios=[ed], criterios=crit), ed)


def _iz_efetivo(snap):
    secoes = {s.id: s for s in snap.secoes}
    barras = [b for b in snap.barras if b.origem and b.origem[0].motivo == "trecho_viga"]
    assert barras
    saida = set()
    for b in barras:
        for _conjunto, (_fa, _fy, fz, _fj) in b.modificadores:
            saida.add(round(secoes[b.secao_id].iz * fz, 12))
    return saida


def test_vi_inercia_lateral_da_alma_sem_reducao():
    assert sorted(_iz_efetivo(_gerar("VI", None))) == pytest.approx([IZ_MAO], rel=1e-9)


def test_iv_pelo_modelo_mantem_a_regra_antiga():
    assert _iz_efetivo(_gerar("IV", None)) == _iz_efetivo(_gerar("VI", 0.0))
    # sem laje e sem o P16, o ELU reduz a inércia lateral com a das vigas (0,4, NBR 6118 15.7.3)
    assert any(abs(v - 0.4 * IZ_MAO) < 1e-12 for v in _iz_efetivo(_gerar("IV", None)))


def test_forcar_alma_no_iv():
    assert sorted(_iz_efetivo(_gerar("IV", 1.0))) == pytest.approx([IZ_MAO], rel=1e-9)


def test_iv_sem_laje_alma_inteira_d2012():
    """D-2012 (VI.10d8i, OBRA-4 no Modelo IV, FOR0001.POR/.RSX do TQS V26): viga sem laje tem I3 = 0 no .POR e o TQS usa
    a alma inteira h·bw³/12, sem o 0,4 do ELU; com o critério (padrão 1) o Modelo IV dá IZ_MAO em ELS e ELU."""
    assert sorted(_iz_efetivo(_gerar("IV", None, 1.0))) == pytest.approx([IZ_MAO], rel=1e-9)
