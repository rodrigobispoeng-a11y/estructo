"""VT.1 (D-1630..D-1632, 10/12/2026): seção T nas vigas do edifício, com a mesa colaborante da grelha (NBR 6118:2023,
14.6.2.2), a flexão em T (17.2.2), a armadura mínima da T (17.3.5.2.1) e a ligação mesa-alma (18.3.7, D-1530).

Caso de cálculo (oráculo à mão, kN e cm): viga 20 × 50 biapoiada, eixo de 0 a 6,00 m, apoios P1 (−0,10 a 0,10) e P2
(5,90 a 6,10), ELU digitado q = 40 kN/m sobre o eixo: M(x) = q·x·(6 − x)/2, V(x) = q·(3 − x). Mesa de 40 cm de cada lado
com hf = 10 cm (bf = 100 cm). fck 25, CA-50, c = 3,0 cm, φt 5 mm, φℓ 16 mm (padrões do V.5): d′ = 3,0 + 0,5 + 0,8 = 4,3
cm, d = 45,7 cm.

1. Flexão no positivo (17.2.2, retângulo λ = 0,8, αc = 0,85): Md = 40·3·3/2 = 180 kN·m = 18 000 kN·cm.
   σcd = 0,85·2,5/1,4 = 1,517857 kN/cm²; fyd = 50/1,15 = 43,47826 kN/cm².
   λx = d·[1 − √(1 − 2·Md/(σcd·bf·d²))] = 45,7·[1 − √(1 − 36 000/(1,517857·100·45,7²))] = 2,673 cm < hf = 10 cm:
   o bloco fica na mesa (T falsa); As = σcd·bf·λx/fyd = 9,332 cm². Na retangular 20 × 50 seria 10,93 cm².
2. Armadura mínima (17.3.5.2.1): Ac = 20·50 + 80·10 = 1800 cm² → 0,15 %·Ac = 2,70 cm². W0 da fibra de baixo:
   ycg = (1000·25 + 800·5)/1800 = 16,111 cm; I = 20·50³/12 + 1000·(25 − 16,111)² + 80·10³/12 + 800·(5 − 16,111)² =
   392 778 cm⁴; W0 = I/(50 − 16,111) = 11 590 cm³; fctk,sup = 1,3·0,3·25^(2/3) = 3,3345 MPa;
   Md,mín = 0,8·W0·fctk,sup = 3 092 kN·cm → As ≈ 1,56 cm² < 2,70: vale 0,15 %·Ac = 2,70 cm². É o que o RELGER do TQS dá
   no positivo das vigas T do edifício de teste (D-1630).
3. Ligação mesa-alma (18.3.7): VSd = maior |V| entre as faces = 40·(3 − 0,10) = 116 kN. Bloco na mesa:
   Fc = Rc = σcd·bf·λx = 405,74 kN; Fc,aba = Rc·40/100 = 162,30 kN; z = Md/Fc = 44,364 cm (= d − λx/2);
   q = VSd·(Fc,aba/Fc)/z = 116·0,4/44,364 = 1,0459 kN/cm; τsd = q/hf = 0,10459 kN/cm² (1,05 MPa);
   τRd2 = 0,27·αv2·fcd = 0,27·0,9·1,785714 = 0,43393 kN/cm²: atende; Asf = q/fywd = 0,024055 cm²/cm = 2,41 cm²/m >
   1,5 cm²/m: aviso.
4. Mesa da entrada (14.6.2.2, D-1631): no vão, a menor dos trechos dele; no apoio, a menor dos vãos vizinhos; um trecho
   sem laje no vão deixa o vão retangular. A maior aba vai para a ligação (a favor da segurança).
5. Edifício (fatia 1 de lajes, `test_fatia_laje.caso`): V1 de 7,00 m entre eixos de pilares, laje L1 de um lado até a
   V3 a 3,00 m: a = 1,00·7,00 (biapoiada), aba = mín(0,10·a; 0,5·(3,00 − 0,20)) = 0,70 m, hf = 0,10 m → bf = 0,90 m.
   Com o critério `vigas_secao_t` = 0, a seção volta à retangular.
"""
from __future__ import annotations

import math

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

# D-2250/D-2251: oráculos à mão pela norma (wk = a menor; mínimo da T sobre Ac)
pytestmark = pytest.mark.usefixtures("vigas_norma_antes_d2250")

PASSO = 1.0 / 64.0
SIGMA_CD = 0.85 * 2.5 / 1.4
FYD = 50.0 / 1.15


def _entrada(mesas=((0.0, 6.0, 0.40, 0.10, 0.40, 0.10),)):
    apoios = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 5.9, 6.1))
    return VigaEntrada("V1", "V1", 0.20, 0.50, 6.0, apoios, (VaoViga(1, 0.1, 5.9, apoios[0], apoios[1]),),
                       mesas=tuple(mesas))


def _esforco(q=40.0, fator_v=1.0):
    xs = [i * PASSO for i in range(int(round(6.0 / PASSO)) + 1)]
    diag = DiagramaViga("ELU1", ELU, tuple(xs), tuple(q * x * (6.0 - x) / 2 for x in xs),
                        tuple(fator_v * q * (3.0 - x) for x in xs))
    return EsforcoViga("V1", DIGITADO, (diag,))


def _par():
    return dm.ParametrosViga(fck=25.0)


def _lambda_x(md, b, d=45.7):
    return d * (1.0 - math.sqrt(1.0 - 2.0 * md / (SIGMA_CD * b * d * d)))


def test_flexao_do_positivo_em_t():
    res = dm.dimensionar_viga(_entrada(), _esforco(), _par())
    sf = next(s for s in res.flexao if s.rotulo == "Vão 1")
    r = sf.resultado
    assert sf.md == pytest.approx(180.0, rel=1e-6)
    assert (r.sec.bw, r.sec.bf, r.sec.hf) == pytest.approx((20.0, 100.0, 10.0))
    lx = _lambda_x(18000.0, 100.0)
    assert lx == pytest.approx(2.673, abs=1e-3) and lx < 10.0
    assert r.bloco.na_alma is False
    assert r.as_calc == pytest.approx(SIGMA_CD * 100.0 * lx / FYD, rel=1e-6)
    assert r.as_calc == pytest.approx(9.332, abs=1e-3)
    retangular = dm.dimensionar_viga(_entrada(mesas=()), _esforco(), _par()).flexao[0].resultado
    assert retangular.sec.bf == pytest.approx(20.0)
    assert retangular.as_calc == pytest.approx(SIGMA_CD * 20.0 * _lambda_x(18000.0, 20.0) / FYD, rel=1e-6)
    assert retangular.as_calc == pytest.approx(10.93, abs=0.01)


def test_armadura_minima_da_t():
    res = dm.dimensionar_viga(_entrada(), _esforco(q=4.0), _par())        # Md = 18 kN·m: governa a mínima
    r = res.flexao[0].resultado
    ycg = (1000.0 * 25.0 + 800.0 * 5.0) / 1800.0
    inercia = (20 * 50 ** 3 / 12 + 1000 * (25 - ycg) ** 2 + 80 * 10 ** 3 / 12 + 800 * (5 - ycg) ** 2)
    w0 = inercia / (50.0 - ycg)
    assert r.w0 == pytest.approx(w0, rel=1e-9)
    assert w0 == pytest.approx(11590, abs=1)
    fctk_sup = 1.3 * 0.3 * 25.0 ** (2.0 / 3.0)
    assert r.md_min == pytest.approx(0.8 * w0 * fctk_sup / 10.0, rel=1e-9)
    assert r.as_min_md < 2.70
    assert r.as_min == pytest.approx(0.0015 * 1800.0)                    # 2,70 cm²
    assert r.as_adotada == pytest.approx(2.70)


def test_ligacao_mesa_alma_no_positivo():
    res = dm.dimensionar_viga(_entrada(), _esforco(), _par())
    lig = res.flexao[0].ligacao
    assert lig is not None and lig.na_mesa
    lx = _lambda_x(18000.0, 100.0)
    rc = SIGMA_CD * 100.0 * lx
    assert lig.vsd == pytest.approx(116.0, rel=1e-3)
    assert lig.fc == pytest.approx(rc, rel=1e-6)
    assert lig.fc_aba == pytest.approx(rc * 0.4, rel=1e-6)
    assert lig.b_aba == pytest.approx(40.0)
    assert lig.z == pytest.approx(18000.0 / rc, rel=1e-6)
    assert lig.z == pytest.approx(45.7 - lx / 2.0, rel=1e-6)
    assert lig.q == pytest.approx(116.0 * 0.4 / (18000.0 / rc), rel=1e-3)
    assert lig.tau_sd * 10 == pytest.approx(1.046, abs=2e-3)               # MPa
    assert lig.tau_rd2 == pytest.approx(0.27 * 0.9 * 2.5 / 1.4)
    assert lig.ok and res.ok
    assert lig.asf * 100 == pytest.approx(2.41, abs=0.01)                  # cm²/m
    assert any("ligação mesa-alma pede" in a for a in res.avisos)


def test_ligacao_que_esmaga_reprova_a_viga():
    # cortante digitada 5 vezes a do equilíbrio (VSd = 580 kN, só para o teste): τsd = 5 × 1,046 = 5,23 MPa > 4,34
    res = dm.dimensionar_viga(_entrada(), _esforco(fator_v=5.0), _par())
    lig = res.flexao[0].ligacao
    assert lig is not None and not lig.ok
    assert not res.ok
    assert any("τRd2" in a and "18.3.7" in a for a in res.avisos)


def test_mesa_da_entrada_vao_e_apoio():
    a = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 4.9, 5.1), ApoioViga("P3", PILAR, 9.9, 10.1))
    vaos = (VaoViga(1, 0.1, 4.9, a[0], a[1]), VaoViga(2, 5.1, 9.9, a[1], a[2]))
    ent = VigaEntrada("V", "V", 0.20, 0.50, 10.0, a, vaos,
                      mesas=((0.0, 2.5, 0.50, 0.12, 0.0, 0.0), (2.5, 5.0, 0.40, 0.10, 0.10, 0.12),
                             (5.0, 10.0, 0.30, 0.12, 0.30, 0.12)))
    assert ent.mesa_em(1.0) == pytest.approx((0.50, 0.12, 0.50))
    assert ent.mesa_em(3.0) == pytest.approx((0.50, 0.10, 0.40))          # hf: a menor das abas (D-1630)
    assert ent.mesa_vao(vaos[0]) == pytest.approx((0.50, 0.10, 0.50))     # menor soma, menor hf, maior aba
    assert ent.mesa_vao(vaos[1]) == pytest.approx((0.60, 0.12, 0.30))
    # sobre o apoio, a do vizinho de maior mesa (D-1631: o TQS dá a cada ponta de vão a mínima com a T do próprio vão)
    assert ent.mesa_apoio(a[1]) == pytest.approx((0.60, 0.12, 0.30))
    sem = VigaEntrada("V", "V", 0.20, 0.50, 10.0, a, vaos,
                      mesas=((0.0, 2.5, 0.0, 0.0, 0.0, 0.0), (2.5, 10.0, 0.30, 0.12, 0.30, 0.12)))
    assert sem.mesa_vao(vaos[0]) is None                                   # trecho sem laje: retangular
    assert sem.mesa_apoio(a[1]) == pytest.approx((0.60, 0.12, 0.30))      # o vizinho sem laje não anula a T do outro
    assert sem.mesa_apoio(a[0]) is None                                    # só o vão sem laje: retangular
    assert sem.mesa_apoio(a[2]) == pytest.approx((0.60, 0.12, 0.30))


def test_mesa_guardada_igual_a_lida_e_fora_do_pickle():
    """RR.29: a mesa guardada por abscissa e por vão é a mesma da leitura direta (oráculo: os valores à mão do teste
    acima, lidos duas vezes); o que fica guardado não vai para o pickle nem muda a igualdade da entrada."""
    import pickle
    a = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 4.9, 5.1), ApoioViga("P3", PILAR, 9.9, 10.1))
    vaos = (VaoViga(1, 0.1, 4.9, a[0], a[1]), VaoViga(2, 5.1, 9.9, a[1], a[2]))
    mesas = ((0.0, 2.5, 0.50, 0.12, 0.0, 0.0), (2.5, 5.0, 0.40, 0.10, 0.10, 0.12), (5.0, 10.0, 0.30, 0.12, 0.30, 0.12))
    ent = VigaEntrada("V", "V", 0.20, 0.50, 10.0, a, vaos, mesas=mesas)
    for _ in range(2):
        assert ent.mesa_em(3.0) == pytest.approx((0.50, 0.10, 0.40))
        assert ent.mesa_vao(vaos[0]) == pytest.approx((0.50, 0.10, 0.50))
        assert ent.mesa_vao(vaos[1]) == pytest.approx((0.60, 0.12, 0.30))
    assert "_memo_mesas" in vars(ent)
    copia = pickle.loads(pickle.dumps(ent))
    assert "_memo_mesas" not in vars(copia)
    assert copia == ent == VigaEntrada("V", "V", 0.20, 0.50, 10.0, a, vaos, mesas=mesas)
    assert pickle.dumps(ent) == pickle.dumps(VigaEntrada("V", "V", 0.20, 0.50, 10.0, a, vaos, mesas=mesas))
    assert copia.mesa_vao(vaos[0]) == pytest.approx((0.50, 0.10, 0.50))

def test_armacao_confere_o_mrd_com_a_mesa():
    res = dm.dimensionar_viga(_entrada(), _esforco(), _par())
    arm = am.armar_viga(res)
    baixo = [b for b in arm.barras if b.face == am.INFERIOR and b.papel == am.PRINCIPAL]
    area = sum(b.qtd * am.pm.area_barra(b.phi) for b in baixo)
    assert area >= 9.332 - 1e-6
    assert area < 10.93                    # menos que a As da retangular: o MRd do arranjo é o da T
    assert not am.cobertura(arm.barras, res)


def test_edificio_le_a_mesa_da_grelha():
    from test_fatia_laje import caso
    from estructo.modelo import Criterio
    from estructo.vigas import processamento as vp
    proj, ed, ter, _laje = caso()
    proc = vp.processar_pavimento(proj, ed, ter.id, servico=False)
    v1 = next(v for v in proc.vigas.values() if v.nome == "V1")
    assert v1.ok, v1.erro
    abas = {(round(m[2], 6), round(m[3], 6), round(m[4], 6)) for m in v1.entrada.mesas if m[2] > 0 or m[4] > 0}
    assert abas == {(0.70, 0.10, 0.0)}
    pos = next(s for s in v1.dimensionamento.flexao if s.rotulo == "Vão 1").resultado
    assert (pos.sec.bf, pos.sec.hf) == pytest.approx((90.0, 10.0))
    assert pos.as_min == pytest.approx(0.0015 * (20 * 60 + 70 * 10))
    from estructo.vigas.memoria_viga import memoria_da_viga
    nomes = [b.nome for sec in memoria_da_viga(v1).secoes for b in sec.blocos if hasattr(b, "nome")]
    assert "Ligação mesa-alma: compressão no plano aba-alma" in nomes
    proj.criterios.append(Criterio("vigas_secao_t", 0.0, "edifício", ed.id))
    proc = vp.processar_pavimento(proj, ed, ter.id, servico=False)
    v1 = next(v for v in proc.vigas.values() if v.nome == "V1")
    assert v1.entrada.mesas == ()
    assert all(s.resultado.sec.bf == pytest.approx(20.0) for s in v1.dimensionamento.flexao)


# VT.1b (D-1633, Eng. Rodrigo 10/12/2026: «em seções T, o TQS representa a mesa no corte da viga»). Oráculo: as 158
# seções de corte das vigas entregues da OBRA-2 (material privado): a laje encostada é uma aba de 0,50 a 1:25
# (12,5 cm reais) com a espessura e o nível da laje e a ponta aberta; vista na seta do corte (para o início da viga),
# a laje da direita do eixo fica à esquerda do desenho (V201, V206) e a da esquerda à direita (V205, V209).
def test_lajes_encostadas_vao_ao_corte():
    from test_fatia_laje import caso
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.vigas import processamento as vp
    proj, ed, ter, laje = caso()
    laje.rebaixo = 0.05                    # 5 cm abaixo do topo da viga: a aba desce junto
    proc = vp.processar_pavimento(proj, ed, ter.id, servico=False)
    v1 = next(v for v in proc.vigas.values() if v.nome == "V1")         # (0, 0) → (7, 0): a laje fica à esquerda
    assert [t[2:] for t in v1.entrada.lajes_lado] == [("esq", pytest.approx(0.05), pytest.approx(0.10))]
    v = vd._Viga(v1.dimensionamento, v1.armacao)
    corte = v.cortes[0]
    assert corte.lajes == (("esq", pytest.approx(5.0), pytest.approx(10.0)),)
    abas = v.abas_do_corte(corte)
    assert abas == {"esq": [], "dir": [(pytest.approx(5.0), pytest.approx(10.0))]}       # à direita do desenho
    bw, h = v.sec(20.0), v.sec(60.0)
    a = v.sec(vd.ABA_CORTE)
    pts, abertas = v.contorno_do_corte(0.0, 0.0, bw, h, abas)
    y15, y5 = -v.sec(15.0), -v.sec(5.0)
    esperado = [(0, -h), (bw, -h), (bw, y15), (bw + a, y15), (bw + a, y5), (bw, y5), (bw, 0), (0, 0)]
    assert [c for q in pts for c in q] == pytest.approx([c for q in esperado for c in q])
    assert abertas == {3}                                                # a ponta da aba, sem linha
    trechos = vd._trechos_abertos(pts, abertas)
    assert len(trechos) == 1 and tuple(trechos[0][0]) == pytest.approx((bw + a, y5))
    assert tuple(trechos[0][-1]) == pytest.approx((bw + a, y15))


def test_corte_sem_laje_fica_retangular():
    from estructo.aplicacoes import viga_desenho as vd
    pts, abertas = vd._Viga.contorno_do_corte(type("S", (), {"sec": lambda self, x: x / vd.S})(), 0.0, 0.0, 1.0, 2.0, {"esq": [], "dir": []})
    assert pts == [(0.0, -2.0), (1.0, -2.0), (1.0, 0.0), (0.0, 0.0)] and abertas == set()
    assert vd._trechos_abertos(pts, abertas) == [pts]
