"""D-2551 (VI.11e3e5): viga ao lado de nervurada UNIDIRECIONAL, retangular na rigidez da grelha e do pórtico, com a mesa
da capa só na flexão.

Oráculos do TQS V26 (modelo-padrão `python -m tools.obra_padrao_lajes_tqs --uni`, Piso 1, processado do zero):
- FOR0003M.GRE: as 142 barras de viga têm a seção 15 × 50 sem mesa (bf 0), I = b·h³/12;
- FOR0001.POR: a seção das vigas do Piso 1 tem I = 0,6250·10⁻³ m⁴ = 0,4·0,15·0,50³/12 (não linearidade física);
- VIGAS/RELGER.LST: Esp.LS 0,05 e BCs 0,52 nos vãos das bordas da V1 (a flexão usa a mesa da capa)."""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura
from tools.obra_padrao_lajes_tqs import projeto_lajes

from test_portico_espacial import _portico_simples, _secao

UNI = FormaNervura("EPS uni", "teste", "unidirecional", 0.25, 0.60, 0.48, 0.48, comprimento=0.60)
BI = FormaNervura("EPS bi", "teste", "bidirecional", 0.25, 0.60, 0.48, 0.48, 0.60, 0.48, 0.48)
I_ALMA = 0.15 * 0.50 ** 3 / 12


def _viga_no_portico(forma, **criterios):
    proj, ed, _p1, _p2, v1 = _portico_simples()
    ed.pavimentos[1].lajes.append(el.Laje("L1", tipo="Nervurada", contorno=[(0.0, 0.0), (5.0, 0.0), (5.0, 3.0),
                                                                            (0.0, 3.0)],
                                          espessura=0.30, nervura=el.NervuraLaje(forma, 0.05, 0.0, 0.0)))
    for chave, valor in criterios.items():
        proj.criterios.append(Criterio(chave, valor, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    return _secao(s, bv)


def test_portico_com_a_rigidez_da_alma_e_a_mesa_nas_dimensoes():
    sec = _viga_no_portico(UNI)
    dims = dict(sec.dimensoes)
    assert sec.iy == pytest.approx(I_ALMA, rel=1e-9) and sec.area == pytest.approx(0.075, rel=1e-9)
    assert 0.4 * sec.iy == pytest.approx(0.6250e-3, abs=0.5e-7)                       # o número do .POR
    assert max(dims["b_esq"], dims["b_dir"]) > 0.0 and max(dims["hf_esq"], dims["hf_dir"]) == pytest.approx(0.05)


def test_bidirecional_e_criterio_desligado_seguem_em_t():
    assert _viga_no_portico(BI).iy > 1.2 * I_ALMA                                     # D-2307: capa 0,05 dá mesa
    assert _viga_no_portico(UNI, portico_mesa_nervurada_uni_retangular=0.0).iy > 1.2 * I_ALMA


@pytest.mark.parametrize("rebaixo, em_t", ((0.0, False), (0.20, True)))
def test_macica_do_outro_lado(rebaixo, em_t):
    """Hipótese da D-2551: com a unidirecional encostada, só a alma; rebaixada 20 cm (não encosta), vale a maciça."""
    proj, ed, _p1, _p2, v1 = _portico_simples()
    lajes = ed.pavimentos[1].lajes
    lajes.append(el.Laje("L1", tipo="Nervurada", contorno=[(0.0, 0.0), (5.0, 0.0), (5.0, 3.0), (0.0, 3.0)],
                         espessura=0.30, rebaixo=rebaixo, nervura=el.NervuraLaje(UNI, 0.05, 0.0, 0.0)))
    lajes.append(el.Laje("L2", tipo="Maciça", contorno=[(0.0, -3.0), (5.0, -3.0), (5.0, 0.0), (0.0, 0.0)],
                         espessura=0.12))
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    assert (_secao(s, bv).iy > 1.2 * I_ALMA) is em_t


def test_grelha_do_modelo_padrao_com_as_vigas_do_gre():
    from estructo.vigas import processamento as vp
    proj = projeto_lajes(True)
    ed = proj.edificios[0]
    pav = ed.pavimentos[1]
    s = vp.grelha_carregada(proj, ed, pav.id)
    secoes = {x.id: x for x in s.secoes}
    barras = [b for b in s.barras if b.tipo == "grelha_viga"]
    assert len(barras) == 142
    for b in barras:
        assert secoes[b.secao_id].iy == pytest.approx(I_ALMA, rel=1e-9)
    v1 = next(v for v in pav.vigas if v.nome == "V1")
    mesas = vp.mesas_da_viga(s, v1.id)
    bcs = [0.15 + m[2] + m[4] for m in mesas]                                         # largura total da mesa na flexão
    assert min(bcs) == pytest.approx(0.44, abs=0.005) and max(bcs) == pytest.approx(0.52, abs=0.005)
