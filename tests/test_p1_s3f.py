"""S.3f (P1, D-188): trecho flexível de 0,10 m na ponta da viga do pórtico, com a inércia medida no CT-D1 (TQS V26.8.42,
rodadas D1-0 e D1-1): I = 0,75·Leqv·Capo³/12·Σ(1/Lᵢ)/REDMOL·(E_grelha/E_pórtico), Leqv = mín(LEPMOV·bw; Lapo).

Oráculos independentes (conta à mão no próprio teste):
- solver (S.13d2, D-997, decisão do Eng. Rodrigo em 29/11/2026: a ligação P1 é uma barra de comprimento a entre o nó do
  pilar e um nó próprio da viga, ao longo do eixo da viga, com I_f na flexão vertical e as outras propriedades da viga;
  o trecho deformável da viga não muda, o offset da ponta leva a ponta física de volta ao lugar). Barra em balanço de
  comprimento L e inércia I, carga uniforme q, carga unitária na ponta (Timoshenko & Gere, *Mecânica dos Sólidos*,
  trabalhos virtuais, δ = ∫ M·m/(E·I) dx):
  - ligação na base (engastada): na ligação, a uma distância s do engaste, a barra entrega a resultante q·L aplicada
    a L/2 do engaste, então M(s) = q·L·(L/2 − s) e m(s) = L − s; δ = q·L⁴/(8·E·I) + q·L/(E·I_f)·∫₀ᵃ (L/2 − s)(L − s) ds,
    ∫₀ᵃ (L/2 − s)(L − s) ds = L²a/2 − 3La²/4 + a³/3;
  - ligação na ponta livre: a ligação não tem esforço e só translada a ponta, δ = q·L⁴/(8·E·I).
- gerador: pilares 0,20 × 0,20 nos cantos, vigas 0,20 × 0,50, um lance de 3,00 m abaixo da Cobertura (Σ = 1/3),
  LEPMOV 1,5 → Leqv = mín(0,30; 0,20) = 0,20; Capo = 0,20; REDMOL 1; E_pórtico/E_grelha = 1,1:
  I = 0,75 × 0,20 × 0,20³/12 × (1/3) / 1 / 1,1 = 3,0303·10⁻⁵ m⁴.
"""
from dataclasses import replace

import pytest

from estructo.analitico import cargas, portico
from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio
from test_grelha_pavimento import _caso
from test_solver_snapshot import E_POR, _com_carga_lateral, _pilar_isolado

# D-2330: oráculos com o peso próprio do pórtico pelo volume sem os encontros
pytestmark = pytest.mark.usefixtures("pp_portico_pelo_volume_antes_d2330")

L, A_P1, Q = 3.0, 0.10, 2.0
I_FORTE = 0.20 * 0.60 ** 3 / 12          # pilar 20 × 60: carga em Y flete pela dimensão de 0,60 (iy local)
I_FRACO = 0.60 * 0.20 ** 3 / 12


def _com_p1(s, ponta, inercia):
    mola = ct.MolaLigacao("teste", 1.5, 1.0, True, comprimento=A_P1, inercia=inercia)
    b = replace(s.barras[0], **{f"mola_{ponta}": mola})
    return ct.com_hash(replace(s, barras=(b,)))


@pytest.mark.parametrize("ponta", ["i", "j"])
def test_balanco_com_trecho_flexivel(ponta):
    i_f = I_FORTE / 50
    s = _com_carga_lateral(_com_p1(_pilar_isolado(), ponta, i_f), (0.0, Q, 0.0))
    r = ss.resolver_snapshot(s, "Lateral")
    topo = next(n.id for n in s.nos if abs(n.z - L) < 1e-9)
    base = next(n.id for n in s.nos if abs(n.z) < 1e-9)
    extra = L ** 2 * A_P1 / 2 - 3 * L * A_P1 ** 2 / 4 + A_P1 ** 3 / 3      # ∫₀ᵃ (L/2 − s)(L − s) ds
    if ponta == "i":
        esperado = Q * L ** 4 / (8 * E_POR * I_FORTE) + Q * L / (E_POR * i_f) * extra
    else:
        esperado = Q * L ** 4 / (8 * E_POR * I_FORTE)
    assert r.deslocamentos[topo][1] == pytest.approx(esperado, rel=1e-9)
    assert r.reacoes[base][1] == pytest.approx(-Q * L, rel=1e-9)
    assert abs(r.reacoes[base][3]) == pytest.approx(Q * L ** 2 / 2, rel=1e-9)
    # a outra flexão é a da barra também na ligação (Iz da viga): δ = qL⁴/(8EI) + q·L/(E·I)·∫ na ligação da base
    s2 = _com_carga_lateral(_com_p1(_pilar_isolado(), ponta, i_f), (Q, 0.0, 0.0))
    r2 = ss.resolver_snapshot(s2, "Lateral")
    esperado2 = Q * L ** 4 / (8 * E_POR * I_FRACO) + (Q * L / (E_POR * I_FRACO) * extra if ponta == "i" else 0.0)
    assert r2.deslocamentos[topo][0] == pytest.approx(esperado2, rel=1e-9)
    # esforços da barra nas pontas do trecho deformável: cortante q·L na base, zero no topo
    esf = r.esforcos[s.barras[0].id]
    assert max(abs(esf[1]), abs(esf[2])) == pytest.approx(Q * L, rel=1e-9)
    assert max(abs(v) for v in esf[6:]) == pytest.approx(0.0, abs=1e-6)


def test_trecho_maior_que_a_barra_bloqueia():
    s = _com_carga_lateral(_pilar_isolado(), (0.0, Q, 0.0))
    mola = ct.MolaLigacao("teste", 1.5, 1.0, True, comprimento=1.6, inercia=1e-4)
    s = ct.com_hash(replace(s, barras=(replace(s.barras[0], mola_i=mola, mola_j=mola),)))
    erros, _avisos = ss.capacidades(s, "Lateral")
    assert any(e.codigo == "S2-MOLA-LIGACAO" for e in erros)


def test_mola_sem_trecho_ainda_bloqueia():
    s = _com_carga_lateral(_pilar_isolado(), (0.0, Q, 0.0))
    s = ct.com_hash(replace(s, barras=(replace(s.barras[0], mola_i=ct.MolaLigacao("sem fórmula", 1.5, 1.0)),)))
    erros, _avisos = ss.capacidades(s, "Lateral")
    assert any(e.codigo == "S2-MOLA-LIGACAO" for e in erros)


def _portico():
    proj, ed, cob, _laje = _caso(plastifica=False)
    proj.criterios.append(Criterio("portico_secao_t", 0.0, "edifício", ed.id))
    return proj, ed, cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))


def test_inercia_do_trecho_p1_no_portico():
    _proj, _ed, p = _portico()
    esperado = 0.75 * 0.20 * 0.20 ** 3 / 12 * (1 / 3.0) / 1.0 / 1.1
    vigas = [b for b in p.barras if b.origem[0].motivo == "trecho_viga"]
    assert len(vigas) == 4
    for b in vigas:
        for m in (b.mola_i, b.mola_j):
            assert m.comprimento == pytest.approx(0.10)
            assert m.inercia == pytest.approx(esperado, rel=1e-6)


def test_portico_com_p1_resolve_e_fecha_o_equilibrio():
    """Com o P1 ligado (padrão) o pórtico resolve; a soma das reações verticais é o peso próprio: vigas entre as faces
    dos pilares, 2 × 3,80 + 2 × 2,30 = 12,20 m de 0,20 × 0,50, e pilares 4 × 0,20 × 0,20 × 3,00, γ = 25 kN/m³."""
    _proj, _ed, p = _portico()
    r = ss.resolver_snapshot(p, "PP")
    total = 25.0 * (12.20 * 0.20 * 0.50 + 4 * 0.20 * 0.20 * 3.00)
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(total, rel=1e-6)
    # o P1 deixa a ligação menos rígida: o pilar recebe menos momento da viga, e a base, menos momento
    proj, ed, _p = _portico()
    proj.criterios.append(Criterio("portico_flexibilizar_ligacoes", 0.0, "edifício", ed.id))
    rigido = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    r_rigido = ss.resolver_snapshot(rigido, "PP")

    def momentos(res):
        return sum(abs(v[3]) + abs(v[4]) for v in res.reacoes.values())
    assert 0.0 < momentos(r) < momentos(r_rigido)


def _integral(p, a, b):
    """∫ p(x) dx de a a b, pela primitiva do polinômio (numpy.polynomial)."""
    P = p.integ()
    return P(b) - P(a)


def test_carga_parcial_no_balanco_com_a_ligacao_na_base():
    """Revisão do S.3f, refeita no S.13d2 (D-997): q em Y de x = 0 a b = 1,0 no balanço com a ligação P1 na base.
    Trabalhos virtuais: na barra, para x < b, M(x) = q·(b − x)²/2, m(x) = L − x (M = 0 para x > b); na ligação, a
    resultante q·b a b/2 do engaste, M(s) = q·b·(b/2 − s), m(s) = L − s. Então
    δ = q/(2E·I)·∫₀ᵇ (b − x)²(L − x) dx + q·b/(E·I_f)·∫₀ᵃ (b/2 − s)(L − s) ds, integrais de polinômio feitas no teste."""
    from numpy.polynomial import Polynomial as Pol
    b, i_f = 1.0, I_FORTE / 50
    s = _com_p1(_pilar_isolado(), "i", i_f)
    s = replace(s, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),),
                cargas=(ct.CargaBarra("Q1", "Lateral", s.barras[0].id, (0.0, Q, 0.0), (), (0.0, b)),))
    r = ss.resolver_snapshot(s, "Lateral")
    topo = next(n.id for n in s.nos if abs(n.z - L) < 1e-9)
    barra = Pol([b, -1.0]) ** 2 * Pol([L, -1.0])
    ligacao = Pol([b / 2, -1.0]) * Pol([L, -1.0])
    esperado = Q / (2 * E_POR * I_FORTE) * _integral(barra, 0.0, b) + Q * b / (E_POR * i_f) * _integral(ligacao, 0.0, A_P1)
    assert r.deslocamentos[topo][1] == pytest.approx(esperado, rel=1e-9)


def test_concentrada_na_ponta_dentro_da_tolerancia_nao_se_perde():
    """Revisão do S.3f: carga de 10 kN em L + 5·10⁻¹⁰ (dentro da tolerância de 1e-9 da checagem) com P1 nas duas pontas:
    a base devolve os 10 kN."""
    s = _com_p1(_com_p1(_pilar_isolado(), "i", I_FORTE / 50), "j", I_FORTE / 50)
    s = replace(s, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),),
                cargas_concentradas=(ct.CargaConcentrada("C1", "Lateral", s.barras[0].id, L + 5e-10,
                                                         (0.0, 10.0, 0.0), (0.0, 0.0, 0.0), ()),))
    r = ss.resolver_snapshot(s, "Lateral")
    assert sum(v[1] for v in r.reacoes.values()) == pytest.approx(-10.0, rel=1e-9)


def test_torcao_da_ligacao_do_tqs_na_flexao_vertical():
    """D-188 (decisão do Eng. Rodrigo em 29/11/2026, «mudar a D-188»): no TQS a ligação de 0,10 m fica perpendicular à
    viga e a rotação da viga passa pela torção dela, G·J/a com J = 1,4·I_f. Ao longo da viga, a mesma rigidez entra na
    flexão: I_ef = 1,4·I_f·G/E. Com G = E/2,4 (NBR 6118:2023, 8.2.9, ν = 0,2): I_ef = 1,4/2,4·I_f = 0,58333·I_f.
    Oráculo: o balanço do primeiro teste com I_ef no lugar de I_f (trabalhos virtuais, Timoshenko & Gere)."""
    i_f = I_FORTE / 50
    mola = ct.MolaLigacao("teste", 1.5, 1.0, True, comprimento=A_P1, inercia=i_f, fator_torcao=1.4)
    base = _pilar_isolado()
    s = _com_carga_lateral(ct.com_hash(replace(base, barras=(replace(base.barras[0], mola_i=mola),))), (0.0, Q, 0.0))
    r = ss.resolver_snapshot(s, "Lateral")
    topo = next(n.id for n in s.nos if abs(n.z - L) < 1e-9)
    i_ef = 1.4 / 2.4 * i_f
    extra = L ** 2 * A_P1 / 2 - 3 * L * A_P1 ** 2 / 4 + A_P1 ** 3 / 3
    esperado = Q * L ** 4 / (8 * E_POR * I_FORTE) + Q * L / (E_POR * i_ef) * extra
    assert r.deslocamentos[topo][1] == pytest.approx(esperado, rel=1e-9)


def test_fator_de_torcao_pelo_criterio_e_fora_do_hash_quando_zero():
    """O gerador grava o critério `portico_p1_fator_torcao` (padrão 1,4) na mola; com 0, o texto canônico é o de antes."""
    _proj, _ed, snap = _portico()
    molas = [m for b in snap.barras for m in (b.mola_i, b.mola_j) if m is not None and m.comprimento > 0]
    assert molas and all(m.fator_torcao == pytest.approx(1.4) for m in molas)
    sem = replace(snap, barras=tuple(replace(b, mola_i=replace(b.mola_i, fator_torcao=0.0) if b.mola_i else None,
                                             mola_j=replace(b.mola_j, fator_torcao=0.0) if b.mola_j else None)
                                     for b in snap.barras))
    assert '"fator_torcao"' not in ct.texto_canonico(sem)
    assert '"fator_torcao"' in ct.texto_canonico(snap)


def test_braco_rigido_do_lado_do_pilar():
    """D-1550 (VI.10d8, .POR da OBRA-4 lido): no TQS a ligação de 0,10 m começa no fim do trecho rígido que sai do centro
    do pilar; o braço rígido fica do lado do pilar, antes da ligação. Balanço de 3,00 m engastado no nó, com offset
    rígido e = 0,50 na base (o trecho deformável começa em z = e, Ld = 2,50) e a ligação P1 na base, q em Y no trecho
    deformável. Oráculo (trabalhos virtuais, Timoshenko & Gere, *Mecânica dos Sólidos*): a ligação fica entre z = e e
    z = e + a; nela M(s) = q·Ld·(e + Ld/2 − s) e m(s) = H − s, então
    δ = q·Ld⁴/(8·E·I) + q·Ld/(E·I_f)·∫ₑ^(e+a) (e + Ld/2 − s)(H − s) ds. Com o braço do lado da viga (antes), a
    integral ia de 0 a a e o balanço saía 62 % mais flexível."""
    e, h = 0.5, L
    ld = h - e
    s = _pilar_isolado()
    no_base = next(n for n in s.nos if abs(n.z) < 1e-9)
    off = ct.Offset("OFF-T", no_base.id, (0.0, 0.0, e), "eixo_pilar", (0.0, 0.0, e), "teste")
    s = ct.com_hash(replace(s, offsets=tuple(s.offsets) + (off,), barras=(replace(s.barras[0], offset_i="OFF-T"),)))
    i_f = I_FORTE / 50
    s = _com_carga_lateral(_com_p1(s, "i", i_f), (0.0, Q, 0.0))
    r = ss.resolver_snapshot(s, "Lateral")
    topo = next(n.id for n in s.nos if abs(n.z - h) < 1e-9)
    c = e + ld / 2

    def primitiva(x):          # ∫ (c − x)(h − x) dx = c·h·x − (c + h)·x²/2 + x³/3
        return c * h * x - (c + h) * x ** 2 / 2 + x ** 3 / 3

    integral = primitiva(e + A_P1) - primitiva(e)
    esperado = Q * ld ** 4 / (8 * E_POR * I_FORTE) + Q * ld / (E_POR * i_f) * integral
    assert r.deslocamentos[topo][1] == pytest.approx(esperado, rel=1e-9)
    assert sum(v[1] for v in r.reacoes.values()) == pytest.approx(-Q * ld, rel=1e-9)


def test_viga_nas_duas_abas_do_u_tem_um_no_por_lado():
    """D-1550 (OBRA-7, 10/12/2026): trecho de viga com as duas pontas no mesmo pilar em U (atravessa as duas abas sem nó
    no meio). Com o nó único da ligação por (pilar, viga, ocorrência), as duas pontas do trecho caíam no mesmo nó: o
    trecho não tinha rigidez e o pórtico ia a mecanismo com o braço rígido do lado do pilar. Cada lado ganha o seu nó
    da viga (as duas ligações do TQS, D-1421), e o trecho liga dois nós diferentes."""
    from estructo.modelo import Pavimento
    from estructo.normas import materiais_6118 as m6118
    from estructo.modelo import elementos as el
    from tests.test_portico_espacial import _pilar, _pilar_poligonal, _projeto
    from tests.test_portico_pilar_u_duas_abas_d1421 import U
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    p1 = _pilar_poligonal(ed, "P1", 0.0, 0.0, U, fund, fund)
    _pilar(ed, "P2", 0.075, -2.0, 0.20, 0.20, fund, fund)
    _pilar(ed, "P3", 0.075, 6.36, 0.20, 0.20, fund, fund)
    cob.vigas.append(el.Viga("VA", b=0.15, h=0.60, pontos=[(0.075, -2.0), (0.075, 0.125), (0.075, 4.235),
                                                            (0.075, 6.36)]))
    proj.criterios.append(Criterio("portico_flexibilizar_ligacoes", 1.0, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    no_p1 = {n for b in s.barras if any(o.elemento_id == p1.id for o in b.origem) for n in (b.no_i, b.no_j)}
    meio = [b for b in s.barras if b.no_i == b.no_j and b.no_i in no_p1]
    assert len(meio) == 1 and meio[0].mola_i is not None and meio[0].mola_j is not None
    s = ct.com_hash(replace(s, casos=(ct.CasoAnalise("T", "ELS"),)))
    m = ss._montar(s, "T", m6118.AGREGADO_PADRAO)
    i0, i1 = m.partes[meio[0].id]
    (el_meio,) = m.problema.elementos[i0:i1 + 1]
    assert el_meio.i != el_meio.j
