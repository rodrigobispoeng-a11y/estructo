"""VI.11z20 (D-2352): no pórtico a ponta da viga apoiada em outra viga fica ligada, sem rótula, como o TQS V26.

Obra-padrão, Tipo: a V10 apoiada na V5 tem no VGESFS do TQS Mk −0,61 kN·m (mín) e −0,42 (máx) na ponta; com a rótula
do giro (D-51/D-1930) o Estructo dava 0. A grelha já liga a ponta (D-2302); o critério `portico_viga_apoiada_continua`
(padrão 1) faz o mesmo no pórtico. Só conectividade, sem solver: oráculo escrito à mão (liberações da barra).
"""
from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

LIVRE = (False,) * 6
ROTULA_Y = (False, False, False, False, True, False)


def _pilar(ed, nome, x, y, nasce):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=nasce.id, morre_pavimento_id=nasce.id)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.20
    ed.pilares.append(p)


def _liberacao_no_encontro(continua=None):
    """V1 (0;0)→(5;0) nos pilares P1 e P2; VB (2,5;0)→(2,5;4) apoiada na V1 (apoio declarado) e no P3."""
    ed = Edificio("Pórtico", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                        Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    crit = [] if continua is None else [Criterio("portico_viga_apoiada_continua", continua, "edifício", ed.id)]
    proj = Projeto(edificios=[ed], criterios=crit)
    fund, cob = ed.pavimentos
    for nome, x, y in (("P1", 0.0, 0.0), ("P2", 5.0, 0.0), ("P3", 2.5, 4.0)):
        _pilar(ed, nome, x, y, fund)
    v1 = el.Viga("V1", b=0.30, h=0.70, pontos=[(0.0, 0.0), (5.0, 0.0)])
    vb = el.Viga("VB", b=0.15, h=0.50, pontos=[(2.5, 0.0), (2.5, 4.0)], apoios=[v1.id])
    cob.vigas += [v1, vb]
    s = portico.gerar(proj, ed)
    assert s.erros == []

    def no_encontro(n):
        return (round(s.no(n).x, 6), round(s.no(n).y, 6)) == (2.5, 0.0)
    (b,) = [x for x in s.barras_de(vb.id) if x.tipo == "portico" and (no_encontro(x.no_i) or no_encontro(x.no_j))]
    return b.liberacoes_i if no_encontro(b.no_i) else b.liberacoes_j


def test_padrao_liga_a_ponta_apoiada_em_viga_como_o_tqs():
    """Oráculo: padrão (como o TQS) = ponta da VB sobre a V1 sem liberação nenhuma."""
    assert _liberacao_no_encontro() == LIVRE


def test_criterio_zero_volta_a_rotula_d51():
    """Oráculo: com o critério em 0 volta a rótula só do giro em torno do y local (5º grau), como antes."""
    assert _liberacao_no_encontro(0.0) == ROTULA_Y
