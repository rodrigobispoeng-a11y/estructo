"""Pilar inclinado (pedido do Eng. Rodrigo, 27/11/2026; D-576): eixo, cortes em planta, 3D, pontas e interferência.

Modelo à mão: plantas Fundação (0 m), Térreo (3 m) e Cobertura (6 m), 3 m cada. P1 retangular 0,40 × 0,20 (b em x),
inserção no centro, nasce na Fundação e morre na Cobertura (D-590; o topo no nível da Cobertura, 6 m). Base em (0; 0), topo
deslocado (0,80; 0) — d = 0,80 m em H = 6,00 m:
- d(z) = z/6 · 0,80: no Térreo (3 m) 0,40 m; na Cobertura 0,80 m;
- L = √(6² + 0,8²) = √36,64 = 6,05310 m; L/H = 1,008850; α = atan(0,8/6) = 7,5946°;
- corte horizontal: b esticado na direção x: 0,40 · 1,008850 = 0,403540 m; h = 0,20 sem mudança;
- área do corte = 0,403540 · 0,20 = 0,080708 m² (= A_transv · L/H = 0,08 · 1,00885);
- volume do lance de 3 m = 0,080708 · 3 = 0,242124 m³ (= 0,08 · L/2 = 0,08 · 3,02655 = 0,242124).
"""
from __future__ import annotations

import math

import pytest

from estructo.geometria.solidos import SolidoMalha, contorno_do_pilar, solidos_do_pilar
from estructo.modelo import Pavimento
from estructo.modelo import pilar_inclinado as pi
from tests.test_portico_espacial import _pilar, _projeto


def _modelo():
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Térreo", 3.0, 3.0, "Tipo"),
                         Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    fund, ter, cob = ed.pavimentos
    p = _pilar(ed, "P1", 0.0, 0.0, 0.40, 0.20, fund, ter, insercao="Centro", inclinado=True, topo_dx=0.80)
    from estructo.modelo import elementos as el
    el.sincronizar_lances(ed, p)
    return proj, ed, p, fund, ter, cob


def _caixa(pts):
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    return min(xs), min(ys), max(xs), max(ys)


def test_eixo_e_geometria_a_mao():
    _, ed, p, *_ = _modelo()
    g = pi.geometria(ed, p)
    assert g["H"] == pytest.approx(6.0) and g["d"] == pytest.approx(0.80)
    assert g["L"] == pytest.approx(6.05310, abs=1e-5)
    assert math.degrees(g["alfa"]) == pytest.approx(7.5946, abs=1e-4)
    assert pi.deslocamento_em(ed, p, 3.0) == pytest.approx((0.40, 0.0))
    assert p.estiramento == pytest.approx((1.008850, 1.0, 0.0), abs=1e-6)


def test_cortes_nas_plantas():
    _, ed, p, fund, ter, cob = _modelo()
    # D-590: o lance fica na planta que ele alcança (Fundação→Térreo em ter, Térreo→Cobertura em cob)
    base = contorno_do_pilar(p, p.lance(ter.id))
    assert _caixa(base) == pytest.approx((-0.201770, -0.10, 0.201770, 0.10), abs=1e-6)
    no_terreo = contorno_do_pilar(p, p.lance(cob.id))
    assert _caixa(no_terreo) == pytest.approx((0.40 - 0.201770, -0.10, 0.40 + 0.201770, 0.10), abs=1e-6)
    topo = contorno_do_pilar(p, p.lance(cob.id), topo=True)
    assert _caixa(topo) == pytest.approx((0.80 - 0.201770, -0.10, 0.80 + 0.201770, 0.10), abs=1e-6)


def test_planta_de_cima_mostra_o_topo_e_o_grip_na_ponta():
    from estructo.planta import figuras_da_planta
    _, ed, p, fund, _ter, cob = _modelo()
    f = next(f for f in figuras_da_planta(ed, cob.id) if f.elemento_id == p.id)
    assert f.situacao == "morre" and f.eixo == ((pytest.approx(0.80), pytest.approx(0.0)),)
    # 10/12/2026 (Rodrigo, OBRA-3 P801 × P108): a planta mostra a seção real b × h no lugar do lance (sem o
    # estiramento do corte horizontal, que fica no 3D e nos volumes) e o título ganha « (INC)»
    assert _caixa(f.contornos[0]) == pytest.approx((0.80 - 0.20, -0.10, 0.80 + 0.20, 0.10), abs=1e-6)
    assert f.titulo.endswith(" (INC)")
    f0 = next(f for f in figuras_da_planta(ed, fund.id) if f.elemento_id == p.id)
    assert f0.situacao == "nasce" and f0.eixo == ((0.0, 0.0),)


def test_solido_obliquo_e_volume():
    _, ed, p, *_ = _modelo()
    sol = solidos_do_pilar(ed, p)
    assert len(sol) == 2 and all(isinstance(s, SolidoMalha) for s in sol)
    assert sol[0].volume == pytest.approx(0.242124, abs=1e-6)
    zs = sorted({v[2] for v in sol[1].vertices})
    assert zs == pytest.approx([3.0, 6.0])
    topo = [v for v in sol[1].vertices if v[2] == pytest.approx(6.0)]
    assert sum(v[0] for v in topo) / len(topo) == pytest.approx(0.80)


def test_pontas_independentes():
    _, ed, p, *_ = _modelo()
    pi.mover_ponta(p, "base", 0.10, 0.20)           # a base anda; o topo fica em (0,80; 0)
    assert (p.x, p.y, p.x + p.topo_dx, p.y + p.topo_dy) == pytest.approx((0.10, 0.20, 0.80, 0.0))
    pi.mover_ponta(p, "topo", -0.70, 0.20)          # o topo vai a (0,10; 0,20): o pilar fica vertical
    assert (p.topo_dx, p.topo_dy) == (0.0, 0.0) and not pi.eh_inclinado(p)


def test_pilar_vertical_nao_muda():
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    p = _pilar(ed, "P2", 1.0, 1.0, 0.40, 0.20, ed.pavimentos[0], ed.pavimentos[0], insercao="Centro")
    assert p.estiramento is None
    assert _caixa(contorno_do_pilar(p, p.lances[0], topo=True)) == pytest.approx((0.8, 0.9, 1.2, 1.1))


def test_lancamento_e_ponta_pelos_comandos():
    from estructo.modelo import comandos as cmd
    from estructo.modelo import elementos as el
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Térreo", 3.0, 3.0, "Tipo"),
                         Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    fund, ter, cob = ed.pavimentos
    novo = el.Pilar("P1", insercao="Centro", lances=[el.LancePilar("", 0.40, 0.20)])
    cmd.aplicar(ed, cmd.lancar_pilar_inclinado(ed, novo, fund.id, cob.id, (0.0, 0.0), (0.80, 0.0)))
    p = ed.pilares[-1]
    assert (p.nome, p.nasce_pavimento_id, p.morre_pavimento_id) == ("P1", fund.id, cob.id)   # D-590: morre na planta final
    assert p.inclinado and (p.topo_dx, p.topo_dy) == pytest.approx((0.80, 0.0))
    assert [(lc.b, lc.h) for lc in p.lances] == [(0.40, 0.20)] * 2
    assert p.lance(cob.id).dx == pytest.approx(0.40)    # D-590: lance Térreo→Cobertura           # derivados prontos depois do comando
    cmd.aplicar(ed, cmd.mover_ponta_pilar(ed, p.id, "topo", 0.0, 0.60))
    assert (p.topo_dx, p.topo_dy) == pytest.approx((0.80, 0.60))
    assert p.estiramento[0] == pytest.approx(math.hypot(6.0, 1.0) / 6.0)   # d = √(0,8² + 0,6²) = 1,00 m
    with pytest.raises(cmd.ComandoRecusado):
        cmd.lancar_pilar_inclinado(ed, novo, ter.id, fund.id, (0, 0), (1, 0))


def test_espelhar_e_girar_levam_o_topo():
    from estructo.modelo import comandos as cmd
    _, ed, p, *_ = _modelo()
    cmd.aplicar(ed, cmd.girar(ed, [p.id], (0.0, 0.0), math.pi / 2))
    p = ed.pilares[0]
    assert (p.topo_dx, p.topo_dy) == pytest.approx((0.0, 0.80), abs=1e-9)
    assert p.estiramento == pytest.approx((1.008850, 0.0, 1.0), abs=1e-6)


def test_inclinado_que_nasce_em_outro_pilar_nao_acusa_interferencia():
    from estructo.modelo.consistencia_planta import pilares_encostados
    from estructo.modelo.consultas_planta import interferencias_de_pilares
    _, ed, p, fund, ter, cob = _modelo()
    # P2 vertical da Fundação ao Térreo (morre ali) sob a base do inclinado P3, que nasce no Térreo
    p2 = _pilar(ed, "P2", 3.0, 0.0, 0.40, 0.20, fund, fund, insercao="Centro")
    p3 = _pilar(ed, "P3", 3.0, 0.0, 0.40, 0.20, ter, ter, insercao="Centro", inclinado=True, topo_dx=0.5)
    from estructo.modelo import elementos as el
    el.sincronizar_lances(ed, p3)
    # P4 vertical que continua (Fundação → Térreo) sob a base do inclinado P1: mesma planta de nascimento
    p4 = _pilar(ed, "P4", 0.0, 0.0, 0.30, 0.30, fund, ter, insercao="Centro")
    assert pilares_encostados(ed, fund) == []
    assert interferencias_de_pilares(ed) == []
    p.inclinado = False                                   # vertical, o mesmo par acusa
    el.sincronizar_lances(ed, p)
    assert (p.id, p4.id) in pilares_encostados(ed, fund) or (p4.id, p.id) in pilares_encostados(ed, fund)
    assert p2.id and p3.id


def test_portico_segue_o_eixo_inclinado():
    """Nós do P1 no pórtico: base (0; 0; 0), nível do Térreo (0,40; 0; 3) e topo (0,80; 0; 6), d(z) = z/6 · 0,80;
    barras com o comprimento real L/2 = 3,02655 m cada."""
    from estructo.analitico import portico
    proj, ed, p, *_ = _modelo()
    s = portico.gerar(proj, ed)
    assert [e for e in s.erros if "P1" in str(e)] == []
    barras = s.barras_de(p.id)
    pontas = sorted({(round(n.x, 6), round(n.y, 6), round(n.z, 6)) for b in barras for n in (s.no(b.no_i), s.no(b.no_j))},
                    key=lambda q: q[2])
    assert pontas == [(0.0, 0.0, 0.0), (0.4, 0.0, 3.0), (0.8, 0.0, 6.0)]
    for b in barras:
        a, c = s.no(b.no_i), s.no(b.no_j)
        assert math.dist((a.x, a.y, a.z), (c.x, c.y, c.z)) == pytest.approx(3.02655, abs=1e-5)


# --- lançamento no modelador (roteiro do Eng. Rodrigo, 27/11/2026) --------------------------------------------------
from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: o exemplo, com o Tipo repetido)


def test_fluxo_de_lancamento_e_pontas_na_planta(janela_planta):
    """Janela → planta inicial; 1º clique na base; botão direito sobe para a final com a base presa; 2º clique lança.
    Depois, o Mover do pilar escolhido leva só a ponta da planta em que se está."""
    from PySide6.QtCore import QPointF
    janela, planta, ed, _tipo = janela_planta
    pavs = sorted(ed.pavimentos, key=lambda p: p.cota)
    ini, fim = pavs[0], pavs[1]
    antes = len(ed.pilares)
    assert janela.comecar_pilar_inclinado(ini.id, fim.id, (0.30, 0.30, "Retangular"))
    assert planta.pavimento_ativo == ini.id and planta.comando == "pilar_inclinado"
    planta.ponto_escolhido((40.0, 40.0))
    planta.botao_direito(QPointF(0.0, 0.0))
    assert planta.pavimento_ativo == fim.id and planta.pontos_em_andamento() == [pytest.approx((40.0, 40.0))]
    planta.ponto_escolhido((40.5, 40.0))
    assert len(ed.pilares) == antes + 1 and planta.comando is None
    p = ed.pilares[-1]
    assert p.inclinado and (p.x, p.y, p.topo_dx, p.topo_dy) == pytest.approx((40.0, 40.0, 0.5, 0.0))
    assert (p.nasce_pavimento_id, p.morre_pavimento_id) == (ini.id, fim.id)   # D-590: morre na planta final
    janela._selecao_3d = [p.id]
    assert janela._mover(planta, (40.5, 40.0), (40.5, 40.3))          # na planta final: só o topo anda
    assert (p.x, p.y, p.topo_dx, p.topo_dy) == pytest.approx((40.0, 40.0, 0.5, 0.3))
    planta.definir_pavimento(ini.id)
    janela._selecao_3d = [p.id]
    assert janela._mover(planta, (40.0, 40.0), (39.8, 40.0))          # na inicial: só a base; o topo fica em (40,5; 40,3)
    assert (p.x, p.x + p.topo_dx, p.y + p.topo_dy) == pytest.approx((39.8, 40.5, 40.3))


def test_dimensionamento_usa_o_comprimento_do_eixo(monkeypatch):
    """Lance da Fundação (Δz = 3,00 m): ℓ = 3,00 · L/H = 3,00 · 1,008850 = 3,02655 m; ℓe = β · ℓ com β = 1."""
    from estructo.pilares import calculadora
    from estructo.pilares.contrato import EsforcoPilar
    from estructo.pilares.dimensionamento import dimensionar_lance_do_modelo
    _, ed, p, fund, ter, _cob = _modelo()
    p.cobrimento, p.fck = 0.025, 25.0
    vistos = []
    original = calculadora.dimensionar_lance

    def espiao(d, *a, **k):
        vistos.append((d.comprimento, d.le_x, d.le_y))
        return original(d, *a, **k)
    monkeypatch.setattr(calculadora, "dimensionar_lance", espiao)
    # D-590: o lance da Fundação ao Térreo fica guardado na planta do Térreo
    es = [EsforcoPilar(p.id, ter.id, est, cota, "C1", "ELU", "Estructo", N=600.0)
          for est, cota in (("base", 0.0), ("topo", 3.0))]
    dimensionar_lance_do_modelo(ed, p, ter.id, es)
    assert vistos[0] == pytest.approx((3.02655, 3.02655, 3.02655), abs=1e-5)


def test_armacao_em_verdadeira_grandeza():
    """Partida do P1 (4 φ12,5, cobrimento 2,5 cm), lances de 302,655 cm pelo eixo (300 no vertical):
    - N4 (último lance, termina no nível do topo menos o cobrimento, D-309): 302,655 − 2,5 = 300,155 → 300 (no
      vertical, 300 − 2,5 = 297,5 → 297, a mesma regra);
    - N3 (1º lance com o traspasse de 95 cm para cima): 302,655 + 95 = 397,655 → 398 (vertical: 395);
    - lances da armação com as cotas pelo eixo: 0 → 3,02655 → 6,05310."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    _, ed, p, *_ = _modelo()
    p.cobrimento, p.fck = 0.025, 25.0
    # o modelo do teste não tem viga nem laje no Térreo: com a D-1360 os dois lances seriam um só; aqui o assunto é a
    # verdadeira grandeza lance a lance, então a junção fica desligada (critério pilares_unir_lances_sem_travamento)
    lances, *_r, arm = pm.armar(ed, p, arranque={"unir_lances": False})
    assert [(la.cota_base, la.cota_topo) for la in lances] == [pytest.approx((0.0, 3.02655), abs=1e-5),
                                                               pytest.approx((3.02655, 6.05310), abs=1e-5)]
    longs = {x.comprimento_cm for x in arm.posicoes if x.tipo == "longitudinal"}
    assert longs == {398, 300}


def test_detalhe_desenhado_na_inclinacao():
    """Pedido do Eng. Rodrigo de 27/11/2026 23h40, com o croqui dele: as barras da elevação sobem inclinadas de
    α = 7,5946° com a vertical, com o comprimento que tinham em verdadeira grandeza (X = x + Δy·sen α, Y = Δy·cos α);
    as linhas dos níveis continuam horizontais; os croquis das seções (à esquerda) não mudam. A N3 do lance de baixo:
    comprimento no desenho igual ao de antes, e a altura dela fica multiplicada por cos α."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.pilares.detalhe_inclinado import N_SECAO_PILAR, limite_da_elevacao
    _, ed, p, *_ = _modelo()
    p.cobrimento, p.fck = 0.025, 25.0
    (doc,), _av = pm.documentos(ed, None, None, detalhe={"modelo": "Prumada inteira"})
    alfa = math.radians(7.5946)
    x_sep = limite_da_elevacao(doc)
    retas = [o.ferro.pontos for o in doc.objetos if o.ferro is not None and len(o.ferro.pontos) == 2
             and min(q[0] for q in o.ferro.pontos) >= x_sep]
    assert retas
    for a, b in retas:
        assert math.atan2(abs(b[0] - a[0]), abs(b[1] - a[1])) == pytest.approx(alfa, abs=1e-4)
    # a seção do croqui continua reta e no mesmo lugar (caixa de 40 cm na escala 1:25 dentro do desenho 1:35)
    secoes = [o.primitiva.pontos for o in doc.objetos if o.nivel == N_SECAO_PILAR and o.primitiva is not None]
    assert all(abs(q[0] - r[0]) < 1e-9 or abs(q[1] - r[1]) < 1e-9 for s in secoes for q, r in zip(s, s[1:]))
    niveis = [o.primitiva.pontos for o in doc.objetos if o.nivel == 227 and o.primitiva is not None
              and len(o.primitiva.pontos) == 2]
    assert niveis and all(abs(a[1] - b[1]) < 1e-9 for a, b in niveis)
    assert doc.aplicacao["inclinacao"] == pytest.approx(alfa, abs=1e-6)


def test_detalhe_segue_o_lado_real_do_topo():
    """Eng. Rodrigo, 27/11/2026 23h46: «siga o lado real». Com o topo 0,80 m para −x (visto do sul, +x à direita), as
    barras sobem para a esquerda, com o mesmo α = 7,5946°, e a elevação não invade os croquis das seções. O lado segue
    o sentido de leitura das vigas em planta (23h50)."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.modelo import elementos as el
    from estructo.pilares.detalhe_inclinado import limite_da_elevacao
    _, ed, p, *_ = _modelo()
    p.cobrimento, p.fck = 0.025, 25.0
    p.topo_dx = -0.80
    el.sincronizar_lances(ed, p)
    (doc,), _av = pm.documentos(ed, None, None, detalhe={"modelo": "Prumada inteira"})
    alfa = math.radians(7.5946)
    assert doc.aplicacao["inclinacao"] == pytest.approx(-alfa, abs=1e-6)
    x_sep = limite_da_elevacao(doc)
    retas = [o.ferro.pontos for o in doc.objetos if o.ferro is not None and len(o.ferro.pontos) == 2
             and min(q[0] for q in o.ferro.pontos) >= x_sep]
    assert retas
    for a, b in retas:
        baixo, alto = sorted((a, b), key=lambda q: q[1])
        assert alto[0] < baixo[0]                                   # sobe para a esquerda
        assert math.atan2(baixo[0] - alto[0], alto[1] - baixo[1]) == pytest.approx(alfa, abs=1e-4)
    # sentido de leitura das vigas (Eng. Rodrigo, 23h50): da esquerda para a direita; na vertical, de baixo para cima
    for dx, dy, sentido in ((0.8, 0.0, 1), (-0.8, 0.3, -1), (0.2, -0.6, 1), (-0.1, 0.5, -1), (0.0, 0.5, 1),
                            (0.0, -0.5, -1)):
        p.topo_dx, p.topo_dy = dx, dy
        assert pi.sentido_no_detalhe(p) == sentido


@pytest.mark.parametrize("topo_dx", [0.80, -0.80])
def test_texto_da_escala_fica_vertical(topo_dx):
    """Eng. Rodrigo, 27/11/2026 23h49: «o texto da escala fica vertical, sem alteração». O «1:35» da elevação continua
    em pé (90°) e na mesma altura do desenho reto, à mesma distância da linha da moldura (23h50)."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.modelo import elementos as el

    def escala(inclinado):
        _, ed, p, *_ = _modelo()
        p.cobrimento, p.fck = 0.025, 25.0
        p.topo_dx = topo_dx
        p.inclinado = inclinado
        el.sincronizar_lances(ed, p)
        (doc,), _av = pm.documentos(ed, None, None, detalhe={"modelo": "Prumada inteira"})
        (a,) = [o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == "1:35"]
        x1 = max(x for o in doc.objetos if o.primitiva is not None and len(o.primitiva.pontos) > 3
                 for x, _y in o.primitiva.pontos)                      # a linha da direita da moldura
        return a, x1
    (reto, x1_reto), (incl, x1_incl) = escala(False), escala(True)
    assert incl.angulo == pytest.approx(math.pi / 2) == pytest.approx(reto.angulo)
    assert incl.pontos[0][1] == pytest.approx(reto.pontos[0][1])
    # 23h50: «mantenha a posição da escala fixa próximo à linha da caixa»: a mesma distância da moldura
    assert x1_incl - incl.pontos[0][0] == pytest.approx(x1_reto - reto.pontos[0][0])


def test_rotulo_no_3d_com_titulo_e_secao():
    """Pendente da D-576 escolhido pelo Eng. Rodrigo (27/11/2026 23h55): título e seção do inclinado no 3D. Modelo à
    mão: eixo de (0; 0; 0) a (0,80; 0; 6); à meia altura (z = 3) o eixo está em x = 0,40. A inclinação é em x, então o
    rótulo vai para o lado em y: meia largura do corte em y = 0,10 m + 0,20 m de afastamento = 0,30 m."""
    _, ed, p, *_ = _modelo()
    (pid, texto, ponto), = pi.rotulos_3d(ed)
    assert pid == p.id and texto == "P1 40/20"
    assert ponto == pytest.approx((0.40, 0.30, 3.0), abs=1e-9)
    p.inclinado = False
    assert pi.rotulos_3d(ed) == []


def test_vista3d_mostra_o_rotulo_do_inclinado(qtbot):
    """O rótulo do domínio vira um texto no 3D; some quando o pilar é ocultado."""
    from estructo_ui.vista3d.widget import Vista3D
    _, ed, p, *_ = _modelo()
    v = Vista3D()
    qtbot.addWidget(v)
    v.resize(600, 400)
    v.carregar(ed)
    assert [a.GetInput() for a in v._atores_rotulos] == ["P1 40/20"]
    v.renderer.definir_visibilidade(frozenset({p.id}), frozenset())
    v.desenhar()
    assert v._atores_rotulos == []
    v.fechar()


def test_nota_do_inclinado_no_detalhe():
    """Pendente da D-576 escolhido pelo Eng. Rodrigo (27/11/2026 23h55): a nota no detalhe. Modelo à mão:
    α = atan(0,80 / 6) = 7,5946° → «7,59°»; topo 80 cm em x. A nota fica abaixo do último croqui, à esquerda da
    elevação, sem cruzar nenhum outro objeto."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.pilares.detalhe_inclinado import N_SECAO_PILAR, limite_da_elevacao, texto_da_nota
    assert texto_da_nota(math.radians(7.5946), 0.80, 0.0) == [
        "PILAR INCLINADO", "INCLINAÇÃO 7,59° COM A VERTICAL", "TOPO DESLOCADO DA BASE:", "x = 80 cm"]
    assert texto_da_nota(-0.1, -0.30, 0.25)[3] == "x = -30 cm; y = 25 cm"
    _, ed, p, *_ = _modelo()
    p.cobrimento, p.fck = 0.025, 25.0
    (doc,), _av = pm.documentos(ed, None, None, detalhe={"modelo": "Prumada inteira"})
    notas = [o.anotacao for o in doc.objetos if o.anotacao is not None
             and o.anotacao.texto in texto_da_nota(math.radians(7.5946), 0.80, 0.0)]
    assert [a.texto for a in notas] == texto_da_nota(math.radians(7.5946), 0.80, 0.0)
    x_sep = limite_da_elevacao(doc)
    secoes_y = [q[1] for o in doc.objetos if o.nivel == N_SECAO_PILAR and o.primitiva is not None
                for q in o.primitiva.pontos]
    assert all(a.pontos[0][0] < x_sep and a.pontos[0][1] < min(secoes_y) for a in notas)
    # vertical: sem nota
    p.inclinado = False
    (doc,), _av = pm.documentos(ed, None, None, detalhe={"modelo": "Prumada inteira"})
    assert not any(o.anotacao is not None and o.anotacao.texto == "PILAR INCLINADO" for o in doc.objetos)
