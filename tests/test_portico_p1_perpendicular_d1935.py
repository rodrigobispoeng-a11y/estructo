"""D-1935 e D-1936 (VI.10b3n, 11/12/2026): deriva da Cobertura da OBRA-2 sob cargas verticais igual à do TQS.

Oráculo de engenharia: o pórtico do TQS V26 da OBRA-2 em Modelo IV (ESPACIAL/FOR0001.POR e .RSX, caso 5 «Todas
permanentes e acidentais dos pavimentos - VTN», pasta privada):
- D-1935: a ligação P1 é um trecho horizontal PERPENDICULAR à viga (barra 542 do P23: nó 474 da viga → nó 313 do
  pilar, material RIGID, seção do tipo 7, «0,10»; barra 508 do P19: 0,10 m para o lado e a 509 rígida de volta), e a
  rotação vertical da viga passa pela TORÇÃO dele; o cortante da viga não o flete;
- D-1936: as vigas com laje da Cobertura têm Iz = 10 m⁴ (campo da seção, 117 barras); as do Térreo, sem laje, 0.
Corpo rígido por bloco da Cobertura (o oeste e o leste não têm viga entre si), Estructo antes → depois × TQS:
leste uy 0,041 → 0,519 × 0,521 mm, rz 2,36 → 2,70 × 2,65·10⁻⁵, resíduo 0,157 → 0,003 × 0,003 mm.

Oráculo do solver (conta à mão, trabalhos virtuais; Timoshenko & Gere, *Mecânica dos Sólidos*): balanço horizontal de
comprimento L e inércia I, carga uniforme q vertical, ligação P1 de comprimento a e inércia I_f na base engastada.
- Perpendicular: a ligação é uma mola de rotação pura, k = G·J/a com J = 1,4·I_f (fator do TQS, D-188), G = E/2,4
  (NBR 6118:2023, 8.2.9, ν = 0,2); o momento na base q·L²/2 gira a viga de θ = q·L²/(2·k) e
      δ = q·L⁴/(8·E·I) + θ·L = q·L⁴/(8·E·I) + q·L³·a/(2·1,4·G·I_f).
  O trecho é rígido na flexão (100 × a inércia da viga em 0,10 m): a parcela dele fica abaixo de 10⁻⁶ do total.
- Ao longo da viga (critério 0, D-997): na ligação, à distância s do engaste, M(s) = q·L·(L/2 − s), m(s) = L − s,
      δ = q·L⁴/(8·E·I) + q·L/(E·I_ef)·(L²a/2 − 3La²/4 + a³/3), I_ef = 1,4·I_f·G/E;
  os termos −3La²/4 + a³/3 são o cortante q·L passando pela ligação (que a perpendicular não tem).
"""
from dataclasses import replace

import pytest

from estructo.analitico import cargas, portico
from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio
from test_grelha_pavimento import _caso
from test_solver_snapshot import E_POR, _pilar_isolado

L, A_P1, Q = 3.0, 0.10, 2.0
I_VIGA = 0.20 * 0.60 ** 3 / 12
I_F = I_VIGA / 50
G_POR = E_POR / 2.4


def _balanco(perpendicular: float | None):
    """O pilar isolado deitado: barra de (0; 0; 0) a (3; 0; 0), seção com Iy = Iz = I_VIGA (sem ambiguidade de eixo),
    ligação P1 na ponta i (base engastada), q vertical para baixo."""
    s = _pilar_isolado()
    topo = next(n for n in s.nos if abs(n.z - L) < 1e-9)
    nos = tuple(replace(n, x=L, z=0.0) if n.id == topo.id else n for n in s.nos)
    sec = replace(s.secoes[0], iy=I_VIGA, iz=I_VIGA, iyz=0.0)
    mola = ct.MolaLigacao("teste", 1.5, 1.0, True, comprimento=A_P1, inercia=I_F, fator_torcao=1.4)
    b = replace(s.barras[0], v_ref=(0.0, 0.0, 1.0), secao_id=sec.id, mola_i=mola)
    par = tuple(x for x in s.parametros if x.chave != "portico_p1_perpendicular")
    if perpendicular is not None:
        par += (ct.Parametro("portico_p1_perpendicular", perpendicular, "teste"),)
    s = replace(s, nos=nos, secoes=(sec,) + tuple(x for x in s.secoes[1:]), barras=(b,), parametros=par,
                casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),),
                cargas=(ct.CargaBarra("Q1", "Lateral", b.id, (0.0, 0.0, -Q), ()),))
    return ct.com_hash(s), topo.id


def _flecha(perpendicular):
    s, topo = _balanco(perpendicular)
    r = ss.resolver_snapshot(s, "Lateral")
    return -r.deslocamentos[topo][2], r


def test_ligacao_perpendicular_e_mola_de_rotacao_pura():
    delta, r = _flecha(1.0)
    esperado = Q * L ** 4 / (8 * E_POR * I_VIGA) + Q * L ** 3 * A_P1 / (2 * 1.4 * G_POR * I_F)
    assert delta == pytest.approx(esperado, rel=1e-5)
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(Q * L, rel=1e-9)


def test_criterio_zero_volta_a_ligacao_ao_longo_da_viga():
    i_ef = 1.4 * I_F * G_POR / E_POR
    extra = L ** 2 * A_P1 / 2 - 3 * L * A_P1 ** 2 / 4 + A_P1 ** 3 / 3
    esperado = Q * L ** 4 / (8 * E_POR * I_VIGA) + Q * L / (E_POR * i_ef) * extra
    assert _flecha(0.0)[0] == pytest.approx(esperado, rel=1e-9)
    # snapshot sem o parâmetro (gravado antes da D-1935): o de antes
    assert _flecha(None)[0] == pytest.approx(esperado, rel=1e-9)


def test_cortante_na_ligacao_nao_gira_a_viga():
    """Carga concentrada vertical P no ponto da ligação (ponta física da viga, x = 0+). Perpendicular: nenhum momento
    passa pela mola e a ponta livre só desce o que o trecho rígido flete, P·a³/(3·E·100·I). Ao longo da viga: o
    cortante P flete o trecho de 0,10 m e a viga gira para cima (conta no teste)."""
    P = 10.0
    for perpendicular in (1.0, 0.0):
        s, topo = _balanco(perpendicular)
        s = ct.com_hash(replace(s, cargas=(), cargas_concentradas=(
            ct.CargaConcentrada("C1", "Lateral", s.barras[0].id, 0.0, (0.0, 0.0, -P), (0.0, 0.0, 0.0), ()),)))
        delta = -ss.resolver_snapshot(s, "Lateral").deslocamentos[topo][2]
        if perpendicular:
            # só a flexão do próprio trecho rígido (balanço de comprimento a, I = 100 × I da viga, carga na ponta)
            assert delta == pytest.approx(P * A_P1 ** 3 / (3 * E_POR * ss.RIGIDEZ_P1_PERPENDICULAR * I_VIGA), rel=1e-6)
        else:
            # P em x = 0 chega ao nó da viga (x = a) pelo offset rígido: na ligação M(s) = −P·s; com m(s) = L − s,
            # δ = −P/(E·I_ef)·∫₀ᵃ s·(L − s) ds = −P·(L·a²/2 − a³/3)/(E·I_ef): a ponta SOBE (o giro espúrio)
            i_ef = 1.4 * I_F * G_POR / E_POR
            assert delta == pytest.approx(-P * (L * A_P1 ** 2 / 2 - A_P1 ** 3 / 3) / (E_POR * i_ef), rel=1e-9)


def _portico(modelo=None, crit=()):
    proj, ed, _cob, _laje = _caso(plastifica=False)
    if modelo:
        ed.modelo_estrutural = modelo
    proj.criterios.append(Criterio("portico_secao_t", 0.0, "edifício", ed.id))
    for k, v in crit:
        proj.criterios.append(Criterio(k, v, "edifício", ed.id))
    return cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))


def test_gerador_grava_a_ligacao_perpendicular_por_padrao():
    par = {p.chave: p.valor for p in _portico().parametros}
    assert par["portico_p1_perpendicular"] == pytest.approx(1.0)
    par = {p.chave: p.valor for p in _portico(crit=(("portico_p1_perpendicular", 0.0),)).parametros}
    assert par["portico_p1_perpendicular"] == pytest.approx(0.0)


def _iz_vigas(snap):
    secoes = {s.id: s for s in snap.secoes}
    return {round(secoes[b.secao_id].iz * m[2], 9) for b in snap.barras if b.origem[0].motivo == "trecho_viga"
            for _c, m in b.modificadores}


def test_iv_vigas_com_laje_tem_inercia_lateral_fixa_do_p16():
    """D-1936: no Modelo IV (pelo modelo, padrão) a viga com laje fica com Iz = P16 = 10 m⁴, qualquer que seja a seção;
    com o critério 0, o P16 multiplica a da seção (regra antiga): 10 × Iz da seção, outro valor."""
    assert _iz_vigas(_portico("IV")) == {10.0}
    antigo = _iz_vigas(_portico("IV", (("portico_inercia_lateral_vigas", 0.0),)))
    assert antigo and 10.0 not in antigo
    assert _iz_vigas(_portico("IV", (("portico_diafragma_fator_iz", 20.0),))) == {20.0}


def test_portico_resolve_e_fecha_o_equilibrio():
    p = _portico("IV")
    r = ss.resolver_snapshot(p, "PP")
    rigido = ss.resolver_snapshot(_portico("IV", (("portico_flexibilizar_ligacoes", 0.0),)), "PP")
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(sum(v[2] for v in rigido.reacoes.values()), rel=1e-6)
