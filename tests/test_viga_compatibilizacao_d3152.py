"""D-3152 (VI.11f4m): viga «de compatibilização» com a armadura mínima em todos os apoios e vãos, como o RELGER do TQS.

Oráculos: as listagens das V313 (OBRA-10) e V206 (OBRA-2) e, à mão, 0,15 % · 10 · 45 = 0,675 cm² (17.3.5.2.1)."""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, VIGA, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga


def _par(compat, **k):
    return replace(dm.ParametrosViga(fck=30.0), negativo_desprezivel_apoio_viga=0.28, fracao_vao_apoio_sem_negativo=1.0 / 7.0,
                   bitolas_d=(10.0,), negativo_por_lado=True, compatibilizacao=compat, **k)


def _viga(momentos, b=0.10, h=0.45, tipos=(PILAR, VIGA), x=(0.0, 2.0, 4.0)):
    ap = (ApoioViga("A", tipos[0], -0.05, 0.05), ApoioViga("B", tipos[1], 3.95, 4.05))
    ent = VigaEntrada("V", "V", b, h, 4.0, ap, (VaoViga(1, 0.05, 3.95, ap[0], ap[1]),))
    return ent, EsforcoViga("V", DIGITADO, (DiagramaViga("ELU1", ELU, x, momentos, (0.0,) * len(x)),))


def _as(r):
    return {s.rotulo: s.resultado.as_adotada for s in (*r.flexao, *r.flexao_lados)}


def test_sem_negativo_de_calculo_leva_a_minima_nos_apoios():
    # V313: M de 0,1 kN·m nas pontas; o RELGER dá 0,68 cm² nos dois apoios e 0,70 no vão
    ent, esf = _viga((-0.1, 1.0, -0.1))
    comum = _as(dm.dimensionar_viga(ent, esf, _par(False)))
    assert comum["Apoio A"] < 0.3 and "Apoio B" not in comum                  # D-3134 e D-2352
    r = dm.dimensionar_viga(ent, esf, _par(True))
    a = _as(r)
    assert {"Vão 1", "Apoio A", "Apoio B", "Apoio A (dir.)", "Apoio B (esq.)"} <= set(a)
    assert all(v == pytest.approx(0.675, abs=1e-6) for v in a.values())
    assert not any(dm.AVISO_SEM_NEGATIVO in t for t in r.avisos)


def test_vao_sem_positivo_tambem():
    ent, esf = _viga((-3.0, -2.0, -3.0))
    assert "Vão 1" not in _as(dm.dimensionar_viga(ent, esf, _par(False)))
    assert _as(dm.dimensionar_viga(ent, esf, _par(True)))["Vão 1"] == pytest.approx(0.675, abs=1e-6)


def test_momento_maior_que_o_da_minima_continua_valendo():
    # mais seguro que o TQS, que ignora o momento da análise nestas vigas
    ent, esf = _viga((-0.1, 25.0, -0.1))
    sem, com = (_as(dm.dimensionar_viga(ent, esf, _par(c)))["Vão 1"] for c in (False, True))
    assert com == pytest.approx(sem) and com > 1.0


def test_minima_do_apoio_com_a_mesa_do_vao():
    # V206 da OBRA-2, vão 2: 14 × 35, BCs 0,55 e laje de 12: As do apoio 1,75 cm², mesmo com o momento perto de zero
    ap = (ApoioViga("A", VIGA, -0.07, 0.07), ApoioViga("B", VIGA, 6.68, 6.82))
    mesa = ((0.0, 6.75, 0.205, 0.12, 0.205, 0.12),)
    ent = VigaEntrada("V", "V", 0.14, 0.35, 6.75, ap, (VaoViga(1, 0.07, 6.68, ap[0], ap[1]),), mesas=mesa)
    esf = EsforcoViga("V", DIGITADO, (DiagramaViga("ELU1", ELU, (0.0, 3.4, 6.75), (-0.05, 1.0, -0.05), (0.0,) * 3),))
    par = _par(True, cobrimento=0.02, materiais_kgf_tqs=True)           # Cob/S=2.0 e fck=300 kgf/cm² do RELGER
    par = replace(par, crit=replace(par.crit, mesa_apoio_extremo_tqs=True))
    assert _as(dm.dimensionar_viga(ent, esf, par))["Apoio A"] == pytest.approx(1.75, abs=0.025)


def test_balancos_e_mesas_diferentes_dos_dois_lados():
    # V201 da OBRA-2 (RELGER): 14 × 35, balanço + vão + balanço, BCs 0,47 / 0,46 / 0,34, laje de 12; As 1,57 | 1,57 e 1,55 | 1,24
    # em cima e 1,31 embaixo do vão; nada embaixo dos balanços. No apoio junto do balanço o Estructo fica com a do vão interno
    ap = (ApoioViga("A", VIGA, 1.47, 1.61), ApoioViga("B", VIGA, 6.75, 6.89))
    vaos = (VaoViga(1, 0.0, 1.47, None, ap[0]), VaoViga(2, 1.61, 6.75, ap[0], ap[1]), VaoViga(3, 6.89, 7.8, ap[1], None))
    mesas = tuple((a, b, m, 0.12, m, 0.12) for a, b, m in ((0.0, 1.54, 0.165), (1.54, 6.82, 0.16), (6.82, 7.8, 0.10)))
    ent = VigaEntrada("V", "V", 0.14, 0.35, 7.8, ap, vaos, mesas=mesas)
    esf = EsforcoViga("V", DIGITADO, (DiagramaViga("ELU1", ELU, (0.0, 4.0, 7.8), (0.0, 0.0, 0.0), (0.0,) * 3),))
    par = _par(True, cobrimento=0.02, materiais_kgf_tqs=True)
    par = replace(par, crit=replace(par.crit, as_min_t_pela_alma=False))         # padrão do projeto (D-2251)
    a = _as(dm.dimensionar_viga(ent, esf, par))
    assert a["Vão 2"] == pytest.approx(1.31, abs=0.02)
    assert a["Apoio A"] == pytest.approx(1.56, abs=0.03) and a["Apoio B"] == pytest.approx(1.55, abs=0.03)
    assert "Vão 1" not in a and "Vão 3" not in a


def test_barra_do_negativo_nos_dois_apoios():
    ent, esf = _viga((-0.1, 1.0, -0.1), b=0.14)
    sem, com = ({b.descricao for b in am.armar_viga(dm.dimensionar_viga(ent, esf, _par(c))).barras} for c in (False, True))
    assert "negativo de B (longo)" in com and "negativo de B (longo)" not in sem


def test_minima_do_apoio_dentro_da_barra_do_vizinho_nao_se_repete():
    # V209 da OBRA-2: vão curto na ponta; a barra do apoio interno vai até o extremo e serve à mínima dele
    ap = tuple(ApoioViga(n, VIGA, x - 0.07, x + 0.07) for n, x in (("A", 0.0), ("B", 1.56), ("C", 8.31)))
    vaos = (VaoViga(1, 0.07, 1.49, ap[0], ap[1]), VaoViga(2, 1.63, 8.24, ap[1], ap[2]))
    ent = VigaEntrada("V", "V", 0.14, 0.35, 8.31, ap, vaos)
    esf = EsforcoViga("V", DIGITADO, (DiagramaViga("ELU1", ELU, (0.0, 1.56, 5.0, 8.31), (0.0, -13.0, 9.0, 0.0), (0.0,) * 4),))
    r = dm.dimensionar_viga(ent, esf, _par(True))
    arm = am.armar_viga(r)
    cima = [b for b in arm.barras if b.face == "superior" and b.papel == "principal" and b.s0 <= 0.0]
    assert "Apoio A" in _as(r) and len(cima) == 1 and cima[0].gancho_e > 0


def test_vem_do_detalhar_da_viga_e_do_criterio():
    from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto
    from estructo.modelo.elementos import DETALHAR_VIGA, Viga
    from estructo.vigas import processamento as pr
    v = Viga(nome="V1", detalhar=DETALHAR_VIGA[2])
    pav = Pavimento(nome="Tipo", vigas=[v])
    ed = Edificio(nome="E", pavimentos=[pav])
    proj = Projeto(obra=Obra("x", autores=["x"]), edificios=[ed])
    assert pr.parametros_da_viga(proj, ed, pav, v).compatibilizacao
    v.detalhar = DETALHAR_VIGA[0]
    assert not pr.parametros_da_viga(proj, ed, pav, v).compatibilizacao
    v.detalhar = DETALHAR_VIGA[2]
    proj.criterios.append(Criterio("vigas_compatibilizacao_armadura_minima", False, "edifício", ed.id))
    assert not pr.parametros_da_viga(proj, ed, pav, v).compatibilizacao
