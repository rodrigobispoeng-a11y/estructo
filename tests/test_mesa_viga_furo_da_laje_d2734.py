"""VI.11e3t3 (D-2734): mesa colaborante da viga com furo na laje ao lado × TQS V26.8 (`python -m tools.obra_padrao_lajes_tqs
--furo-borda`, processado do zero no TQS em 23/12/2026).

Oráculos:
- rigidez: `bf` das seções de viga dos FOR0003M.GRE (Piso 1, bidirecional, capa 0,05) e FOR0006M.GRE (Cobertura, maciça de 0,10), por
  vão; seção sem mesa quando o furo encosta na viga, 0,20 de aba com o furo a 20 cm da face;
- flexão: `BCs` dos VIGAS/RELGER.LST dos mesmos pisos (duas casas).

Conta à mão da área: alma 0,15 · 0,50 = 0,075 m²; com bf, 0,075 + (bf − 0,15) · hf."""
import math

import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from estructo.vigas import processamento as vp
from tools.obra_padrao_lajes_tqs import projeto_lajes

from test_portico_espacial import _portico_simples, _secao

# (viga, vão): (bf do .GRE, 0 = sem mesa; BCs do RELGER)
PISO_1 = {("V1", 1): (0.0, 0.52), ("V1", 2): (0.3745, 0.44), ("V1", 3): (0.0, 0.52),
          ("V2", 1): (0.35, 0.35), ("V2", 2): (0.3745, 0.44), ("V2", 3): (0.0, 0.52),
          ("V3", 1): (0.3745, 0.52), ("V3", 2): (0.3745, 0.52), ("V4", 1): (0.0, 0.52), ("V4", 2): (0.3745, 0.52),
          ("V5", 1): (0.599, 0.89), ("V5", 2): (0.0, 0.74), ("V5", 3): (0.599, 0.89),
          ("V6", 1): (0.0, 0.89), ("V6", 2): (0.599, 0.89), ("V7", 1): (0.599, 0.89), ("V7", 2): (0.599, 0.89)}
COBERTURA = {("V1", 1): (0.0, 0.15), ("V1", 2): (0.438, 0.44), ("V1", 3): (0.5175, 0.52),
             ("V2", 1): (0.5175, 0.52), ("V2", 2): (0.438, 0.44), ("V2", 3): (0.5175, 0.52),
             ("V3", 1): (0.5175, 0.52), ("V3", 2): (0.5175, 0.52), ("V4", 1): (0.35, 0.35), ("V4", 2): (0.5175, 0.52),
             ("V5", 1): (0.8925, 0.89), ("V5", 2): (0.0, 0.15), ("V5", 3): (0.8925, 0.89),
             ("V6", 1): (0.8925, 0.89), ("V6", 2): (0.8925, 0.89), ("V7", 1): (0.8925, 0.89), ("V7", 2): (0.8925, 0.89)}


@pytest.fixture(scope="module")
def grelhas():
    proj = projeto_lajes(furo_borda=True)
    ed = proj.edificios[0]
    return {k: (ed.pavimentos[k], vp.grelha_carregada(proj, ed, ed.pavimentos[k].id)) for k in (1, 4)}


@pytest.mark.parametrize("piso, viga, vao, bf, bcs", [(p, *q, *x) for p, casos in ((1, PISO_1), (4, COBERTURA)) for q, x in casos.items()])
def test_mesa_no_vao_inteiro_do_gre_e_do_relger(grelhas, piso, viga, vao, bf, bcs):
    pav, s = grelhas[piso]
    v = next(x for x in pav.vigas if x.nome == viga)
    hf = 0.05 if piso == 1 else 0.10
    secoes = {x.id: x for x in s.secoes}
    barras = [b for b in s.barras if b.tipo == "grelha_viga"
              and any(o.elemento_id == v.id and o.intervalo and 5 * vao - 4.7 < sum(o.intervalo) / 2 < 5 * vao - 0.3 for o in b.origem)]
    assert barras
    for b in barras:
        assert secoes[b.secao_id].area == pytest.approx(0.075 + max(0.0, bf - 0.15) * hf, abs=2e-5)
    mesas = [m for m in vp.mesas_da_viga(s, v.id) if 5 * vao - 4.7 < (m[0] + m[1]) / 2 < 5 * vao - 0.3]
    assert mesas and all(0.15 + m[2] + m[4] == pytest.approx(bcs, abs=0.0051) for m in mesas)


def _macica(furo, **criterios):
    proj, ed, _p1, _p2, v1 = _portico_simples()
    laje = el.Laje("L1", tipo="Maciça", contorno=[(0.0, 0.0), (5.0, 0.0), (5.0, 3.0), (0.0, 3.0)], espessura=0.12)
    laje.furos = [furo]
    ed.pavimentos[1].lajes.append(laje)
    proj.criterios += [Criterio(k, v, "edifício", ed.id) for k, v in criterios.items()]
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    return _secao(s, bv)


def _ret(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def test_furo_fora_do_meio_do_vao_tambem_limita():
    """Furo a 0,30 m do eixo (0,225 da face) perto da ponta do vão: aba 0,225. O critério em 0 volta ao meio da barra, 0,1·a ≈ 0,49."""
    furo = _ret(0.8, 1.6, 0.30, 1.0)
    assert dict(_macica(furo).dimensoes)["b_esq"] == pytest.approx(0.225)
    assert dict(_macica(furo, portico_mesa_ate_o_furo=0.0).dimensoes)["b_esq"] > 0.45
    assert _macica(_ret(0.8, 1.6, 0.075, 1.0)).forma == "Retangular"
    assert dict(_macica(_ret(0.8, 1.6, 0.70, 1.0)).dimensoes)["b_esq"] > 0.45      # além de 0,1·a: não limita


def test_distancia_ate_o_furo_so_dentro_do_vao():
    """Viga ao longo de x, ponto em (2, 0), vão de −2 a +3. Triângulo (4, 1) (6, 0,2) (6, 1): em x = 5 o lado inclinado está a
    1 − 0,8/2 = 0,6."""
    m, d, n = (2.0, 0.0), (1.0, 0.0), (0.0, 1.0)
    assert portico.livre_ate_o_furo(m, d, n, (-2.0, 3.0), [(4.0, 1.0), (6.0, 0.2), (6.0, 1.0)]) == pytest.approx(0.6)
    assert portico.livre_ate_o_furo(m, d, n, (-2.0, 3.0), _ret(5.0, 6.0, 0.1, 1.0)) == math.inf    # só no vão vizinho
    assert portico.livre_ate_o_furo(m, d, n, (-2.0, 3.0), _ret(1.0, 2.0, -1.0, -0.1)) == math.inf  # do outro lado


@pytest.mark.parametrize("encostado", ["L1", "L4"])
def test_furo_encostado_de_um_lado_e_afastado_do_outro(encostado):
    """V5 entre a L1 (abaixo) e a L4: alma na rigidez e, na flexão, a menor aba (0,20), qualquer que seja o lado de cada laje."""
    proj = projeto_lajes(furo_borda=True)
    ed = proj.edificios[0]
    pav = ed.pavimentos[1]
    na_viga, afastado = (_ret(2.0, 3.0, 3.925, 4.925), _ret(2.0, 3.0, 5.275, 6.275)) if encostado == "L1" else (
        _ret(2.0, 3.0, 5.075, 6.075), _ret(2.0, 3.0, 3.725, 4.725))
    for laje in pav.lajes:
        laje.furos = [na_viga] if laje.nome == encostado else [afastado] if laje.nome in ("L1", "L4") else []
    v5 = next(v for v in pav.vigas if v.nome == "V5")
    s = portico.gerar(proj, ed)
    barras = [b for b in s.barras_de(v5.id) if sum(b.origem[0].intervalo) / 2 < 5.0]
    assert barras
    for b in barras:
        # no pórtico a mesa da capa vem do critério dele; a da grelha é a dos testes acima
        dims = dict(_secao(s, b).dimensoes)
        assert dims.get("b_esq", 0.0) <= 0.2 + 1e-9 and dims.get("b_dir", 0.0) <= 0.2 + 1e-9
    mesas = [m for m in vp.mesas_da_viga(vp.grelha_carregada(proj, ed, pav.id), v5.id) if (m[0] + m[1]) / 2 < 5.0]
    assert mesas and all((m[2], m[4]) == pytest.approx((0.2, 0.2)) for m in mesas)


def test_laje_dentro_do_furo_da_outra_da_a_mesa():
    """L2 maciça dentro do furo da L1, encostada na viga: quem dá a mesa é a L2."""
    proj, ed, _p1, _p2, v1 = _portico_simples()
    fora = el.Laje("L1", tipo="Maciça", contorno=[(0.0, 0.0), (5.0, 0.0), (5.0, 6.0), (0.0, 6.0)], espessura=0.12)
    fora.furos = [_ret(0.0, 5.0, 0.0, 3.0)]
    ed.pavimentos[1].lajes += [fora, el.Laje("L2", tipo="Maciça", contorno=_ret(0.0, 5.0, 0.0, 3.0), espessura=0.12)]
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    assert dict(_secao(s, bv).dimensoes)["b_esq"] > 0.45


# D-3371: o «INE» que o TQS grava no .LDF do trecho com furo ao lado (largura máxima, cm) e o BCs do mesmo vão no RELGER
INE_BCS = [(1, "V2", 1, 35.0, 0.35), (1, "V2", 3, 15.0, 0.52), (1, "V5", 2, 15.0, 0.74), (2, "V3", 1, 15.0, 0.52), (2, "V3", 2, 35.0, 0.52),
           (3, "V5", 2, 55.0, 0.74), (3, "V6", 1, 15.0, 0.89), (4, "V4", 1, 35.0, 0.35), (4, "V5", 2, 15.0, 0.15)]


@pytest.fixture(scope="module")
def grelhas_com_ine():
    """A mesma obra como o TQS a devolve: os trechos de viga com o «INE a 0 0 1 2»."""
    proj = projeto_lajes(furo_borda=True)
    ed = proj.edificios[0]
    for k, pav in enumerate(ed.pavimentos):
        for v in pav.vigas:
            maximas = {vao: a for p, nome, vao, a, _b in INE_BCS if (p, nome) == (k, v.nome)}
            if maximas:
                v.secoes_trecho = [
                    {"trecho": i, "b": v.b, "h": v.h, "inercia": None if i + 1 not in maximas else {
                        "mesa": True, "mesa_max": maximas[i + 1], "mesa_fixa": 0.0, "torcao_propria": False, "divisor_torcao": 0.0,
                        "divisor_flexao": 0.0, "cpt": False}} for i in range(3 if v.nome in ("V1", "V2", "V5") else 2)]
    return {k: (ed.pavimentos[k], vp.grelha_carregada(proj, ed, ed.pavimentos[k].id)) for k in (1, 2, 3, 4)}


@pytest.mark.parametrize("piso, viga, vao, _ine, bcs", INE_BCS)
def test_largura_maxima_do_ine_na_flexao(grelhas_com_ine, piso, viga, vao, _ine, bcs):
    pav, s = grelhas_com_ine[piso]
    v = next(x for x in pav.vigas if x.nome == viga)
    mesas = [m for m in vp.mesas_da_viga(s, v.id) if 5 * vao - 4.7 < (m[0] + m[1]) / 2 < 5 * vao - 0.3] or [(0.0,) * 6]
    assert all(0.15 + m[2] + m[4] == pytest.approx(bcs, abs=0.0051) for m in mesas)
