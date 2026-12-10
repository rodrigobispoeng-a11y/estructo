"""VI.10d5i (D-1611): perfil automático mais perto do critério do Eng. Rodrigo (o Mcab cobre o diagrama dentro das
tensões). Cinco regras, todas com a conferência de apoios ligada (critério «lajes_prot_conferir_apoios»):

1. altura da RPU importada do TQS por TRECHO (vetor 36 do RPU-DAT), não na RPU inteira;
2. apoio (da planta ou do diagrama) só levanta o cabo se o negativo VENCE o positivo no mesmo ponto;
3. vão entre apoios internos lido longe deles (RAIO_VAO): o pico junto da face do apoio é do apoio;
4. no alto (apoio ou patamar), a laje mais fina a até RAIO_APOIO limita o cabo;
5. ponta contínua (negativo forte na ponta): apoio do diagrama pode ficar mais perto dela e, se o vão extremo não
   tem M+, a ancoragem fica a meia altura entre o CG e o alto.

Oráculos: diagramas montados à mão (valores escolhidos, contas no próprio teste) e a laje de 20 cm com cobrimento
2,5 cm e bainha de 12,7 mm (limites 4,285 e 15,715 cm, D-1153).
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from estructo.lajes import elevacao_rpu as el
from estructo.lajes import perfil_cabo as pc

ZC, ZB, ZA = 10.0, 4.285, 15.715
S = [round(0.1 * i, 6) for i in range(161)]          # 0 a 16 m


def _idx(x: float) -> int:
    return S.index(round(x, 6))


# --- 1. altura por trecho -----------------------------------------------------------------------------
class _Reg:
    """Registro do RPU-DAT mínimo: altura da RPU, x (cm) e a altura da seção por ponto (vetor 36)."""

    def __init__(self, altura, xs, hs):
        self.altura, self._xs, self._hs = altura, xs, hs

    @property
    def x(self):
        return self._xs

    def vetor(self, i):
        from estructo.tqs.rpu_dat import V_ALTURA
        return self._hs if i == V_ALTURA else ()


def _pav(espessura=0.20):
    return SimpleNamespace(lajes=[SimpleNamespace(contorno=[(0, -5), (20, -5), (20, 5), (0, 5)], espessura=espessura)])


def test_altura_so_no_trecho_em_que_o_tqs_a_usou():
    """RPU de 10 m; o TQS grava 50 cm nos pontos 0, 2 e 4 m e 20 cm (a laje) em 6, 8 e 10 m: a altura de 50 cm vale
    de 0 até o meio entre 4 e 6 m (5 m). Antes valia na RPU inteira (OBRA-4 TIPO_01 RPU 24)."""
    from estructo.modelo.protensao_lajes import RegiaoProtensaoUniforme
    from estructo.tqs.importar_rpus import altura_da_rpu
    rpu = RegiaoProtensaoUniforme(nome="RPU 24", pontos=[(0.0, 0.0), (10.0, 0.0)], largura=1.0)
    altura_da_rpu(rpu, _Reg(50.0, (0, 200, 400, 600, 800, 1000), (50, 50, 50, 20, 20, 20)), _pav())
    assert rpu.alturas == [(0.0, 5.0, 0.5)]


def test_rpu_sem_laje_embaixo_toma_as_alturas_do_tqs():
    """RPU sobre uma viga (nenhuma laje contém o eixo): 100 cm até o meio entre 2 e 3 m, 115 cm depois (OBRA-4
    COBERTURA RPU 1). O corte não acha seção; as alturas do TQS entram trecho a trecho."""
    from estructo.modelo.protensao_lajes import RegiaoProtensaoUniforme
    from estructo.tqs.importar_rpus import altura_da_rpu
    rpu = RegiaoProtensaoUniforme(nome="RPU 1", pontos=[(30.0, 0.0), (36.0, 0.0)], largura=0.25)
    altura_da_rpu(rpu, _Reg(115.0, (0, 100, 200, 300, 400, 600), (100, 100, 100, 115, 115, 115)), _pav())
    assert rpu.alturas == [(0.0, 2.5, 1.0), (2.5, 6.0, 1.15)]


def test_altura_igual_a_da_laje_nao_entra():
    from estructo.modelo.protensao_lajes import RegiaoProtensaoUniforme
    from estructo.tqs.importar_rpus import altura_da_rpu
    rpu = RegiaoProtensaoUniforme(nome="RPU 2", pontos=[(0.0, 0.0), (10.0, 0.0)], largura=1.0)
    altura_da_rpu(rpu, _Reg(20.0, (0, 500, 1000), (10, 20, 20)), _pav())
    assert rpu.alturas == []


# --- 2. o negativo vence o positivo -------------------------------------------------------------------
def test_viga_da_planta_com_positivo_dominante_nao_levanta_o_cabo():
    """Maior |M mín| = 50 (em 4 m); fração 0,15 → −7,5. Viga da planta em 10 m: M mín = −10 (passa no limiar), mas no
    mesmo ponto M máx = +25: o positivo vence e a viga sai. Em 4 m, M mín −50 e M máx −5: fica (OBRA-4 LAZER RPU 45).
    Sem `m_max` (regra da VI.10d5h) as duas ficam."""
    m_min = [0.0] * len(S)
    m_max = [5.0] * len(S)
    m_min[_idx(4.0)], m_max[_idx(4.0)] = -50.0, -5.0
    m_min[_idx(10.0)], m_max[_idx(10.0)] = -10.0, 25.0
    assert el.apoios_conferidos([4.0, 10.0], [], S, m_min, 0.15, 2.0, m_max) == [4.0]
    assert el.apoios_conferidos([4.0, 10.0], [], S, m_min, 0.15, 2.0) == [4.0, 10.0]


# --- 3. vão curto entre apoios: o pico junto da face é do apoio --------------------------------------
def test_vao_curto_entre_apoios_sem_positivo_vira_patamar():
    """Apoios em 7,0 e 8,2 m (vão de 1,2 m). M máx = +8 só junto da face (7,0 e 7,1 m) e −2 no resto do vão; maior
    |M| = 30 → %M(+) = 0,15·30 = 4,5. Lido longe dos apoios (RAIO_VAO = 0,5, limitado a 1,2/4 = 0,3 m: 7,3 a 7,9 m)
    o vão não tem M+ e o cabo fica no alto entre os dois (sem baixo). Sem `m_min` (TQS/D-1610), o +8 conta e o cabo
    desce (OBRA-4 ROOFTOP RPU 20: o projetista faz o patamar)."""
    m = [20.0 if x < 6.0 or x > 9.5 else -2.0 for x in S]
    m[_idx(7.0)] = m[_idx(7.1)] = 8.0
    m_min = [-30.0 if abs(x - 7.0) < 0.05 or abs(x - 8.2) < 0.05 else min(v, 0.0) for x, v in zip(S, m)]
    c = pc.CriteriosDetalhamento(baixo_no_pico=True, conferir_apoios=True)
    cabo, nts = pc.perfil_detalhado(16.0, [7.0, 8.2], ZC, ZB, ZA, c, s=S, m=m, m_min=m_min)
    baixos = [x for x, t in nts if t == "baixo"]
    assert not any(7.0 < x < 8.2 for x in baixos)
    assert cabo.z(760.0) == pytest.approx(ZA)
    _cabo, nts_d1610 = pc.perfil_detalhado(16.0, [7.0, 8.2], ZC, ZB, ZA, c, s=S, m=m)
    assert any(7.0 < x < 8.2 for x, t in nts_d1610 if t == "baixo")


# --- 4. no alto, a laje mais fina perto ---------------------------------------------------------------
def test_apoio_na_mudanca_de_espessura_usa_a_laje_mais_fina():
    """Laje de 12 cm (topo 8 cm abaixo, mesma face inferior) até 9,4 m e de 20 cm depois; apoio em 9,5 m. Alto da de
    20: 20 − 2,5 − 0,635 = 16,865 − 1,15 → 15,715 cm do fundo; alto da de 12: 12 − 2,5 − 0,635 = 8,865 → 7,715 cm
    (cobrimento superior 2,5, raio da bainha 0,635 e cobrimento inferior somado no limite de baixo, como
    `limites_do_cabo`). A 0,1 m do apoio há seção de 12 cm: com a conferência o cabo passa no apoio a 7,715 cm, não a
    15,715 (OBRA-4 LAZER RPU 47); sem ela, no topo da de 20."""
    from estructo.modelo import protensao_lajes as pl
    rpu = pl.RegiaoProtensaoUniforme(pontos=[(0.0, 0.0), (16.0, 0.0)], largura=1.0)
    fina, cheia = el.Secao([(1.0, -0.08, 0.12)]), el.secao_retangular(0.20, 1.0)
    secoes = [fina if x <= 9.4 + 1e-9 else cheia for x in S]
    m = [-40.0 if abs(x - 9.5) < 0.35 else 20.0 for x in S]
    com = pc.CriteriosDetalhamento(baixo_no_pico=True, conferir_apoios=True)
    ev = el.elevacao(rpu, secoes, S, m, m, detalhamento=com, apoios=[9.5])
    alto_fina = el.limites_do_cabo(rpu, fina, -0.20)[1]
    alto_cheia = el.limites_do_cabo(rpu, cheia, -0.20)[1]
    assert alto_fina == pytest.approx(alto_cheia - 8.0)
    assert ev.cabo.z(950.0) == pytest.approx(alto_fina)
    ev_tqs = el.elevacao(rpu, secoes, S, m, m, detalhamento=pc.CriteriosDetalhamento(), apoios=[9.5])
    assert ev_tqs.cabo.z(950.0) == pytest.approx(alto_cheia)


# --- 5. ponta contínua ---------------------------------------------------------------------------------
def _ponta_continua_diagrama():
    """RPU de 7 m: M+ de 70 no vão (0,5 a 5 m), M− de −90 em 5,5 m e −100 de 6,5 m à ponta (a laje continua além
    dela), como a ROOFTOP RPU 21 da OBRA-4."""
    s = [round(0.1 * i, 6) for i in range(71)]
    m_max = [70.0 if 0.5 <= x <= 5.0 else -5.0 for x in s]
    m_min = [0.0 if x < 5.0 else (-90.0 if abs(x - 5.5) < 0.05 else (-100.0 if x >= 6.5 else -40.0)) for x in s]
    return s, m_max, m_min


def test_ponta_continua():
    """Maior |M| = 100, %M(+) = 0,15 → limiar 2 × 0,15 × 100 = 30: −100 na ponta (7 m) é contínua; a ponta 0 tem 0."""
    s, _mx, m_min = _ponta_continua_diagrama()
    assert pc.ponta_continua(m_min, s, 7.0, 0.15)
    assert not pc.ponta_continua(m_min, s, 0.0, 0.15)


def test_apoio_do_diagrama_perto_da_ponta_continua():
    """O mínimo local em 5,5 m está a 1,5 m da ponta (dentro da folga de 2 m): entra porque a ponta é contínua e fica
    além do reto da ancoragem (0,5) + RAIO_APOIO (0,5) = 1,0 m. Na ponta livre (espelho do diagrama com a ponta
    zerada) não entra."""
    s, m_max, m_min = _ponta_continua_diagrama()
    assert el.apoios_conferidos([], [5.5], s, m_min, 0.15, 2.0, m_max, (0.5, 0.5)) == [5.5]
    livre = [0.0 if x >= 6.0 else v for x, v in zip(s, m_min)]
    assert el.apoios_conferidos([], [5.5], s, livre, 0.15, 2.0, m_max, (0.5, 0.5)) == []


def test_ancoragem_a_meia_altura_na_ponta_continua_sem_positivo():
    """Apoio em 5,5 m; o vão 5,5–7,0 não tem M+ (−5) e a ponta é contínua: a ancoragem fica em (CG + alto)/2 =
    (10 + 15,715)/2 = 12,8575 cm (o projetista ancorou a 12 com CG a 10). A ponta 0 (vão com M+) fica no CG."""
    s, m_max, m_min = _ponta_continua_diagrama()
    c = pc.CriteriosDetalhamento(baixo_no_pico=True, conferir_apoios=True)
    cabo, _nts = pc.perfil_detalhado(7.0, [5.5], ZC, ZB, ZA, c, s=s, m=m_max, m_min=m_min)
    assert cabo.z(700.0) == pytest.approx((ZC + ZA) / 2.0)
    assert cabo.z(0.0) == pytest.approx(ZC)
    sem, _ = pc.perfil_detalhado(7.0, [5.5], ZC, ZB, ZA, c, s=s, m=m_max)
    assert sem.z(700.0) == pytest.approx(ZC)
