"""LP.5: cabos em planta das lajes protendidas (aba «Cabos» do editor, como o EAGLPRO do TQS)."""
from __future__ import annotations

import math

import pytest

from estructo.lajes import cabos_planta as cp
from estructo.modelo import comandos as cm
from estructo.modelo import protensao_lajes as pl

SIGMA = 1402.2          # MPa: σpi = min(0,74·1900; 0,82·0,9·1900) da CP190 RB (9.6.1.2.1 b)
EP = 210_000.0          # MPa


def _rpu(**k):
    base = dict(nome="RPU 5", pontos=[(0.0, 0.0), (20.0, 0.0)], largura=2.0, numero_cabos=4,
                cordoalhas_por_cabo=2, ancoragem="Ativa à direita")
    base.update(k)
    return pl.RegiaoProtensaoUniforme(**base)


# --- alongamento: oráculos à mão -------------------------------------------------------------------------------------
def test_alongamento_de_cabo_reto_puxado_de_um_lado():
    """Cabo reto (Σα = 0), L = 20 m, k = 0,0035/m, σpi = 1402,2 MPa, Ep = 210 GPa. À mão:
    Δℓ = σ/Ep · ∫0^L e^(−kx) dx = σ/Ep · (1 − e^(−kL))/k = 1402,2/210000 · (1 − e^(−0,07))/0,0035
       = 0,0066771 · 0,0676062/0,0035 = 0,0066771 · 19,3161 = 0,128976 m = 128,98 mm.
    (No EST-LAJE-PROT do TQS, cabo de 2030 cm com o perfil curvo: «Along 0 12.769» cm, mesma ordem.)"""
    ap = 1.0e-4                                      # m² (qualquer: Δℓ só depende de σ)
    r = cp.alongamentos([0.0, 10.0, 20.0], [5.0, 5.0, 5.0], SIGMA * 1000.0 * ap, EP * 1000.0 * ap, 0.08, 0.0035)
    assert r["inicio"] == pytest.approx(128.98, abs=0.05)
    assert r["fim"] == pytest.approx(128.98, abs=0.05)


def test_alongamento_puxado_dos_dois_lados_cruza_no_meio():
    """Reto e simétrico, puxado dos dois lados: cada ponta puxa até o meio. À mão:
    Δℓ = σ/Ep · (1 − e^(−k·L/2))/k = 0,0066771 · (1 − e^(−0,035))/0,0035 = 0,0066771 · 0,0343945/0,0035
       = 0,0066771 · 9,82701 = 0,065616 m = 65,62 mm em cada ponta."""
    ap = 1.0e-4
    r = cp.alongamentos([0.0, 10.0, 20.0], [5.0, 5.0, 5.0], SIGMA * 1000.0 * ap, EP * 1000.0 * ap, 0.08, 0.0035)
    assert r["dupla"][0] == pytest.approx(65.62, abs=0.05)
    assert r["dupla"][1] == pytest.approx(65.62, abs=0.05)


def test_alongamento_com_curvatura_parabolica():
    """Uma parábola de flecha f = 5 cm em L = 10 m: z = 4f·x(L − x)/L², inclinação 4f(L − 2x)/L², logo
    Σα(x) = 8f·x/L² (ângulos pequenos). Com μ = 0,08: P(x) = Pi·e^(−a·x), a = 8μf/L² + k = 8·0,08·0,05/100 + 0,0035
    = 0,00032 + 0,0035 = 0,00382/m. À mão: Δℓ = σ/Ep·(1 − e^(−aL))/a = 0,0066771·(1 − e^(−0,0382))/0,00382
    = 0,0066771 · 0,0374795/0,00382 = 0,0066771 · 9,81139 = 0,065512 m = 65,51 mm."""
    L, f = 10.0, 0.05
    s = [L * i / 200 for i in range(201)]
    z = [100.0 * (0.10 - 4 * f * x * (L - x) / L ** 2) for x in s]          # cm, vértice embaixo no meio
    ap = 1.0e-4
    r = cp.alongamentos(s, z, SIGMA * 1000.0 * ap, EP * 1000.0 * ap, 0.08, 0.0035)
    assert r["inicio"] == pytest.approx(65.51, abs=0.1)


# --- cabos da RPU em planta ------------------------------------------------------------------------------------------
def test_cabos_da_rpu_no_espacamento_com_o_numero_da_rpu():
    """4 cabos em 2 m com bordas de 1/2: s = 2/(3 + 1) = 0,5 m, cabos a −0,75, −0,25, +0,25, +0,75 do eixo (central);
    todos com o número 5 da RPU (Eng. Rodrigo, 05/12/2026 19h42), ativa no fim («Ativa à direita»)."""
    r = _rpu()
    cabos = pl.cabos_da_rpu(r, 4, 278.0, {"inicio": 120.0, "fim": 127.7, "dupla": (60.0, 61.0)})
    assert [c.numero for c in cabos] == [5, 5, 5, 5] and [c.indice for c in cabos] == [1, 2, 3, 4]
    assert [c.pontos[0][1] for c in cabos] == pytest.approx([-0.75, -0.25, 0.25, 0.75])
    assert all(c.pontos[0][0] == 0.0 and c.pontos[-1][0] == 20.0 for c in cabos)
    assert all((c.ancoragem_inicio, c.ancoragem_fim) == ("Passiva", "Ativa") for c in cabos)
    assert all((c.alongamento_inicio, c.alongamento_fim) == (0.0, 127.7) for c in cabos)
    assert cabos[0].cordoalhas == 2 and cabos[0].forca_p0 == 278.0 and cabos[0].rpu_id == r.id
    assert pl.dica_do_cabo(cabos[0]) == ("Cabo 5 (1) Horiz Compr 2000 cm Nc 2 Ø 12.7 P0 278.0 kN Ancor PA "
                                         "Along 0.00 12.77 cm")


@pytest.mark.parametrize("ancoragem, pontas", [
    ("Ativa à esquerda", [("Ativa", "Passiva")] * 3),
    ("Ativa à direita", [("Passiva", "Ativa")] * 3),
    ("Duplamente ativa", [("Ativa", "Ativa")] * 3),
    ("Alternada", [("Ativa", "Passiva"), ("Passiva", "Ativa"), ("Ativa", "Passiva")])])
def test_ancoragens_dos_cabos_pela_rpu(ancoragem, pontas):
    cabos = pl.cabos_da_rpu(_rpu(ancoragem=ancoragem), 3, 0.0, {"inicio": 1.0, "fim": 2.0, "dupla": (3.0, 4.0)})
    assert [(c.ancoragem_inicio, c.ancoragem_fim) for c in cabos] == pontas
    for c in cabos:
        esperado = {("Ativa", "Passiva"): (1.0, 0.0), ("Passiva", "Ativa"): (0.0, 2.0), ("Ativa", "Ativa"): (3.0, 4.0)}
        assert (c.alongamento_inicio, c.alongamento_fim) == esperado[(c.ancoragem_inicio, c.ancoragem_fim)]


def test_inverter_e_inserir_ancoragem():
    c = pl.cabos_da_rpu(_rpu(), 1, 0.0, {"fim": 127.7})[0]
    inv = pl.ancoragens_invertidas(c)
    assert inv == {"ancoragem_inicio": "Ativa", "ancoragem_fim": "Passiva", "alongamento_inicio": 127.7,
                   "alongamento_fim": 0.0}
    assert pl.ponta_mais_proxima(c, (1.0, 0.3)) == "inicio" and pl.ponta_mais_proxima(c, (19.0, 0.0)) == "fim"
    assert pl.ancoragem_na_ponta(c, "inicio", "Ativa") == {"ancoragem_inicio": "Ativa", "alongamento_inicio": 0.0}
    assert pl.ancoragem_na_ponta(c, "fim", "Passiva") == {"ancoragem_fim": "Passiva", "alongamento_fim": 0.0}


def test_cabos_seguem_a_seta_da_rpu_salvo_os_invertidos():
    """Regra do Eng. Rodrigo (06/12/2026): a ponta ativa do cabo fica do lado da seta da RPU, a não ser quando o
    «Inverter ancoragens» foi usado. RPU «Ativa à direita» com 3 cabos; o 2º foi invertido; a RPU passa a «Ativa à
    esquerda»: o 1º e o 3º passam a ativa no início (alongamento total 127,7 mm vai junto), o 2º fica como está."""
    import dataclasses
    r = _rpu()
    cabos = pl.cabos_da_rpu(r, 3, 0.0, {"fim": 127.7})
    cabos[1] = dataclasses.replace(cabos[1], **pl.ancoragens_invertidas(cabos[1]))
    nova = dataclasses.replace(r, ancoragem="Ativa à esquerda")
    mud = dict(pl.cabos_seguindo_a_ancoragem(nova, "Ativa à direita", cabos))
    assert set(mud) == {cabos[0].id, cabos[2].id}
    assert mud[cabos[0].id] == {"ancoragem_inicio": "Ativa", "ancoragem_fim": "Passiva",
                                "alongamento_inicio": 127.7, "alongamento_fim": 0.0}
    # com os alongamentos da elevação, puxado dos dois lados: (60, 61) mm
    dupla = dict(pl.cabos_seguindo_a_ancoragem(dataclasses.replace(r, ancoragem="Duplamente ativa"),
                                               "Ativa à direita", cabos, {"inicio": 1.0, "fim": 2.0,
                                                                          "dupla": (60.0, 61.0)}))
    assert dupla[cabos[2].id]["alongamento_inicio"] == 60.0 and dupla[cabos[2].id]["alongamento_fim"] == 61.0
    assert cabos[1].id not in dupla


def test_rpu_sem_numero_no_nome():
    assert pl.numero_da_rpu(_rpu(nome="RPU 12")) == 12 and pl.numero_da_rpu(_rpu(nome="Faixa")) == 0


# --- pavimento, comandos e consistência -----------------------------------------------------------------------------
def _edificio_com_rpu():
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes)
    xs = [p[0] for la in pav.lajes for p in la.contorno]
    ys = [p[1] for la in pav.lajes for p in la.contorno]
    y = (min(ys) + max(ys)) / 2
    r = _rpu(pontos=[(min(xs) + 0.5, y), (max(xs) - 0.5, y)])
    cm.aplicar(ed, cm.criar(ed, r, pav.id))
    return proj, ed, pav, r


def test_cabos_no_pavimento_com_desfazer_validacao_e_arquivo():
    from estructo.modelo import arquivo_provisorio as ap
    from estructo.modelo import validar
    proj, ed, pav, r = _edificio_com_rpu()
    cabos = pl.cabos_da_rpu(r, 4)
    dif = cm.Diferenca("Gerar todos", ed.id, criados=tuple(
        cm.Entrada(c.id, "CaboLaje", pav.id, i, c) for i, c in enumerate(cabos)))
    cm.aplicar(ed, dif)
    assert len(pav.cabos_laje) == 4 and pl.consistencia_dos_cabos(pav) == []
    assert not [p for p in validar(proj, documentos=False) if "cabos_laje" in p.caminho]
    lido = ap.de_dicionario(ap.para_dicionario(proj))
    pav2 = next(p for p in lido.edificios[0].pavimentos if p.id == pav.id)
    assert [c.pontos for c in pav2.cabos_laje] == [c.pontos for c in pav.cabos_laje]
    assert pav2.cabos_laje[0].ancoragem_fim == "Ativa"
    cm.aplicar(ed, cm.alterar(ed, r.id, largura=3.0))                     # RPU mudou: aviso «Gerar todos»
    assert [m for _g, _i, m in pl.consistencia(pav) if "Gerar todos" in m]
    cm.reverter(ed, dif)
    assert pav.cabos_laje == []


def test_cabo_de_rpu_apagada_acusa_aviso():
    _proj, ed, pav, r = _edificio_com_rpu()
    for i, c in enumerate(pl.cabos_da_rpu(r, 2)):
        cm.aplicar(ed, cm.criar(ed, c, pav.id))
    cm.aplicar(ed, cm.apagar(ed, [r.id]))
    assert sum("não existe mais" in m for _g, _i, m in pl.consistencia_dos_cabos(pav)) == 2


def test_gerar_todos_pela_elevacao_da_rpu():
    """«Gerar todos» pela grelha: número de cabos, força e alongamentos da elevação da RPU (a mesma do modo Elevação e
    do modo Perdas)."""
    from estructo.lajes import detalhar_rpus as dt
    from estructo.lajes import elevacao_rpu as el
    from estructo.vigas import processamento as vp
    from estructo_ui.janelas.lajes_protendidas import JanelaLajesProtendidas
    proj, ed, pav, r = _edificio_com_rpu()
    g = vp.resolver_grelha(proj, ed, pav.id)
    central = JanelaLajesProtendidas.criterios_protensao(type("J", (), {"projeto": proj, "edificio": ed,
                                                                        "pavimento": pav})())
    ger = cp.gerar_todos(g, ed, pav, central)
    _env, ev, c = dt.elevacao_completa(g, ed, pav, r, central, especiais=False)
    assert ger.por_rpu == {r.id: ev.n_adotado} and len(ger.cabos) == ev.n_adotado
    assert all(k.forca_p0 == pytest.approx(ev.p0) for k in ger.cabos)
    perdas = el.perdas_da_rpu(ev, r, c["mu"], c["k"], c["acomodacao"], c["ep"])
    assert ger.cabos[0].alongamento_fim == pytest.approx(perdas.alongamentos[0], abs=0.05)
    assert ger.cabos[0].alongamento_inicio == 0.0


def test_gerar_todos_sem_grelha_usa_o_numero_da_rpu():
    _proj, ed, pav, r = _edificio_com_rpu()
    ger = cp.gerar_todos(None, ed, pav, {})
    assert len(ger.cabos) == 4 and all(k.forca_p0 == 0.0 for k in ger.cabos)
    assert any("sem a elevação" in a for a in ger.avisos)
    r.numero_cabos = 0
    assert cp.gerar_todos(None, ed, pav, {}).cabos == []
    assert math.isclose(pl.comprimento_do_cabo(ger.cabos[0]), pl.comprimento(r))


def test_desenho_do_cabo_como_o_eaglpro():
    """Desenho do EAGLPRO (D-1232) com as regras do Eng. Rodrigo de 07/12/2026 (D-1274): 2 cordoalhas a 8 cm (±4 cm do
    eixo) retas (tracejadas) por 50 cm da ponta e só então desviando até o eixo em 12D = 12 × 4 = 48 cm (até 98 cm);
    na ativa, placa 36 cm para fora da ponta e uma cunha por cordoalha com o vértice 23 cm além dela; na passiva, placa
    na ponta e o eixo começando no fim do trecho reto."""
    c = pl.cabos_da_rpu(_rpu(), 1)[0]                 # 2 cordoalhas, passiva no início (x = 0), ativa no fim (x = 20)
    y = c.pontos[0][1]
    linhas = cp.linhas_do_cabo(c)
    eixo = linhas[0]
    assert eixo[0] == pytest.approx((0.50, y)) and eixo[-1] == pytest.approx((20.0, y))
    voltas = [l for l in linhas[1:] if len(l) == 2 and l[0][0] == pytest.approx(0.50) and l[1] == pytest.approx((0.98, y))]
    assert sorted(l[0][1] - y for l in voltas) == pytest.approx([-0.04, 0.04])
    tracos = [l for l in linhas[1:] if len(l) == 2 and l[0][1] == l[1][1] and l[1][0] <= 0.50 + 1e-9
              and l[0][0] >= -1e-9 and abs(l[0][1] - y) > 0.03]
    assert min(l[0][0] for l in tracos) == pytest.approx(0.0) and max(l[1][0] for l in tracos) == pytest.approx(0.50)
    assert all(l[1][0] - l[0][0] <= 0.20 + 1e-9 for l in tracos)
    placas = [l for l in linhas[1:] if len(l) == 2 and l[0][0] == l[1][0]]
    assert sorted(round(l[0][0], 3) for l in placas) == [0.0, 20.36]
    cunhas = [l for l in linhas if len(l) == 3 and l[1][0] == pytest.approx(20.59)]
    assert len(cunhas) == 2 and all(l[0][0] == pytest.approx(20.36) for l in cunhas)
    # ativa (fim): retas de 20 − 0,50 = 19,50 até a placa, desvio de 48 cm para dentro (19,02)
    voltas_ativa = [l for l in linhas[1:] if len(l) == 2 and l[0][0] == pytest.approx(19.50)
                    and l[1] == pytest.approx((19.02, y))]
    assert len(voltas_ativa) == 2


def test_desvio_12d_da_cordoalha_de_fora_e_criterios_do_cabo():
    """4 cordoalhas a 8 cm: afastamentos ±4 e ±12 cm; depois dos 50 cm retos todas fecham no mesmo ponto, a 12D da de
    fora = 12 × 12 = 144 cm (até 1,94 m). Critérios gravados no cabo (`aplicar_desenho_das_ancoragens`, cm → m): 7 cm,
    reto de 60 cm na passiva e 10D → afastamentos ±3,5 e ±10,5 cm, desvio de 10 × 10,5 = 105 cm a partir de 60 cm."""
    c = pl.cabos_da_rpu(_rpu(cordoalhas_por_cabo=4), 1)[0]          # passiva no início (x = 0)
    y = c.pontos[0][1]

    def voltas(cabo, x0):
        return sorted((round(l[0][1] - y, 4), round(l[1][0], 4)) for l in cp.linhas_do_cabo(cabo)[1:]
                      if len(l) == 2 and l[0][0] == pytest.approx(x0) and l[1][1] == pytest.approx(y)
                      and l[1][0] > x0 + 1e-9)
    assert voltas(c, 0.50) == [(-0.12, 1.94), (-0.04, 1.94), (0.04, 1.94), (0.12, 1.94)]
    cp.aplicar_desenho_das_ancoragens(c, {"separacao_ancoragens": 7.0, "reto_ativa": 50.0, "reto_passiva": 60.0,
                                          "desvio_cordoalhas": 10.0})
    assert c.separacao_ancoragens == pytest.approx(0.07) and c.reto_passiva == pytest.approx(0.60)
    assert voltas(c, 0.60) == [(-0.105, 1.65), (-0.035, 1.65), (0.035, 1.65), (0.105, 1.65)]


def test_cabo_curto_encolhe_reto_e_desvio_juntos():
    """Cabo de 1,0 m, 2 cordoalhas: reto 0,50 + desvio 0,48 = 0,98 > 40 % × 1,0 = 0,40 → k = 0,40/0,98; o reto vira
    0,50·k e a volta ao eixo acaba em (0,50 + 0,48)·k = 0,40."""
    c = pl.cabos_da_rpu(_rpu(), 1)[0]
    y = c.pontos[0][1]
    c.pontos = [(0.0, y), (1.0, y)]
    k = 0.40 / 0.98
    voltas = [l for l in cp.linhas_do_cabo(c)[1:] if len(l) == 2 and l[0][0] == pytest.approx(0.50 * k)
              and l[1] == pytest.approx((0.40, y))]
    assert len(voltas) == 2


@pytest.mark.parametrize("nc, cunhas, rotulo", [(1, 1, []), (2, 2, []), (3, 3, []), (4, 4, []), (5, 1, ["5C"]),
                                                (6, 1, ["6C"])])
def test_flechas_por_cordoalha_ate_4_e_nc_acima(nc, cunhas, rotulo):
    """Regra do Eng. Rodrigo (06/12/2026): até 4 cordoalhas, uma flecha (cunha) por cordoalha na ativa; acima de 4,
    uma flecha só, com «nC» na frente dela (além do vértice da cunha, para fora do cabo)."""
    c = pl.cabos_da_rpu(_rpu(cordoalhas_por_cabo=nc), 1)[0]         # ativa no fim (x = 20)
    cunhas_desenho = [l for l in cp.linhas_do_cabo(c) if len(l) == 3]
    assert len(cunhas_desenho) == cunhas
    rot = cp.rotulos_do_cabo(c)
    assert [t for t, _p in rot] == rotulo
    for _t, p in rot:
        vertice = 20.0 + cp.PONTA_ATIVA + cp.CONE
        assert p[0] > vertice and p[1] == pytest.approx(c.pontos[0][1])
