"""Grampos horizontais de ancoragem no apoio extremo (pedido do Eng. Rodrigo, 18/11/2026; D-409; critério K4 do TQS).

Caso: viga 20/50 biapoiada em pilares de 12 cm (eixos a 5,0 m), q = 24 kN/m, fck 25, c = 2,5 cm, φt = 5 mm, positivos
φ12,5.

Oráculo (à mão):
- o gancho não cabe: trecho reto no apoio t − c = 12 − 2,5 = 9,5 cm < r + 5,5φ = 2,5·1,25 + 5,5·1,25 = 10 cm
  (18.3.2.4.1, pino 5φ da Tabela 9.1) → grampo;
- grampo φ10 CA-50, boa aderência: fctd = 0,7·0,3·25^(2/3)/1,4 = 1,2825 MPa; fbd = 2,25·1,2825 = 2,886 MPa;
  ℓb = (10/4)·434,78/2,886 = 376,6 mm = 37,66 cm (≥ 25φ = 25 cm) (9.3.2.1, 9.4.2.4);
- perna = ⌈9,5 + 37,66⌉ = 48 cm; largura = ⌊20 − 5 − 1⌋ = 14 cm; C = 2·48 + 14 = 110 cm;
- quantidade: n = ⌈As,rst/(2·0,785)⌉ com As,rst = (aℓ/d)·Vd/fyd do apoio (18.3.2.4.1).
"""
import math

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, EsforcoViga
from tests.test_vigas_v6_armacao import _biapoiada, _par, _viga


def _caso(**k):
    res = dm.dimensionar_viga(_viga([0.0, 5.0], t=0.12), EsforcoViga("V1", DIGITADO, (_biapoiada(24.0, 5.0),)), _par())
    return res, am.armar_viga(res, am.ParametrosArmacao(**k))


def test_grampos_quando_o_gancho_nao_cabe():
    _res, arm = _caso()
    g0, g1 = sorted(arm.grampos_ancoragem, key=lambda g: g.s0)
    assert (g0.apoio, g1.apoio, g0.sentido, g1.sentido) == ("P1", "P2", 1, -1)
    assert all((g.phi, g.perna, g.largura, g.comprimento) == (10.0, 48, 14, 110) for g in (g0, g1))
    a = next(x for x in arm.ancoragens if "inferior" in x.rotulo)
    assert g0.qtd == max(1, math.ceil(a.as_calc / (2 * math.pi * 1.0 ** 2 / 4)))
    # os positivos que vão aos apoios ficam retos (sem o gancho que não cabe)
    pos = [b for b in arm.barras if b.face == am.INFERIOR and "até os apoios" in b.descricao]
    assert pos and all(b.gancho_e == 0 and b.gancho_d == 0 for b in pos)
    assert any(p.marca == arm.marca(g0) and p.quantidade == g0.qtd + g1.qtd for p in arm.posicoes())


def test_criterio_desligado_volta_ao_aviso():
    _res, arm = _caso(grampo_ancoragem=False)
    assert arm.grampos_ancoragem == [] and any("insuficiente" in a for a in arm.avisos)


def test_desenho_do_grampo():
    from estructo.aplicacoes import viga_desenho as vd
    res, arm = _caso()
    doc = vd.documento(res, arm, "V1")
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert "C=110" in textos and "48" in textos and "14" in textos


def _engastada(q: float, L: float):
    """Engastada em x = 0 e apoiada em x = L: M(0) = −qL²/8, RA = 5qL/8."""
    from tests.test_vigas_v6_armacao import PASSO
    from estructo.vigas.esforcos import ELU, DiagramaViga
    xs = [i * PASSO for i in range(int(round(L / PASSO)) + 1)]
    ra, m0 = 5 * q * L / 8, q * L * L / 8
    return DiagramaViga("ELU1", ELU, tuple(xs), tuple(-m0 + ra * x - q * x * x / 2 for x in xs),
                        tuple(ra - q * x for x in xs))


def _viga_continua(continua: bool = True):
    """A viga de _viga([0, 5], t = 0,12) com os pilares continuando em cima com a mesma seção (condição do K144)."""
    from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
    a = (ApoioViga("P1", PILAR, -0.06, 0.06, continua), ApoioViga("P2", PILAR, 4.94, 5.06, continua))
    return VigaEntrada("V1", "V1", 0.20, 0.50, 5.0, a, (VaoViga(1, 0.06, 4.94, a[0], a[1]),))


def test_k144_so_com_o_pilar_continuando_em_cima():
    """K144 do TQS (docs.tqs.com.br id 2037714091): só com o pilar que continua em cima com a mesma seção; pilar que
    morre na viga (ou critério desligado) fica com o aviso de ancoragem insuficiente."""
    for viga, k in ((_viga_continua(False), {}), (_viga_continua(), {"grampo_negativo": False})):
        res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (_engastada(24.0, 5.0),)), _par())
        arm = am.armar_viga(res, am.ParametrosArmacao(**k))
        assert not [g for g in arm.grampos_ancoragem if g.face == am.SUPERIOR]
        assert any("Ancoragem de" in x and "superior" in x for x in arm.avisos)


def test_grampo_no_negativo_do_apoio_extremo():
    """D-414 (exemplo V213 do escritório, 18/11/2026): o negativo de P1 (−75 kN·m) não ancora no apoio de 12 cm:
    t − c = 9,5 cm < r + 5,5φ = 10 cm (φ12,5) → mantém o gancho e ganha grampo horizontal em cima. φ10 em cima de
    viga com h = 50 < 60 cm, acima da metade da altura: má aderência (9.3.1), η1 = 0,7 → ℓb = 37,66/0,7 = 53,80 cm →
    perna ⌈9,5 + 53,80⌉ = 64, largura 14, C = 2·64 + 14 = 142."""
    from estructo.aplicacoes import viga_desenho as vd
    res = dm.dimensionar_viga(_viga_continua(), EsforcoViga("V1", DIGITADO, (_engastada(24.0, 5.0),)), _par())
    arm = am.armar_viga(res)
    (g,) = [g for g in arm.grampos_ancoragem if g.face == am.SUPERIOR]
    assert (g.apoio, g.sentido, g.phi, g.perna, g.largura, g.comprimento) == ("P1", 1, 10.0, 64, 14, 142)
    a = next(x for x in arm.ancoragens if "superior" in x.rotulo and "P1" in x.rotulo)
    assert not a.ok
    neg = [b for b in arm.barras if b.face == am.SUPERIOR and "negativo de P1" in b.descricao]
    assert neg and all(b.gancho_e > 0 for b in neg if b.s0 < 0.01)              # o gancho continua
    doc = vd.documento(res, arm, "V1")
    assert any(o.anotacao is not None and o.anotacao.texto == "C=142" for o in doc.objetos)
    assert not any("Ancoragem de" in x and "superior" in x and "P1" in x for x in arm.avisos)


def test_pilar_que_continua_com_a_mesma_secao_no_modelo():
    """K144: P1 (Fundação → Térreo, 20 × 20 nos dois lances) passa pela planta do Térreo com a mesma seção; P2 morre
    ali (Fundação → Fundação)."""
    from estructo.modelo import Edificio, Pavimento, Projeto
    from estructo.modelo import elementos as el
    from estructo.vigas import entrada as en
    from test_grelha_pavimento import _pilar
    ed = Edificio("K144", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                     Pavimento("Térreo", 3.0, 3.0, "Tipo"),
                                                     Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    Projeto(edificios=[ed])
    fund, ter, _cob = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, fund, ter)
    _pilar(ed, "P2", 5.0, 0.0, fund, fund)
    v = el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0)])
    ter.vigas.append(v)
    ent = en.entrada_da_viga(ed, ter.id, v.id)
    assert {a.nome: a.continua for a in ent.apoios} == {"P1": True, "P2": False}
