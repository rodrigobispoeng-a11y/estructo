"""S.2b2b: modelo do apoio do pilar na grelha pelo vínculo do pilar (print do TQS V22, Dados de pilares, aba
Grelha/Pavimento; DUVIDAS D-183 e D-185).

Oráculos: equilíbrio vertical (soma das reações = soma das cargas da grelha); lei da mola (reação = −k·u no GL da
mola); limites (mola de translação muito rígida e de rotação quase nula = apoio articulado, com o mesmo resultado).
"""
import pytest

from estructo.analitico import cargas
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio
from test_grelha_pavimento import _caso, _gerar

pytestmark = pytest.mark.usefixtures("pp_viga_pelo_volume_antes_d2329")   # D-2329: oráculos pelo volume


def _grelha(vinculo, mt=None, mr=None, desligar_criterios=False, so_p1=False, vigas=("V1", "V2", "V3", "V4"),
            **folgas):
    proj, ed, cob, _laje = _caso(plastifica=False, vigas=vigas)
    for p in ed.pilares[:1] if so_p1 else ed.pilares:
        p.vinculo, p.mola_translacao, p.mola_rotacao = vinculo, mt, mr
        for k, v in folgas.items():
            setattr(p, k, v)
    if desligar_criterios:
        for chave in ("grelha_apoio_elastico_independente", "grelha_apoio_laje_pilar_independente"):
            proj.criterios.append(Criterio(chave, 0.0, "edifício", ed.id))
    return cargas.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)


def _carga_total(g):
    """Conta à mão (γc = 25 kN/m³, NBR 6120:2019, tabela 1): laje no vão livre 25 × 0,12 × 3,80 × 2,30 = 26,22 kN e
    vigas entre as faces dos pilares 25 × 0,20 × 0,50 × 12,20 = 30,50 kN; conferida contra o balanço das cargas."""
    total = 25 * 0.12 * 3.80 * 2.30 + 25 * 0.20 * 0.50 * 12.20
    assert sum(v[0] for v in cargas.balanco(g).values()) == pytest.approx(total, rel=1e-9)
    return total


def test_articulado_continuo_igual_aos_criterios_desligados():
    """Com G7/G11 ligados nos critérios (padrão), o pilar "Articulado contínuo" usa um nó no centroide, só UZ: o mesmo
    modelo dos critérios desligados (D-94)."""
    g = _grelha("Articulado contínuo")
    ref = _grelha("Conforme critérios", desligar_criterios=True)
    assert g.erros == [] and all(v.mola_regra is None for v in g.vinculos)
    assert len(g.vinculos) == 4
    r, r0 = ss.resolver_snapshot(g, "PP"), ss.resolver_snapshot(ref, "PP")
    assert sorted(v[2] for v in r.reacoes.values()) == pytest.approx(sorted(v[2] for v in r0.reacoes.values()))
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(_carga_total(g), rel=1e-9)


def test_articulado_independente_um_apoio_por_viga():
    g = _grelha("Articulado independente")
    assert g.erros == []
    assert len(g.vinculos) == 8                      # 4 pilares × 2 vigas, cada um só UZ, sem regra
    assert all(v.restricoes == (False, False, True, False, False, False) and v.mola_regra is None for v in g.vinculos)
    r = ss.resolver_snapshot(g, "PP")
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(_carga_total(g), rel=1e-9)


def test_elastico_continuo_lei_da_mola():
    kt, kr = 2.0e4, 5.0e3                            # kN/m e kN·m/rad
    g = _grelha("Elástico contínuo", kt, kr)
    assert g.erros == []
    assert all(dict(v.molas) == {"RX": kr, "RY": kr, "UZ": kt} and not any(v.restricoes) for v in g.vinculos)
    r = ss.resolver_snapshot(g, "PP")
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(_carga_total(g), rel=1e-9)
    for no, reac in r.reacoes.items():
        u = r.deslocamentos[no]
        assert reac[2] == pytest.approx(-kt * u[2], rel=1e-9)      # R = −k·u
        assert reac[3] == pytest.approx(-kr * u[3], rel=1e-9, abs=1e-12)
        assert reac[4] == pytest.approx(-kr * u[4], rel=1e-9, abs=1e-12)
        assert u[2] < 0.0                                          # o apoio desce


def test_elastico_continuo_no_limite_vira_articulado():
    g = _grelha("Elástico contínuo", 1e12, 1e-9)
    ref = _grelha("Articulado contínuo")
    r, r0 = ss.resolver_snapshot(g, "PP"), ss.resolver_snapshot(ref, "PP")
    assert sorted(v[2] for v in r.reacoes.values()) == pytest.approx(sorted(v[2] for v in r0.reacoes.values()),
                                                                     rel=1e-6)


def test_elastico_independente_e_folga_bloqueiam():
    """D-185 e D-187: na D1-2 do CT-D1 (TQS V26) os pilares elásticos independentes (sem mola digitada) recebem o G7 por
    viga; a resposta da pergunta 1 da D-185 no PR #296 (print de 12/11/2026 20h27, fora da pasta privada) diz que os campos
    de mola ficam bloqueados nesse modo. Ignorar a mola digitada é hipótese (D-187); cada viga apoia com a
    rigidez da geometria): a mola digitada é ignorada e cada viga recebe o G7, o mesmo modelo de "Conforme critérios"
    com o G7 ligado (padrão). A folga continua bloqueando."""
    g = _grelha("Elástico independente", 1e4, 1e3)
    ref = _grelha("Conforme critérios")
    assert g.erros == [] and any(d.codigo == "K3-ELASTICO-INDEPENDENTE" for d in g.diagnosticos)
    assert len(g.vinculos) == 8
    assert sorted(v.mola_regra.coeficientes for v in g.vinculos) == sorted(v.mola_regra.coeficientes
                                                                          for v in ref.vinculos)
    g = _grelha("Elástico contínuo", 1e4, 1e3, folga_positiva=0.01)
    assert any(d.codigo == "K3-FOLGA" for d in g.erros)


def test_um_pilar_articulado_os_outros_conforme_criterios():
    """Só o P1 sai dos critérios: os outros seguem com o G7 (fórmula medida, S.2b2b-4, com aviso) e a grelha resolve."""
    g = _grelha("Articulado contínuo", so_p1=True)
    p1 = [v for v in g.vinculos if v.mola_regra is None]
    assert len(p1) == 1
    r = ss.resolver_snapshot(g, "PP")
    assert any(d.codigo == "S2-MOLA-MEDIDA" for d in r.avisos)
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(_carga_total(g), rel=1e-9)


@pytest.mark.usefixtures("bordo_livre_antes_d2739")    # equilíbrio a 1e-9, sem as pontas de 1 cm no G11
def test_laje_lisa_nos_modos_novos():
    """Sem vigas, a laje chega aos pilares. Peso = 25 × 0,12 × (4,00 × 2,50 − 4 × 0,10 × 0,10) = 29,88 kN (o quarto de
    cada pilar de canto dentro do contorno sai). Articulado independente: um apoio só UZ por linha da malha que chega à
    face (2 por pilar de canto), hipótese D-185. Elástico contínuo (CT-D1, D1-2): a laje continua com a mola G11 dela
    (2 por pilar de canto, G11 ligado, padrão); com o G11 desligado, as linhas vão ao centroide (elo G14) com as molas
    digitadas."""
    peso = 25 * 0.12 * (4.0 * 2.5 - 4 * 0.10 * 0.10)
    g = _grelha("Articulado independente", vigas=())
    assert g.erros == [] and len(g.vinculos) == 8
    assert any(d.codigo == "K3-APOIO-INDEPENDENTE" for d in g.diagnosticos)
    assert all(v.restricoes == (False, False, True, False, False, False) and v.mola_regra is None for v in g.vinculos)
    r = ss.resolver_snapshot(g, "PP")
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(peso, rel=1e-9)
    kt, kr = 2.0e4, 5.0e3
    g = _grelha("Elástico contínuo", kt, kr, vigas=())
    assert g.erros == [] and len(g.vinculos) == 8 and all("G11" in v.mola_regra.regra for v in g.vinculos)
    r = ss.resolver_snapshot(g, "PP")
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(peso, rel=1e-9)
    g = _grelha("Elástico contínuo", kt, kr, vigas=(), desligar_criterios=True)
    assert g.erros == [] and len(g.vinculos) == 4
    assert all(dict(v.molas) == {"RX": kr, "RY": kr, "UZ": kt} for v in g.vinculos)
    r = ss.resolver_snapshot(g, "PP")
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(peso, rel=1e-9)
    assert all(reac[2] == pytest.approx(-kt * r.deslocamentos[no][2], rel=1e-9) for no, reac in r.reacoes.items())
