"""D-1420: pilar que nasce sobre outro pilar com excentricidade (Botanique, «P702 26 NAS AP20» na 09-PENTHOUSE_01).

No TQS (ESPACIAL/FOR0001.POR da obra), a barra do 1º lance do P702 vai do topo dele (nó 11934) ao topo do P20 (nó 11571)
com offset rígido de (0,275; −0,500) m na base, e a V712 apoia só no P20; o P929, que nasce sobre o P702, igual. No
Estructo o P702 virava «Viga» (o centro dele fica fora da seção do P20, então a C-05 não achava o pilar embaixo), a viga
não fazia nó nele (passa pelo P20) e o pórtico ficava sem caminho até um apoio (K2-SEM-APOIO: L801, L902, P702).
Além disso, todo pilar «Pilar, sapata, …» ganhava no pórtico um vínculo de fundação na base, no meio do prédio.

Caso (oráculo à mão, geometria do LDF em cm): N0 (cota 0), N1 (3 m) e N2 (6 m). P1 25 × 120 no nó 3 (200; 0) com
BASE 12,5/10: seção x 187,5..212,5, y −10..110, centro (200; 50). P2 80 × 20 no mesmo nó com BASE 15/10: seção
x 185..265, y −10..10, centro (225; 0), «NAS AP1» em N1. Nenhum centro dentro da outra seção; área comum = 25 × 20 cm
= 0,05 m². A V1 (nós 1 → 2, y = 0) passa sob o P2 em N1 (centro na faixa dela: antes virava «Viga»).
"""
import pytest

from estructo.analitico import portico
from estructo.geometria import poligonos as pg
from estructo.modelo import Obra, Projeto
from estructo.modelo import consistencia_planta as cp
from estructo.modelo import elementos as el
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

FATOR = 9.80665
NOS = " 1 0.0, 0.0\n 2 400.0, 0.0\n 3 200.0, 0.0\n"


def _ldf(pilares: str, dims: str, vigas: str = "", vdims: str = "") -> str:
    return NOS.join(["GEOMETRIA\n", vigas + pilares + "FIM\nDIMENSOES\n" + vdims + dims + "FIM\n"])


P1 = "  P1 R 25.0/120.0 BASE 12.5,10.0\n"
P2 = "  P2 R 80.0/20.0 BASE 15.0,10.0\n"


def _edificio(apoio: str = "AP1"):
    n0 = _ldf("  P1 3 NAS\n", P1)
    n1 = _ldf(f"  P1 3 MOR\n  P2 3 NAS {apoio}\n", P1 + P2, "  V1 EIXO 1N 2N\n", "  V1 S1 20.0/50.0\n")
    n2 = _ldf("  P2 3 MOR\n", P2, "  V2 EIXO 1N 2N\n", "  V2 S1 20.0/50.0\n")
    plantas = [PlantaTQS(f"N{k}", "Outro", 3.0 * k, 3.0, ler_ldf(t, FATOR)) for k, t in enumerate((n0, n1, n2))]
    e, _avisos = edificio_de_ldf("T", plantas, 25.0)
    return e


def _pilar(e, nome):
    return next(p for p in e.pilares if p.nome == nome)


def test_area_comum_a_mao():
    a = [(1.875, -0.10), (2.125, -0.10), (2.125, 1.10), (1.875, 1.10)]
    b = [(1.85, -0.10), (2.65, -0.10), (2.65, 0.10), (1.85, 0.10)]
    assert pg.area_comum(a, b) == pytest.approx(0.25 * 0.20)
    encostado = [(2.125, -0.10), (2.925, -0.10), (2.925, 0.10), (2.125, 0.10)]
    assert pg.area_comum(a, encostado) == 0.0              # só a face em comum: justapostos
    assert pg.area_comum(a, [(5, 5), (6, 5), (6, 6)]) == 0.0


def test_importacao_respeita_nas_ap_pilar():
    e = _edificio()
    p2 = _pilar(e, "P2")
    assert (p2.x, p2.y) == pytest.approx((2.25, 0.0))
    assert p2.nasce_em == el.APOIOS_PILAR[3]               # antes: «Viga» (a V1 passa sob o centro)
    assert cp.apoio_do_pilar(e, p2)                        # C-05 pela área comum


def test_c05_so_com_area_comum():
    e = _edificio()
    p2 = _pilar(e, "P2")
    p2.x = 2.125 + 0.40                                    # face esquerda do P2 na face direita do P1: só encosta
    assert not cp.apoio_do_pilar(e, p2)
    p2.x = 2.125 + 0.40 - 0.01                             # 1 cm de área comum: apoia
    assert cp.apoio_do_pilar(e, p2)


def _portico_de(e):
    proj = Projeto(obra=Obra("T", autores=["x"]), edificios=[e])
    g = portico._Gerador(proj, e)
    return g, g.gerar()


def test_portico_liga_a_base_ao_topo_do_de_baixo():
    e = _edificio()
    g, s = _portico_de(e)
    assert [d.codigo for d in s.diagnosticos if d.gravidade == "erro"] == []
    nomes = {p.id: p.nome for p in e.pilares}
    apoiados = sorted({nomes[o.elemento_id] for v in s.vinculos for o in v.origem if o.elemento_id in nomes})
    assert apoiados == ["P1"]                              # o P2 sem vínculo de fundação na cota 3 m
    (elo,) = [b for b in s.barras if b.tipo == "elo_rigido" and b.origem[0].motivo == "pilar_sobre_pilar"]
    pontos = sorted([g.xyz(elo.no_i), g.xyz(elo.no_j)])
    assert pontos == [pytest.approx((2.0, 0.5, 3.0)), pytest.approx((2.25, 0.0, 3.0))]   # topo do P1, base do P2
    assert any(d.codigo == "K2-SOBRE-PILAR" and "P2" in d.mensagem and "P1" in d.mensagem for d in s.diagnosticos)


def test_viga_do_nivel_apoia_no_de_baixo():
    """Como a V712 do TQS: a viga do nível em que o de cima nasce apoia só no de baixo (nó no topo do P1)."""
    e = _edificio()
    g, s = _portico_de(e)
    base_p2 = g.base_pilar[_pilar(e, "P2").id]
    v1 = next(v for p in e.pavimentos for v in p.vigas if v.nome == "V1")
    nos_v1 = {n for b in s.barras if any(o.elemento_id == v1.id for o in b.origem) for n in (b.no_i, b.no_j)}
    assert base_p2 not in nos_v1


def test_sem_pilar_embaixo_continua_o_vinculo():
    """Sapata, bloco ou nada embaixo: o «Pilar, sapata, …» fica com o vínculo da base de sempre."""
    e = _edificio()
    p2 = _pilar(e, "P2")
    p2.x = 3.5                                             # longe do P1
    _g, s = _portico_de(e)
    nomes = {p.id: p.nome for p in e.pilares}
    assert "P2" in {nomes[o.elemento_id] for v in s.vinculos for o in v.origem if o.elemento_id in nomes}
    assert not any(b.tipo == "elo_rigido" and b.origem[0].motivo == "pilar_sobre_pilar" for b in s.barras)
