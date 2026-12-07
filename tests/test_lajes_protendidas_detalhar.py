"""LP.3c2: Detalhar todas, catálogo de perfis, edição dos diagramas e altura da laje na RPU.

Oráculos à mão (cada conta escrita no teste):
- edição dos diagramas num diagrama de 5 estações (lóbulo entre momentos nulos interpolados, queda linear da
  diferença, escala do lóbulo, arredondamento sobre o apoio pela face mais solicitada, NBR 6118:2023, 14.6.3);
- altura por faixa: seção retangular b × h com o topo do corte (A = b·h, CG = topo − h/2);
- catálogo: abscissa na proporção do comprimento, tg θ dividida pela razão, excentricidade conservada, espelho
  x → L − x, translação somada à excentricidade;
- tensões do relatório: cabo reto no CG da seção retangular 1,00 × 0,20 m, σinf = −P/A + M/W com W = b·h²/6.
"""
from __future__ import annotations

import math

import pytest

from estructo.lajes import detalhar_rpus as dt
from estructo.lajes import diagramas_rpu as dr
from estructo.lajes import elevacao_rpu as el
from estructo.lajes import esforcos_rpu as er
from estructo.lajes import perfil_cabo as pc
from estructo.modelo import comandos as cm
from estructo.modelo import protensao_lajes as pl
from estructo.protensao import vpro


def _env(m: list[float], largura: float = 2.0, s=None, nomes=("QP1",)) -> er.EnvoltoriaRpu:
    """Envoltória sintética: uma combinação com M por metro `m` (total = m·b; picos = m)."""
    s = list(s or range(len(m)))
    return er.EnvoltoriaRpu("r", largura, list(nomes), [float(x) for x in s], [(float(x), 0.0) for x in s],
                            [[v * largura for _ in nomes] for v in m], [[v for _ in nomes] for v in m],
                            [[v for _ in nomes] for v in m], [(1.0, 0.0)] * len(s))


# --- edição dos diagramas -------------------------------------------------------------------------
def test_alterar_ponto_espalha_a_diferenca_ate_os_momentos_nulos():
    """M = [−2, 2, 4, 2, −2] em s = 0..4. Lóbulo positivo entre os nulos s = 0,5 e 3,5. Alterar s = 2 para 6:
    Δ = 2; pesos (1 − 0,5)/(2 − 0,5) = 1/3 em s = 1 e (3,5 − 3)/(3,5 − 2) = 1/3 em s = 3:
    M = [−2, 2 + 2/3, 6, 2 + 2/3, −2]; total = M·b (b = 2); picos com a mesma diferença."""
    env = _env([-2, 2, 4, 2, -2])
    assert dr.lobulo(env.s, env.por_metro(0), 2) == pytest.approx((0.5, 3.5))
    dr.alterar_ponto(env, 2.0, 6.0)
    esperado = [-2, 2 + 2 / 3, 6, 2 + 2 / 3, -2]
    assert env.por_metro(0) == pytest.approx(esperado)
    assert [v[0] for v in env.total] == pytest.approx([2 * x for x in esperado])
    assert [v[0] for v in env.pico_max] == pytest.approx(esperado)


def test_escalar_ponto_multiplica_o_lobulo():
    """Escalar s = 2 por 0,5: só o lóbulo positivo (s = 1, 2, 3) muda: [−2, 1, 2, 1, −2]."""
    env = _env([-2, 2, 4, 2, -2])
    dr.escalar_ponto(env, 2.2, 0.5)
    assert env.por_metro(0) == pytest.approx([-2, 1, 2, 1, -2])


def test_reducao_de_negativos_pela_face_mais_solicitada():
    """M = [−1, −3, −5, −3, −1]; apoio com faces em 1,2 e 2,5: M(1,2) = −3,4 e M(2,5) = −4; vale a de maior valor
    absoluto, −4 (NBR 6118:2023, 14.6.3, fig. 14.7): só s = 2 (−5) sobe para −4. Face positiva: nada muda."""
    env = _env([-1, -3, -5, -3, -1])
    dr.reducao_negativos(env, [(1.2, 2.5)])
    assert env.por_metro(0) == pytest.approx([-1, -3, -4, -3, -1])
    env2 = _env([1, -3, -5, -3, -1])
    dr.reducao_negativos(env2, [(0.0, 2.5)])
    assert env2.por_metro(0) == pytest.approx([1, -3, -5, -3, -1])


def test_edicoes_gravadas_aplicadas_em_ordem_numa_copia():
    """aplicar_edicoes: cópia (a envoltória da grelha não muda), na ordem gravada, com s a partir do início da RPU e
    só na combinação dada: escalar × 2 o lóbulo de s = 2 (início em 10 m) e depois alterar o mesmo ponto para 3."""
    env = _env([-2, 2, 4, 2, -2], s=[10, 11, 12, 13, 14], nomes=("QP1", "ELU1"))
    novo = dr.aplicar_edicoes(env, [{"tipo": "escalar", "s": 2.0, "valor": 2.0, "combinacao": "QP1"},
                                    {"tipo": "alterar", "s": 2.0, "valor": 3.0, "combinacao": "QP1"}], s0=10.0)
    assert env.por_metro(0) == pytest.approx([-2, 2, 4, 2, -2])
    # × 2: [−2, 4, 8, 4, −2]; nulos em 10 + 1/3 e 14 − 1/3; Δ = 3 − 8 = −5, peso (1 − 1/3)/(2 − 1/3) = 0,4
    assert novo.por_metro(0) == pytest.approx([-2, 4 - 5 * 0.4, 3, 4 - 5 * 0.4, -2])
    assert novo.por_metro(1) == pytest.approx([-2, 2, 4, 2, -2])
    assert "Alterar ponto" in dr.descricao({"tipo": "alterar", "s": 2.0, "valor": 3.0, "combinacao": "QP1"})


# --- altura da laje na RPU ------------------------------------------------------------------------------
def test_altura_por_faixa_e_inclusao_de_faixas():
    """Seções 2,00 × 0,20 com topo 0; faixa 1–2 m com h = 0,30: A = 0,60 m², CG = −0,15; fora dela, 0,40 e −0,10.
    Faixa nova 1–2 sobre 0–4 divide a antiga: (0, 1), (1, 2) nova, (2, 4)."""
    secoes = [el.secao_retangular(0.20, 2.0)] * 5
    novas = dr.aplicar_alturas(secoes, [0, 1, 2, 3, 4], [(1.0, 2.0, 0.30)], 2.0)
    assert [sc.area for sc in novas] == pytest.approx([0.40, 0.60, 0.60, 0.40, 0.40])
    assert novas[1].cg == pytest.approx(-0.15) and novas[0].cg == pytest.approx(-0.10)
    assert dr.incluir_altura([(0.0, 4.0, 0.30)], 2.0, 1.0, 0.25) == [(0.0, 1.0, 0.30), (1.0, 2.0, 0.25),
                                                                       (2.0, 4.0, 0.30)]


# --- elevação sintética: catálogo e relatório -----------------------------------------------------------
def _ev(comprimento: float = 8.0, n: int = 0, perfil=None, h: float = 0.20):
    s = [round(comprimento * i / 40, 6) for i in range(41)]
    rpu = pl.RegiaoProtensaoUniforme(pontos=[(0.0, 0.0), (comprimento, 0.0)], largura=1.0, numero_cabos=n,
                                     perfil=perfil or [])
    m = [10.0 * x * (comprimento - x) / comprimento for x in s]
    return rpu, el.elevacao(rpu, h, s, m, [0.0] * len(s))


def test_catalogar_e_importar_em_rpu_de_outro_comprimento():
    """Origem 8 m, destino 16 m (f = 2): o ponto em x vai a 2x, tg θ cai à metade e a excentricidade se conserva;
    espelhado, x′ = 1600 − 2x e θ′ = −θ′; transladado +1 cm, e + 1 cm."""
    _r, ev8 = _ev(8.0)
    _r, ev16 = _ev(16.0)
    cat = pc.para_catalogo(ev8)
    assert len(cat) == len(ev8.cabo.elevacao)
    pts = pc.do_catalogo(ev16, cat, 800.0)
    for (x, e, th), p in zip(cat, pts):
        assert p.x == pytest.approx(2 * x)
        assert math.tan(math.radians(p.theta)) == pytest.approx(math.tan(math.radians(th)) / 2)
        assert 100.0 * pc._e_de_z(ev16, p.x, p.z) == pytest.approx(e, abs=1e-6)
    esp = pc.do_catalogo(ev16, cat, 800.0, espelhar_perfil=True)
    x, e, th = cat[1]
    q = next(p for p in esp if abs(p.x - (1600 - 2 * x)) < 1e-6)
    assert 100.0 * pc._e_de_z(ev16, q.x, q.z) == pytest.approx(e, abs=1e-6)
    assert math.tan(math.radians(q.theta)) == pytest.approx(-math.tan(math.radians(th)) / 2)
    i_baixo = min(range(len(cat)), key=lambda k: cat[k][1])
    sub = pc.do_catalogo(ev16, cat, 800.0, transladar_cm=1.0)
    assert 100.0 * pc._e_de_z(ev16, sub[i_baixo].x, sub[i_baixo].z) == pytest.approx(cat[i_baixo][1] + 1.0, abs=1e-6)
    assert pc.alturas_do_catalogo([(1.0, 2.0, 0.3)], 8.0, 16.0, True) == [(12.0, 14.0, 0.3)]


def test_tensoes_excedidas_por_trecho():
    """Cabo reto no CG (z = 10 cm da laje de 20), 1 cabo: σinf = −P/A + M/W, A = 0,20 m², W = 0,2²/6 = 0,0066667 m³.
    M = [2, 10, 10, 2] kN·m/m: com P∞ da elevação (≈ 100 kN), M = 10 dá tração (> 0, limite da quase permanente) em x = 1 a 2."""
    s = [0.0, 1.0, 2.0, 3.0]
    rpu = pl.RegiaoProtensaoUniforme(pontos=[(0.0, 0.0), (3.0, 0.0)], largura=1.0, numero_cabos=1,
                                     perfil=[(0.0, 10.0, 0.0), (300.0, 10.0, 0.0)])
    m = [2.0, 10.0, 10.0, 2.0]
    ev = el.elevacao(rpu, 0.20, s, m, m)
    env = _env(m, largura=1.0, s=s)
    pinf = ev.pinf                       # a força da elevação (D-1271; oráculo dela em test_lajes_protendidas_lp9)
    a, w = 0.20, 0.2 ** 2 / 6.0
    sig = [(-pinf / a + mi / w) / 1000.0 for mi in m]
    assert sig[0] < 0 < sig[1]                                   # premissa do exemplo
    exc = dt.tensoes_excedidas(ev, env, ["quase permanente"], 30.0, {})
    assert len(exc) == 1
    e = exc[0]
    assert (e.combinacao, e.fibra, e.s0, e.s1) == ("QP1", "inferior", 1.0, 2.0)
    assert e.tensao == pytest.approx(sig[1]) and e.limite == pytest.approx(0.0)
    assert dt.tensoes_excedidas(ev, env, ["ELU"], 30.0, {}) == []          # ELU não verifica tensões


# --- detalhar todas pelo edifício-exemplo ------------------------------------------------------------
@pytest.fixture
def exemplo():
    from tools.exemplo_3d import projeto_exemplo
    from estructo.vigas import processamento as vp
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes)
    pav.protendido = True
    la = pav.lajes[0]
    xs, ys = [p[0] for p in la.contorno], [p[1] for p in la.contorno]
    my = round((min(ys) + max(ys)) / 2, 2)
    rpu = pl.RegiaoProtensaoUniforme(nome="RPU 1", pontos=[(round(min(xs) + 0.5, 2), my), (round(max(xs) - 0.5, 2), my)],
                                     largura=2.0, cordoalhas_por_cabo=2)
    pav.rpus.append(rpu)
    g = vp.resolver_grelha(proj, ed, pav.id)
    from estructo import criterios as cr
    chaves = ("compressao_qp", "tracao_qp", "compressao_freq", "tracao_freq", "mu", "k", "acomodacao", "ep",
              "inflexao", "momento_positivo", "momento_negativo", "espacamento_max_h", "espacamento_min", "reto_vao",
              "semi_extremo", "reto_ativa", "reto_passiva", "curvatura_minima", "m_positivo", "cordoalhas_por_cabo",
              "apoios", "inflexao_momento_nulo", "wk_lim", "eta_b", "c_passiva_sup", "c_passiva_inf",
              "bitola_passiva", "fyk_passiva", "gama_hiper_favoravel", "gama_hiper_desfavoravel")
    central = {k: cr.valor_efetivo(f"lajes_prot_{k}", (), ed.norma).valor for k in chaves}
    return proj, ed, pav, rpu, g, central


def _aplicar(ed, res):
    for ident, campos in res.alteracoes:
        cm.aplicar(ed, cm.alterar(ed, ident, **campos))


def test_detalhar_todas_apenas_as_alteradas(exemplo):
    """Opção 2 (padrão): RPU não detalhada é inicializada (grava critérios, número de cabos e perfil); rodar de novo
    não muda nada; alterada (largura), é recalculada com o número de cabos e os critérios PRESERVADOS, mesmo com a
    Central mudada; a opção 3 adota os critérios atuais e preserva o número de cabos."""
    proj, ed, pav, rpu, g, central = exemplo
    res = dt.detalhar_todas(g, ed, pav, 1, central, "06/12/2026")
    assert [r.situacao for r in res.rpus] == ["inicializada"]
    _aplicar(ed, res)
    n0 = rpu.detalhe["n"]
    assert n0 == res.rpus[0].n_cabos >= 1 and rpu.detalhe["perfil"] and not dt.alterada(rpu)
    assert rpu.detalhe["criterios"]["espacamento_max_h"] == central["espacamento_max_h"]
    res2 = dt.detalhar_todas(g, ed, pav, 1, central)
    assert [r.situacao for r in res2.rpus] == ["sem alteração"] and res2.alteracoes == []
    # a Central muda e a RPU muda: o detalhamento preserva os critérios do projeto da RPU e o número de cabos
    nova = {**central, "espacamento_max_h": 2.0}
    cm.aplicar(ed, cm.alterar(ed, rpu.id, largura=2.5))
    assert dt.alterada(rpu)
    _env, ev, c = dt.elevacao_completa(g, ed, pav, rpu, nova)
    assert c["espacamento_max_h"] == central["espacamento_max_h"] and ev.n_adotado == n0
    assert any("preservado do «Detalhar todas»" in a for a in ev.avisos)
    res3 = dt.detalhar_todas(g, ed, pav, 1, nova)
    assert [r.situacao for r in res3.rpus] == ["recalculada"] and res3.rpus[0].n_cabos == n0
    _aplicar(ed, res3)
    assert rpu.detalhe["criterios"]["espacamento_max_h"] == central["espacamento_max_h"]
    res4 = dt.detalhar_todas(g, ed, pav, 2, nova)
    assert res4.rpus[0].situacao == "recalculada" and res4.rpus[0].n_cabos == n0
    _aplicar(ed, res4)
    assert rpu.detalhe["criterios"]["espacamento_max_h"] == 2.0 and not rpu.hiperestatico_calculado
    assert any("hiperestático" in a for a in res4.avisos)


def test_detalhar_todas_para_todas_as_opcoes_reinicializa(exemplo):
    """Opção 1: apaga perfil editado, número de cabos dado e edições dos diagramas, e detalha com a Central."""
    proj, ed, pav, rpu, g, central = exemplo
    cm.aplicar(ed, cm.alterar(ed, rpu.id, numero_cabos=3, perfil=[(0.0, 5.0, 0.0), (100.0, 5.0, 0.0)],
                              edicoes_diagrama=[{"tipo": "reducao", "s": 0.0, "valor": 0.0, "combinacao": ""}]))
    res = dt.detalhar_todas(g, ed, pav, 0, central, "06/12/2026")
    campos = res.rpus[0].campos
    assert campos["perfil"] == [] and campos["numero_cabos"] == 0 and campos["edicoes_diagrama"] == []
    _aplicar(ed, res)
    assert not dt.alterada(rpu) and rpu.detalhe["n"] == res.rpus[0].n_cabos
    texto = dt.relatorio(res, ed.nome, pav.nome, "06/12/2026")
    assert "RPU 1" in texto and dt.OPCOES[0] in texto and "Resumo: 1 RPU(s)" in texto


def test_altura_e_edicoes_entram_na_elevacao(exemplo):
    """A altura por faixa troca a seção do trecho (h = 30 cm na RPU inteira: todas as estações) e as edições dos
    diagramas entram nos momentos da elevação (redução de negativos não aumenta |M| em nenhuma estação)."""
    proj, ed, pav, rpu, g, central = exemplo
    cm.aplicar(ed, cm.alterar(ed, rpu.id, alturas=[(0.0, pl.comprimento(rpu), 0.30)]))
    env, ev, _c = dt.elevacao_completa(g, ed, pav, rpu, central)
    assert all(sc.altura == pytest.approx(0.30) for sc in ev.secoes)
    assert any("Altura da laje alterada" in a for a in ev.avisos)
    base, _ev2, _ = dt.elevacao_completa(g, ed, pav, pl.RegiaoProtensaoUniforme(**{**rpu.__dict__, "alturas": []}),
                                        central)
    cm.aplicar(ed, cm.alterar(ed, rpu.id, edicoes_diagrama=[{"tipo": "escalar", "s": pl.comprimento(rpu) / 2,
                                                             "valor": 0.5, "combinacao": ""}]))
    env2, _ev3, _ = dt.elevacao_completa(g, ed, pav, rpu, central)
    i = min(range(len(env2.s)), key=lambda j: abs(env2.s[j] - env2.s[0] - pl.comprimento(rpu) / 2))
    assert env2.por_metro(0)[i] == pytest.approx(0.5 * base.por_metro(0)[i])


def test_catalogo_e_campos_novos_vao_e_voltam_no_arquivo(exemplo, tmp_path):
    """Catálogo no edifício (criar e apagar com desfazer) e RPU com alturas, edições e detalhe: salvar e abrir."""
    from estructo.modelo import arquivo_provisorio as ap
    proj, ed, pav, rpu, g, central = exemplo
    perf = pl.PerfilCatalogado(nome="SUP_RPU 1", pontos=[(0.0, 0.0, -1.0), (400.0, -5.0, 0.0), (800.0, 0.0, 1.0)],
                               comprimento=800.0, alturas=[(1.0, 2.0, 0.3)])
    h = cm.Historico(proj)
    h.executar(cm.criar(ed, perf))
    assert ed.perfis_cabos == [perf]
    cm.aplicar(ed, cm.alterar(ed, rpu.id, alturas=[(0.0, 1.0, 0.25)], detalhe={"n": 4, "assinatura": "x"},
                              edicoes_diagrama=[{"tipo": "escalar", "s": 1.0, "valor": 0.9, "combinacao": "QP1"}]))
    caminho = ap.salvar(proj, tmp_path / "lp3c2.estr")
    ed2 = ap.abrir(caminho).edificios[0]
    p2 = ed2.perfis_cabos[0]
    assert (p2.nome, p2.pontos, p2.comprimento, p2.alturas) == (perf.nome, perf.pontos, 800.0, [(1.0, 2.0, 0.3)])
    r2 = next(p for p in ed2.pavimentos if p.id == pav.id).rpus[0]
    assert r2.alturas == [(0.0, 1.0, 0.25)] and r2.detalhe["n"] == 4 and r2.edicoes_diagrama[0]["valor"] == 0.9
    h.desfazer()
    assert ed.perfis_cabos == []


def test_perfil_do_detalhe_vale_ate_o_recalcular(exemplo):
    """O perfil preservado no detalhe entra na elevação (sem perfil editado); cabo do mesmo comprimento."""
    proj, ed, pav, rpu, g, central = exemplo
    _aplicar(ed, dt.detalhar_todas(g, ed, pav, 1, central))
    _env, ev, _c = dt.elevacao_completa(g, ed, pav, rpu, central)
    assert [c for p in ev.cabo.elevacao for c in (p.x, p.z)] == pytest.approx(
        [c for x, z, _t in rpu.detalhe["perfil"] for c in (x, z)], abs=1e-3)
    assert any("Perfil preservado" in a for a in ev.avisos)
    assert isinstance(ev.cabo, vpro.Cabo)
