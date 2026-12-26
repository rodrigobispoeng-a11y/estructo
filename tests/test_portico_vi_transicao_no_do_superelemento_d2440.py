"""D-2440 (VI.11d2f, 21/12/2026): no Modelo VI, a viga de transição chega ao pilar pelo nó do superelemento do TQS.

Oráculo: o FOR0001.POR/.RSX e o superelemento FOR0003MSE.GRE + FOR0003MSEE5p01.RSX (caso 9, «- VTN») da Transição do
EST-OP-TRANS-5, TQS V25 (só no material privado). A V1 (30 × 190, y = 0) tem o P2 e o P4 nascendo no vão:
- no superelemento a ligação própria da V1 no P3 (5200) não trabalha; a V1 do pórtico entra no nó central da V7
  (x = 12, termina no P3), e é a ligação P1 da V7 (5220, perpendicular à V7) que leva o giro da V1, em flexão;
  lance 1 do P3 no pórtico 36,88 kN·m (TQS) × 36,90 com a ligação da V1 rígida;
- no canto P1 (V1 e V3 terminam no pilar) o TQS afasta o nó da V3 2 cm, e a V1 fica com a ligação própria do
  superelemento EM PARALELO com a do pórtico: torção 2,99 + 3,11 tf·m; P1 30,67 × 30,53 kN·m com a P1 da V1 em
  dobro (REDMOL 0,5).
Caso montado à mão com o mesmo arranjo: VT (30 × 100, y = 0) de x = 0 a 12 com o PN nascendo em x = 3; V7 (x = 6)
termina no P2 em (6; 0), com a VT passando (T); V3 (x = 0) e a VT terminam no P1 (L)."""
import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from tests.test_grelha_pavimento import _pilar


def _caso(ligado: bool, x_v7: float = 6.0):
    ed = Edificio("Transição", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                          Pavimento("Transição", 3.0, 3.0, "Tipo"),
                                                          Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    ed.modelo_estrutural = "VI"
    proj = Projeto(edificios=[ed])
    fund, tra, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (6.0, 0.0), (12.0, 0.0), (0.0, 6.0), (6.0, 6.0), (12.0, 6.0)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund, b=0.30, h=0.30)
    _pilar(ed, "PN", 3.0, 0.0, tra, tra, nasce_em="Viga")
    _pilar(ed, "PN2", 9.0, 0.0, tra, tra, nasce_em="Viga")       # nos dois vãos, como o P2 e o P4 na V1 (D-4087)
    for pav, h_t in ((tra, 1.00), (cob, 0.50)):
        for nome, pts, b, h in (("VT", [(0.0, 0.0), (12.0, 0.0)], 0.30, h_t),
                                ("V2", [(0.0, 6.0), (12.0, 6.0)], 0.20, 0.50),
                                ("V3", [(0.0, 0.0), (0.0, 6.0)], 0.20, 0.50),
                                ("V7", [(x_v7, 0.0), (x_v7, 6.0)], 0.20, 0.50),
                                ("V4", [(12.0, 0.0), (12.0, 6.0)], 0.20, 0.50)):
            pav.vigas.append(el.Viga(nome, b=b, h=h, pontos=pts))
        pav.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (12.0, 0.0), (12.0, 6.0), (0.0, 6.0)],
                                 espessura=0.12))
    proj.criterios.append(Criterio("portico_vi_transicao_no_do_superelemento", 1.0 if ligado else 0.0, "edifício",
                                   ed.id))
    return proj, ed, tra


def _vi(ligado: bool, x_v7: float = 6.0):
    from estructo.analitico import grelha, modelo_vi, portico

    proj, ed, tra = _caso(ligado, x_v7)
    pav, oc, nv = next(k for k in grelha.grelhas_da_transferencia(ed) if k[0] == tra.id)
    g = grelha.gerar(proj, ed, pav, oc, nv)
    s = portico.gerar(proj, ed)
    assert s.erros == []
    return s, modelo_vi.incorporar_lajes(proj, ed, s, grelhas=[(pav, oc, nv, g)], mapas={}), tra


def _no_pilar(s, x, y, z):
    return next(n.id for n in s.nos if (round(n.x, 6), round(n.y, 6), round(n.z, 6)) == (x, y, z)
                and any(o.motivo != "vi" for o in n.origem))


def _vigas(vi, tra, nome):
    vid = next(v.id for v in tra.vigas if v.nome == nome)
    return [b for b in vi.barras if b.tipo == "portico" and any(o.elemento_id == vid and o.motivo == "trecho_viga"
                                                                for o in b.origem)]


def _molas(s, no, barras):
    return [m for b in barras for m in ((b.mola_i,) if b.no_i == no else (b.mola_j,) if b.no_j == no else ())
            if m is not None and m.comprimento > 0.0]


def test_criterio_no_catalogo_ligado_por_padrao():
    d = cr.POR_CHAVE["portico_vi_transicao_no_do_superelemento"]
    assert d.padrao == 1.0 and (d.minimo, d.maximo) == (0.0, 1.0)


def test_no_t_a_viga_de_transicao_entra_no_no_central_da_outra_viga():
    """P2 em (6; 0): a V7 termina e a VT passa. Como no TQS (5220 da V7 em flexão, 5200 da V1 sem esforço): as duas
    barras da VT e a da V7 saem do nó central da V7, sem a mola; a P1 da V7 vai do pilar a ele, perpendicular à V7
    (offset em x), e a P1 da VT (a do pórtico do TQS) fica em paralelo, perpendicular à VT (offset em y)."""
    s, vi, tra = _vi(True)
    nos = {n.id: n for n in vi.nos}
    p2 = next(b.no_i if (nos[b.no_i].x, nos[b.no_i].y) == (6.0, 0.0) else b.no_j for b in _vigas(vi, tra, "V7")
              if any(abs(nos[n].x - 6.0) < 1e-9 and abs(nos[n].y) < 1e-9 for n in (b.no_i, b.no_j)))
    c = p2                                              # o nó das barras no ponto é o central
    assert any(o.motivo == "vi_viga_p1_central" for b in vi.barras if c in (b.no_i, b.no_j) for o in b.origem)
    vt = [b for b in _vigas(vi, tra, "VT") if c in (b.no_i, b.no_j)]
    v7 = [b for b in _vigas(vi, tra, "V7") if c in (b.no_i, b.no_j)]
    assert len(vt) == 2 and len(v7) == 1
    assert _molas(vi, c, vt + v7) == []
    ligacoes = [b for b in vi.barras if b.no_j == c and any(o.motivo == "vi_viga_p1_central" for o in b.origem)]
    assert len(ligacoes) == 2
    pilar = {b.no_i for b in ligacoes}
    assert len(pilar) == 1 and (nos[next(iter(pilar))].x, nos[next(iter(pilar))].y) == (6.0, 0.0)
    offs = {o.id: o for o in vi.offsets}
    direcoes = sorted((abs(offs[b.offset_j].vetor[0]) > 1e-9, abs(offs[b.offset_j].vetor[1]) > 1e-9)
                      for b in ligacoes)
    assert direcoes == [(False, True), (True, False)]   # a da VT (em y) e a da V7 (em x)
    # as rigidezes: as molas P1 que a VT e a V7 tinham no pilar (portico.gerar), pela torção da barra
    p_ant = next(iter(pilar))
    m_vt = _molas(s, p_ant, [b for b in s.barras if b.tipo == "portico" and any(
        o.elemento_id == vt[0].origem[0].elemento_id for o in b.origem)])
    m_v7 = _molas(s, p_ant, [b for b in s.barras if b.tipo == "portico" and any(
        o.elemento_id == v7[0].origem[0].elemento_id for o in b.origem)])
    js = sorted(next(x.j for x in vi.secoes if x.id == b.secao_id) for b in ligacoes)
    assert js == pytest.approx(sorted([m_vt[0].fator_torcao * m_vt[0].inercia,
                                       m_v7[0].fator_torcao * m_v7[0].inercia]))


def test_no_canto_em_l_a_p1_da_viga_de_transicao_em_dobro_e_a_outra_viga_fica():
    """P1 em (0; 0): a VT e a V3 terminam (L). Como no TQS (V1 no P1: a ligação do superelemento em paralelo com a do
    pórtico, 2,99 + 3,11 tf·m; o nó da V3 afastado 2 cm): a VT sai do nó central próprio, ligada ao pilar por duas P1
    iguais; a V3 segue com a mola no pilar."""
    _s, vi, tra = _vi(True)
    nos = {n.id: n for n in vi.nos}
    vt = [b for b in _vigas(vi, tra, "VT")
          if any(abs(nos[n].x) < 1e-9 and abs(nos[n].y) < 1e-9 for n in (b.no_i, b.no_j))]
    assert len(vt) == 1
    c = next(n for n in (vt[0].no_i, vt[0].no_j) if abs(nos[n].x) < 1e-9)
    assert _molas(vi, c, vt) == []
    ligacoes = [b for b in vi.barras if b.no_j == c and any(o.motivo == "vi_viga_p1_central" for o in b.origem)]
    assert len(ligacoes) == 2
    assert len({b.secao_id for b in ligacoes}) == 1 and len({b.no_i for b in ligacoes}) == 1
    pilar = ligacoes[0].no_i
    v3 = [b for b in _vigas(vi, tra, "V3") if pilar in (b.no_i, b.no_j)]
    assert len(v3) == 1 and len(_molas(vi, pilar, v3)) == 1


def test_desligado_fica_a_p1_propria_no_pilar():
    _s, vi, tra = _vi(False)
    assert not any(o.motivo == "vi_viga_p1_central" for b in vi.barras for o in b.origem)
    nos = {n.id: n for n in vi.nos}
    vt = _vigas(vi, tra, "VT")
    for x in (0.0, 6.0):
        pilar = next(n for b in vt for n in (b.no_i, b.no_j) if (nos[n].x, nos[n].y) == (x, 0.0))
        assert len(_molas(vi, pilar, vt)) == (1 if x == 0.0 else 2)


def test_eixos_fora_do_centro_a_viga_de_transicao_nao_entra_no_no_da_outra_d2946():
    """D-2946: a V7 com o eixo a 6 cm do centro do P2 tem o nó dela fora do da VT, como a V213 (8 cm) e a V208 (5,5 cm)
    no P31 do Superior da OBRA-10 limpa (nós 290 e 399 do FOR0006MSE.GRE). A VT trabalha com a P1 própria em dobro (725
    do FOR0001.POR + 1846 do superelemento), as duas perpendiculares a ela, e nenhuma P1 da V7 a prende.
    Rigidez medida no TQS (FOR0001.RSX, caso 7): 3,06 tf·m / (1,542 − 0,981) mrad = 5.455 tf·m/rad; à mão, com o
    fator 1,4 e G = E/2,4: 1,4·(1,545 + 1,606)·10⁻⁴·2,952·10⁶/2,4/0,10 = 5.426 tf·m/rad."""
    assert 1.4 * (1.545e-4 + 1.606e-4) * 2.952e6 / 2.4 / 0.10 == pytest.approx(3.06 / (1.542e-3 - 0.981e-3), rel=0.01)
    _s, vi, tra = _vi(True, x_v7=6.06)
    nos, offs = {n.id: n for n in vi.nos}, {o.id: o for o in vi.offsets}
    ligacoes = [b for b in vi.barras if any(o.motivo == "vi_viga_p1_central" for o in b.origem)
                and (nos[b.no_i].x, nos[b.no_i].y) == (6.0, 0.0)]
    assert len(ligacoes) == 2 and len({b.secao_id for b in ligacoes}) == 1
    assert all(abs(offs[b.offset_j].vetor[0]) < 1e-9 < abs(offs[b.offset_j].vetor[1]) for b in ligacoes)
    pilar, c = ligacoes[0].no_i, ligacoes[0].no_j
    assert len([b for b in _vigas(vi, tra, "VT") if c in (b.no_i, b.no_j)]) == 2
    v7 = [b for b in _vigas(vi, tra, "V7") if pilar in (b.no_i, b.no_j)]
    assert len(v7) == 1 and len(_molas(vi, pilar, v7)) == 1
