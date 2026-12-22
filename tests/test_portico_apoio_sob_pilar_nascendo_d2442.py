"""D-2442 (VI.11d2g, 22/12/2026): a viga que termina sobre a viga de transição no ponto em que um pilar nasce nela se
apoia na de baixo; o vão não vira balanço na mesa colaborante (NBR 6118, 14.6.2.2).

Achado na EST-OP-TRANS-5 (FOR0001.POR do TQS V25, Transição): a V8 (20 × 60, x = 18) vai do encontro com a V1, onde o
P4 nasce, ao P9 e ao P14. No .POR o vão 1 tem a seção 16, bf = 1,067 = 0,20 + 2·0,4335 (b1 = 0,1·a, a = 0,75·ℓ,
ℓ = 5,78 entre os eixos efetivos), igual ao vão 2; o Estructo dava 1,20 de cada lado (a = 2·ℓ, balanço), Iy 3,15 vezes
o do TQS, e o P9 do 1º lance saía 17 % acima. Critério `portico_apoio_em_viga_sob_pilar_nascendo` (1, como o TQS).

Conta à mão: VT (30 × 100, y = 0) de x = 0 a 12 entre P1 e P3; PN (20 × 20) nasce na VT em (6; 0); V8 (20 × 50) de
(6; 0) ao PM (40 × 40) em (6; 6); laje de 12 cm só do lado x > 6, com bordo livre em x = 12 (b4 = 5,90, não limita).
- apoio na VT (estação do PN, 20 cm ao longo da V8): eixo efetivo = 0,10 − mín(0,10; 0,3·0,50) = 0,00;
- apoio no PM: face em 5,80, eixo efetivo = 5,80 + mín(0,20; 0,15) = 5,95;
- ℓ = 5,95, sem continuidade (as duas pontas são as da viga): a = ℓ, b1 = 0,1·5,95 = 0,595;
- sem o apoio (balanço do PM até a ponta): a = 2·6,00 = 12,00, b1 = 1,20.
"""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from tests.test_grelha_pavimento import _pilar


def _abas(ligado=None):
    ed = Edificio("Transição", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                          Pavimento("Transição", 3.0, 3.0, "Tipo"),
                                                          Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, tra, _cob = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, fund, fund, b=0.30, h=0.30)
    _pilar(ed, "P3", 12.0, 0.0, fund, fund, b=0.30, h=0.30)
    _pilar(ed, "PM", 6.0, 6.0, fund, fund, b=0.40, h=0.40)
    _pilar(ed, "PN", 6.0, 0.0, tra, tra, b=0.20, h=0.20, nasce_em="Viga")
    v8 = el.Viga("V8", b=0.20, h=0.50, pontos=[(6.0, 0.0), (6.0, 6.0)])
    tra.vigas += [el.Viga("VT", b=0.30, h=1.00, pontos=[(0.0, 0.0), (12.0, 0.0)]), v8]
    tra.lajes.append(el.Laje("L1", contorno=[(6.0, 0.0), (12.0, 0.0), (12.0, 6.0), (6.0, 6.0)], espessura=0.12))
    if ligado is not None:
        proj.criterios.append(Criterio("portico_apoio_em_viga_sob_pilar_nascendo", ligado, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    assert s.erros == []
    abas = set()
    for b in s.barras_de(v8.id):
        d = dict(next(x for x in s.secoes if x.id == b.secao_id).dimensoes)
        abas.add(round(d.get("b_esq", 0.0) + d.get("b_dir", 0.0), 6))
    return s, sorted(abas)


def test_padrao_apoiada_na_viga_de_baixo():
    s, abas = _abas()
    assert abas == pytest.approx([0.595])
    assert {p.chave: p.valor for p in s.parametros}["portico_apoio_em_viga_sob_pilar_nascendo"] == 1.0


def test_desligado_balanco_como_antes():
    _s, abas = _abas(0.0)
    assert abas == pytest.approx([1.20])
