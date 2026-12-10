"""LP.3c: perfil do cabo das lajes protendidas (`estructo/lajes/perfil_cabo.py`).

Oráculos à mão (cada conta escrita no teste):
- traçado pelos critérios de Detalhamento do TQS (padrões do EST-LAJE-PROT, capturas do Eng. Rodrigo de 06/12/2026):
  reto de 50 cm na ancoragem tangente à semi-parábola, baixo a %B = 50 % do vão extremo, inflexão onde o momento se
  anula ou a %C do vão, distância mínima para curvatura e vão sem momento positivo relevante;
- momento da viga contínua de dois vãos iguais com carga uniforme, M(x) = 3qLx/8 − qx²/2 (Süssekind, «Curso de
  análise estrutural», vol. 2), que se anula a 3L/4 da ponta, isto é, a L/4 do apoio interno;
- comandos de edição: parábola e semi-parábola (tangente 2·Δz/Δx), transição com inflexão no meio, espelhar,
  escalar e excentricidade num ponto, conferidos na cota do cabo.
"""
from __future__ import annotations

import math

import pytest

from estructo.lajes import elevacao_rpu as el
from estructo.lajes import perfil_cabo as pc
from estructo.modelo import protensao_lajes as pl
from estructo.protensao import vpro

ZC, ZB, ZA = 10.0, 4.285, 15.715          # cm: CG, baixo e alto da laje de 20 cm (D-1153)


def _tg(p: vpro.Ponto) -> float:
    return math.tan(math.radians(p.theta))


def test_biapoiada_reto_de_50_cm_tangente_a_semi_parabola():
    """Vão único de 8 m, baixo a 0,5·8 = 4 m (%B), reto de 50 cm nas duas pontas. Em cm:
    D = 400 − 50 = 350; k = (10 − 4,285)/(350² + 2·350·50) = 5,715/157 500 = 3,628571e-5;
    tangente do reto −2·k·350 = −0,0254; z(50) = 4,285 + k·350² = 8,73; z(0) = 8,73 + 0,0254·50 = 10 (nasce no CG);
    z(25) = 10 − 0,0254·25 = 9,365 (reto); z(200) = 4,285 + k·200² = 5,736429; simétrico."""
    cabo, nts = pc.perfil_detalhado(8.0, [], ZC, ZB, ZA)
    assert [p.x for p in cabo.elevacao] == pytest.approx([0, 50, 400, 750, 800])
    k = 5.715 / 157_500
    assert cabo.z(0) == pytest.approx(10.0) and cabo.z(800) == pytest.approx(10.0)
    assert cabo.z(50) == pytest.approx(8.73)
    assert cabo.z(25) == pytest.approx(9.365)
    assert cabo.z(200) == pytest.approx(4.285 + k * 200 ** 2)
    assert _tg(cabo.elevacao[0]) == pytest.approx(-0.0254) and _tg(cabo.elevacao[1]) == pytest.approx(-0.0254)
    assert _tg(cabo.elevacao[-1]) == pytest.approx(0.0254)
    for x in (10.0, 120.0, 333.0):
        assert cabo.z(x) == pytest.approx(cabo.z(800 - x))
    assert nts == [(0.0, "ponta"), (4.0, "baixo"), (8.0, "ponta")]


def _continua(x: float, q: float = 10.0, L: float = 8.0) -> float:
    if x <= L:
        return 3 * q * L / 8 * x - q * x * x / 2
    return _continua(2 * L - x, q, L)


def test_continua_inflexao_onde_o_momento_se_anula():
    """Dois vãos de 8 m, apoio em 8 m. M = 30x − 5x² se anula em x = 6 m: inflexão a d = 2 m do apoio.
    Do baixo (4 m) ao apoio Dt = 4 m: z_i = 15,715 − 11,43·2/4 = 10; tangente 2·11,43/4 = 5,715 cm/m.
    k1 = 11,43/(2·4) = 1,42875 cm/m²: z(7 m) = 15,715 − 1,42875 = 14,28625;
    k2 = 11,43/((4 − 2)·4) = 1,42875: z(5 m) = 4,285 + 1,42875 = 5,71375."""
    s = [round(0.1 * i, 6) for i in range(161)]
    m = [_continua(x) for x in s]
    cabo, nts = pc.perfil_detalhado(16.0, [8.0], ZC, ZB, ZA, s=s, m=m)
    assert [p.x for p in cabo.elevacao] == pytest.approx([0, 50, 400, 600, 800, 1000, 1200, 1550, 1600])
    assert cabo.z(600) == pytest.approx(10.0)
    assert _tg(cabo.elevacao[3]) == pytest.approx(0.05715)
    assert cabo.z(700) == pytest.approx(14.28625)
    assert cabo.z(500) == pytest.approx(5.71375)
    assert cabo.z(800) == pytest.approx(ZA) and _tg(cabo.elevacao[4]) == pytest.approx(0.0)
    assert [t for _, t in nts] == ["ponta", "baixo", "apoio", "baixo", "ponta"]


def test_inflexao_pela_porcentagem_c_e_curvatura_minima():
    """Sem a regra do momento nulo: d = %C·L. Com %C = 0,15 e curvatura mínima 1 m: d = 1,2 m,
    z_i = 15,715 − 11,43·1,2/4 = 12,286 em 6,8 m. Com a curvatura mínima de 2 m, d sobe para 2 m (6,0 m)."""
    c = pc.CriteriosDetalhamento(inflexao_momento_nulo=False, semi_apoio=0.15, curvatura_minima=1.0)
    cabo, _ = pc.perfil_detalhado(16.0, [8.0], ZC, ZB, ZA, c)
    assert 680.0 in [round(p.x, 6) for p in cabo.elevacao]
    assert cabo.z(680) == pytest.approx(12.286)
    c.curvatura_minima = 2.0
    cabo, _ = pc.perfil_detalhado(16.0, [8.0], ZC, ZB, ZA, c)
    assert 600.0 in [round(p.x, 6) for p in cabo.elevacao] and cabo.z(600) == pytest.approx(10.0)


def test_vao_extremo_curto_respeita_a_curvatura_minima():
    """Vão extremo de 4,5 m (apoio em 4,5 m e outro vão de 8 m): baixo a 0,5·4,5 = 2,25 m deixaria a semi-parábola
    com 2,25 − 0,5 = 1,75 m < 2 m; o baixo vai a 0,5 + 2 = 2,5 m (no máximo 4,5 − 2 = 2,5 m)."""
    cabo, nts = pc.perfil_detalhado(12.5, [4.5], ZC, ZB, ZA)
    assert nts[1] == (pytest.approx(2.5), "baixo")
    assert cabo.z(250) == pytest.approx(ZB)


def test_vao_sem_momento_positivo_relevante_fica_no_alto():
    """Três vãos (8, 4, 8 m); o do meio só tem momento negativo (−20 < 0,15·50): o cabo fica reto em z = 15,715 entre
    os apoios de 8 e 12 m e o vão não ganha ponto baixo."""
    s = [round(0.1 * i, 6) for i in range(201)]

    def m(x):
        if x < 8.0:
            return 50.0 * math.sin(math.pi * x / 8.0)
        if x <= 12.0:
            return -20.0
        return 50.0 * math.sin(math.pi * (x - 12.0) / 8.0)
    c = pc.CriteriosDetalhamento(inflexao_momento_nulo=False)
    cabo, nts = pc.perfil_detalhado(20.0, [8.0, 12.0], ZC, ZB, ZA, c, s=s, m=[m(x) for x in s])
    for x in (800.0, 900.0, 1000.0, 1150.0, 1200.0):
        assert cabo.z(x) == pytest.approx(ZA)
    assert [t for _, t in nts] == ["ponta", "baixo", "apoio", "apoio", "baixo", "ponta"]


def test_reto_de_ancoragem_ativa_e_passiva():
    """Ativa à direita com 80 cm de reto na ativa e 30 na passiva: o reto do início (passiva) vai a 30 cm e o do fim
    (ativa) a 800 − 80 = 720 cm."""
    c = pc.CriteriosDetalhamento(reto_ativa=0.80, reto_passiva=0.30)
    cabo, _ = pc.perfil_detalhado(8.0, [], ZC, ZB, ZA, c, "Ativa à direita")
    assert [p.x for p in cabo.elevacao] == pytest.approx([0, 30, 400, 720, 800])


def test_pilares_pela_projecao_e_pelo_eixo():
    """Edifício-exemplo (`tools.exemplo_3d`): P5 x ∈ [−0,1; 0,1], y ∈ [4,75; 5,25]; P6 x ∈ [4,35; 4,65], y ∈ [4,7; 5,3];
    P7 x ∈ [9,35; 9,65]; P8 x ∈ [13,9; 14,1]. RPU de x = −0,5 a 14,5 (s = x + 0,5):
    - em y = 5 com 2 m: P5 (s = 0,5), P6 (5,0), P7 (10,0), P8 (14,5); internos (fora de 1 m das pontas): 5 e 10;
    - em y = 4,3 com 1 m (faixa y ∈ [3,8; 4,8]): a projeção toca P5–P8, mas o eixo (y = 4,3) não atravessa nenhum."""
    from tools.exemplo_3d import projeto_exemplo
    ed = projeto_exemplo().edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes)
    r = pl.RegiaoProtensaoUniforme(pontos=[(-0.5, 5.0), (14.5, 5.0)], largura=2.0)
    pil = pc.pilares_na_rpu(ed, pav, r)
    assert [n for _, n in pil] == ["P5", "P6", "P7", "P8"]
    assert [s for s, _ in pil] == pytest.approx([0.5, 5.0, 10.0, 14.5])
    assert pc.apoios_internos(pil, 15.0) == pytest.approx([5.0, 10.0])
    r = pl.RegiaoProtensaoUniforme(pontos=[(-0.5, 4.3), (14.5, 4.3)], largura=1.0)
    assert [n for _, n in pc.pilares_na_rpu(ed, pav, r)] == ["P5", "P6", "P7", "P8"]
    assert pc.pilares_na_rpu(ed, pav, r, pc.APOIOS[1]) == []


def test_pilar_so_encostado_na_borda_da_faixa_nao_e_apoio():
    """VI.10d5d/e (D-1516/D-1517): a projeção tem de ENTRAR na faixa ao menos 1 mm (no TQS, o P8 encostado na borda
    não é apoio e o P19, que entra 5 mm, é). Eixo y = 4,2504 com 1 m: faixa y ∈ [3,7504; 4,7504]. P5 e P8 (y ≥ 4,75)
    entram 0,4 mm: fora; P6 e P7 (y ≥ 4,70) entram 5,04 cm: apoios."""
    from tools.exemplo_3d import projeto_exemplo
    ed = projeto_exemplo().edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes)
    r = pl.RegiaoProtensaoUniforme(pontos=[(-0.5, 4.2504), (14.5, 4.2504)], largura=1.0)
    assert [n for _, n in pc.pilares_na_rpu(ed, pav, r)] == ["P6", "P7"]
    r = pl.RegiaoProtensaoUniforme(pontos=[(-0.5, 4.2550), (14.5, 4.2550)], largura=1.0)   # entram 5 mm: apoios
    assert [n for _, n in pc.pilares_na_rpu(ed, pav, r)] == ["P5", "P6", "P7", "P8"]


def test_viga_que_morre_dentro_da_faixa_e_apoio(monkeypatch):
    """VI.10d5d (D-1516), como o TQS na OBRA-4: com «Projeção dos pilares», a viga que cruza a faixa vale como apoio
    mesmo sem atravessar o eixo; a que corre ao longo da faixa (mais de 1 m no sentido do eixo) não. RPU de x = 0 a 10
    em y = 0 com 1,2 m (faixa y ∈ [−0,6; 0,6]): V1 x ∈ [5,9; 6,1], y ∈ [0,4; 3] entra 20 cm (s = 6,0); V2 corre ao
    longo, x ∈ [6,1; 9], y ∈ [0,4; 0,6]."""
    from types import SimpleNamespace
    from estructo import planta
    from estructo.lajes import detalhar_rpus as dr

    def ret(x0, x1, y0, y1):
        return [[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]]
    figs = [SimpleNamespace(camada="ativo", tipo="Viga", titulo="V1", nome="V1", contornos=ret(5.9, 6.1, 0.4, 3.0)),
            SimpleNamespace(camada="ativo", tipo="Viga", titulo="V2", nome="V2", contornos=ret(6.1, 9.0, 0.4, 0.6))]
    monkeypatch.setattr(planta, "figuras_da_planta", lambda ed, pid: figs)
    from estructo.lajes import elevacao_rpu as el
    monkeypatch.setattr(el, "apoios_na_rpu", lambda ed, pav, rpu: [])
    pav = SimpleNamespace(id="p")
    r = pl.RegiaoProtensaoUniforme(pontos=[(0.0, 0.0), (10.0, 0.0)], largura=1.2)
    assert dr.apoios_do_perfil(None, pav, r, pc.CriteriosDetalhamento()) == pytest.approx([6.0])
    assert dr.apoios_do_perfil(None, pav, r, pc.CriteriosDetalhamento(apoios=pc.APOIOS[1])) == []


# --- comandos de edição -------------------------------------------------------------------------------
def _ev():
    """Biapoiada de 8 m, h = 20 cm, perfil pelos critérios (o de `test_biapoiada_...`)."""
    s = [round(0.1 * i, 6) for i in range(81)]
    m = [4 * 30.0 * x * (8 - x) / 64 for x in s]
    r = pl.RegiaoProtensaoUniforme(pontos=[(0.0, 0.0), (8.0, 0.0)], largura=2.0, cordoalhas_por_cabo=1)
    return el.elevacao(r, 0.20, s, m, m, detalhamento=pc.CriteriosDetalhamento(), apoios=[]), r


def _com(ev, pts):
    ev.cabo = vpro.Cabo(ev.cabo.nome, elevacao=pts)
    return ev.cabo


def test_elevacao_usa_o_tracado_dos_criterios():
    ev, _ = _ev()
    assert [p.x for p in ev.cabo.elevacao] == pytest.approx([0, 50, 400, 750, 800])
    assert ev.cabo.z(50) == pytest.approx(8.73, abs=1e-3)


def test_inserir_ponto_nao_muda_o_perfil_e_apagar_tira():
    ev, _ = _ev()
    antes = [ev.cabo.z(x) for x in range(0, 801, 25)]
    cabo = _com(ev, pc.inserir_ponto(ev, 200.0))
    assert 200.0 in [p.x for p in cabo.elevacao]
    assert [cabo.z(x) for x in range(0, 801, 25)] == pytest.approx(antes, abs=1e-6)
    i = pc.indice_em(ev, 200.0)
    assert 200.0 not in [p.x for p in pc.apagar_ponto(ev, i)]
    assert len(pc.apagar_ponto(ev, 0)) == len(ev.cabo.elevacao)            # as pontas ficam


def test_excentricidade_num_ponto_e_faixa():
    """e = −3 cm em x = 200: z = 10 − 3 = 7. Faixa de 300 a 500 em e = −5 cm: z = 5 reto e horizontal ali."""
    ev, _ = _ev()
    cabo = _com(ev, pc.excentricidade_num_ponto(ev, 200.0, -0.03))
    assert cabo.z(200) == pytest.approx(7.0)
    ev, _ = _ev()
    cabo = _com(ev, pc.faixa(ev, 300.0, 500.0, -0.05))
    for x in (300.0, 350.0, 400.0, 500.0):
        assert cabo.z(x) == pytest.approx(5.0)
    # além do limite (cobrimento + bainha) fica no limite: e = −5,715 cm
    ev, _ = _ev()
    assert _com(ev, pc.excentricidade_num_ponto(ev, 400.0, -0.5)).z(400) == pytest.approx(ZB)


def test_escalar_multiplica_a_excentricidade():
    """Fator 0,5 em todo o cabo: o baixo vai de e = −5,715 a −2,8575 (z = 7,1425); as pontas no CG ficam."""
    ev, _ = _ev()
    cabo = _com(ev, pc.escalar(ev, 0.5))
    assert cabo.z(400) == pytest.approx(10.0 - 2.8575)
    assert cabo.z(0) == pytest.approx(10.0)


def test_parabola_semi_parabola_e_transicao():
    """Pontos (0;10) (200;7) (400;4,285) (800;10) após inserir 200 com e = −3:
    - parábola com centro em 200: tangentes dos vizinhos 2·(10 − 7)/(0 − 200) = −0,03 e 2·(4,285 − 7)/200 = −0,02715,
      e z(100) = 7 + 3·(100/200)² = 7,75;
    - semi-parábola de 400 a 800 com vértice no início: tangente no fim 2·(10 − 4,285)/400 = 0,028575 e
      z(600) = 4,285 + 5,715·(200/400)² = 5,71375;
    - transição de 400 a 800: ponto novo em 600 com z = 7,1425 e tangente 0,028575; de 400 a 600 a parábola de vértice
      em 400 tem k = (7,1425 − 4,285)/200² = 7,14375e-5, então z(500) = 4,285 + k·100² = 4,999375."""
    ev, _ = _ev()
    _com(ev, pc.excentricidade_num_ponto(ev, 200.0, -0.03))
    _com(ev, [p for p in ev.cabo.elevacao if p.x not in (50.0, 750.0)])     # só (0, 200, 400, 800)
    base = list(ev.cabo.elevacao)
    cabo = _com(ev, pc.parabola(ev, 1))
    assert _tg(cabo.elevacao[0]) == pytest.approx(-0.03) and _tg(cabo.elevacao[2]) == pytest.approx(-0.02715)
    assert cabo.z(100) == pytest.approx(7.75)
    _com(ev, base)
    cabo = _com(ev, pc.semi_parabola(ev, 2, vertice_no_inicio=True))
    assert _tg(cabo.elevacao[3]) == pytest.approx(0.028575)
    assert cabo.z(600) == pytest.approx(5.71375)
    _com(ev, base)
    cabo = _com(ev, pc.transicao_parabolica(ev, 2))
    assert [p.x for p in cabo.elevacao] == pytest.approx([0, 200, 400, 600, 800])
    assert cabo.z(600) == pytest.approx(7.1425) and _tg(cabo.elevacao[3]) == pytest.approx(0.028575)
    assert cabo.z(500) == pytest.approx(4.999375)


def test_espelhar_e_espacamento_maximo_entre_pontos():
    """Com e = −3 cm em 200, espelhar o cabo todo leva o ponto a 600 com z = 7. Espaçamento de 50 cm: nenhum intervalo
    passa de 50 e o perfil não muda."""
    ev, _ = _ev()
    _com(ev, pc.excentricidade_num_ponto(ev, 200.0, -0.03))
    antes = ev.cabo
    cabo = _com(ev, pc.espelhar(ev))
    assert cabo.z(600) == pytest.approx(7.0)
    for x in range(0, 801, 20):
        assert cabo.z(x) == pytest.approx(antes.z(800 - x), abs=1e-6)
    cabo = _com(ev, pc.espacamento_maximo(ev, 50.0))
    xs = [p.x for p in cabo.elevacao]
    assert max(b - a for a, b in zip(xs, xs[1:])) <= 50.0 + 1e-9


def test_perfil_gravado_na_rpu_vale_e_cai_se_o_comprimento_muda():
    ev, r = _ev()
    pts = pc.excentricidade_num_ponto(ev, 200.0, -0.03)
    r.perfil = pc.para_gravar(pts)
    s = [round(0.1 * i, 6) for i in range(81)]
    m = [4 * 30.0 * x * (8 - x) / 64 for x in s]
    ev2 = el.elevacao(r, 0.20, s, m, m, detalhamento=pc.CriteriosDetalhamento(), apoios=[])
    assert ev2.cabo.z(200) == pytest.approx(7.0)
    assert any("Perfil editado" in a for a in ev2.avisos)
    s = [round(0.1 * i, 6) for i in range(91)]
    m = [4 * 30.0 * x * (9 - x) / 81 for x in s]
    r.pontos = [(0.0, 0.0), (9.0, 0.0)]
    ev3 = el.elevacao(r, 0.20, s, m, m, detalhamento=pc.CriteriosDetalhamento(), apoios=[])
    assert ev3.cabo.z(200) != pytest.approx(7.0) and any("descartado" in a for a in ev3.avisos)


def test_copiar_perfil_na_proporcao_do_comprimento():
    """Perfil de 8 m copiado para uma RPU de 4 m: o ponto de 200 cm (e = −3) vai a 100 cm com a mesma e."""
    ev, _ = _ev()
    _com(ev, pc.excentricidade_num_ponto(ev, 200.0, -0.03))
    s = [round(0.1 * i, 6) for i in range(41)]
    m = [4 * 10.0 * x * (4 - x) / 16 for x in s]
    destino = el.elevacao(pl.RegiaoProtensaoUniforme(pontos=[(0.0, 0.0), (4.0, 0.0)], largura=2.0), 0.20, s, m, m)
    pts = pc.copiar_perfil(ev, destino)
    assert pts[-1].x == pytest.approx(400.0)
    assert vpro.Cabo("c", elevacao=pts).z(100) == pytest.approx(7.0)
