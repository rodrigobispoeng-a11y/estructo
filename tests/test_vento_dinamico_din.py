"""DIN.1 a DIN.3 (24/12/2026): modos do edifício, acelerações de conforto e vento com resposta dinâmica (NBR 6123:2023,
seção 9). Oráculos independentes:

1. ξ e C2: leituras a olho nas Figuras 20 a 25 ampliadas (não as curvas digitalizadas), com 2 % de tolerância.
2. Modelo discreto de 9.4.3, à mão. Categoria II (p = 0,15, bm = 1), V0 = 40 m/s, S1 = S3 = 1: Vp = 0,69·40 = 27,6 m/s;
   q0 = 0,613·27,6² = 466,96 N/m² = 0,46696 kN/m². Dois níveis a 10 e 20 m, com Ca·A = 100 e 50 m², m = 40 e 20 t e
   x = 0,5 e 1. f = 0,5 Hz: Vp/(f·L) = 27,6/900 = 0,030667. Com m0 = 40 t e A0 = 50 m²:
   (z/10)^p = 1 e 2^0,15 = 1,109569; β = 2 e 1,109569; ψ = 1 e 0,5; Σβx = 2,109569; Σψx² = 0,25 + 0,5 = 0,75;
   FH = 0,46696·50·2,109569/0,75·ξ = 65,6727·ξ; X̂ = FH·ψ·x = 32,8364·ξ nos dois níveis.
   X̄1 = 0,46696·100·1 = 46,696 kN; X̄2 = 0,46696·50·2^0,30 = 28,745 kN.
   Aceleração: X̂/m = 0,82091·ξ e 1,64182·ξ m/s²; u = a/(2π·0,5)² = a/9,8696.
3. Modos do pilar em balanço 20 × 40, C30, pisos a 3 e 6 m (`test_estabilidade_alfa._balanco`), massa só do peso próprio
   nos nós: 0,20·0,40·25 = 2 kN/m → 6 kN no nó a 3 m e 3 kN no do topo. Flexibilidade da viga em balanço (EI = 1):
   f11 = 27/3 = 9; f12 = 9·(18 − 3)/6 = 22,5; f22 = 216/3 = 72. Autovalores λ = 1/ω² de F·M: λ² − (9·m1 + 72·m2)·λ/EI +
   (9·72 − 22,5²)·m1·m2/EI² = 0. Inércias 0,40·0,20³/12 (balanço em X, a menor) e 0,20·0,40³/12 (em Y); E = Ecs (critérios).
4. Conforto, 9.6.2: residencial a 0,2 Hz: 0,01·4,08·0,2^(−0,445) = 0,0408·2,04668 = 0,083504 m/s².
"""
import math
from dataclasses import replace

import pytest

from estructo.analitico import cargas, portico
from estructo.analitico import dinamica_vento as dv
from estructo.analitico import vento as vt
from estructo.cargas import vento_dinamico as vd
from estructo.modelo import Criterio
from test_estabilidade_alfa import _balanco

norma = pytest.mark.norma("NBR 6123", "9")


@norma
@pytest.mark.parametrize("cat, zeta, x, h, l1, lido", [
    ("II", 0.01, 0.15, 25, 0.0, 4.63), ("II", 0.02, 0.15, 100, 20.0, 2.59), ("IV", 0.01, 0.15, 200, 80.0, 4.86),
    ("IV", 0.02, 0.15, 50, 15.0, 5.61), ("V", 0.02, 0.15, 25, 25.0, 8.22), ("I", 0.01, 0.15, 100, 0.0, 2.585),
    ("III", 0.02, 0.01, 50, 15.0, 1.87), ("V", 0.01, 0.01, 200, 80.0, 4.01), ("I", 0.02, 0.01, 200, 20.0, 0.73),
    ("IV", 0.02, 0.04, 50, 40.0, 3.01), ("II", 0.01, 0.01, 50, 0.0, 1.64)])
def test_xi_contra_a_leitura_a_olho(cat, zeta, x, h, l1, lido):
    assert vd.fator_xi(cat, zeta, x, h, l1) == pytest.approx(lido, rel=0.02)


@norma
def test_xi_segundo_modo_e_interpolacoes():
    um = vd.fator_xi("II", 0.02, 0.15, 100, 0.0)
    assert vd.fator_xi("II", 0.02, 0.15, 100, 0.0, modo=2) == pytest.approx(um * 1.67, rel=0.01)       # C2 lido: 1,67
    # entre curvas o fator fica entre os valores delas; fora, vale o lado seguro
    a, b = vd.fator_xi("IV", 0.01, 0.05, 50, 5.0), vd.fator_xi("IV", 0.02, 0.05, 50, 5.0)
    assert b < vd.fator_xi("IV", 0.015, 0.05, 50, 5.0) < a
    assert vd.fator_xi("IV", 0.008, 0.05, 50, 5.0) > a
    assert vd.fator_xi("IV", 0.05, 0.05, 50, 5.0) == pytest.approx(b)
    assert vd.fator_xi("IV", 0.02, 0.05, 100, 0.0) < vd.fator_xi("IV", 0.02, 0.05, 70, 0.0) < vd.fator_xi("IV", 0.02, 0.05, 50, 0.0)
    assert vd.fator_xi("IV", 0.02, 0.05, 12, 0.0) == pytest.approx(vd.fator_xi("IV", 0.02, 0.05, 25, 0.0))
    assert vd.fator_xi("IV", 0.02, 0.16, 50, 0.0) > vd.fator_xi("IV", 0.02, 0.15, 50, 0.0)
    with pytest.raises(ValueError):
        vd.fator_xi("VI", 0.02, 0.05, 50, 0.0)


@norma
def test_curvas_crescem_e_se_ordenam():
    """Em todo o eixo: h maior, ζ maior e fachada mais larga dão ξ menor (é como as curvas se empilham nas figuras). No
    canto esquerdo da categoria V as pontilhadas de 200 e de 100 m se encostam: folga de 2 %."""
    xs = [0.01 + 0.0025 * k for k in range(57)]
    for cat in vd.TABELA_32:
        for x in xs:
            for h1, h2 in ((25, 50), (50, 100), (100, 200)):
                for z in (0.01, 0.02):
                    v = [vd.fator_xi(cat, z, x, h1, r * h1) for r in vd.LARGURAS[h1]]
                    w = [vd.fator_xi(cat, z, x, h2, r * h2) for r in vd.LARGURAS[h2]]
                    assert v[0] > v[1] >= 0.98 * v[2] and w[0] > w[1] >= 0.98 * w[2]
                    assert all(a > 0.98 * b for a, b in zip(v, w)), (cat, x, h1, z)
            assert vd.fator_xi(cat, 0.01, x, 50, 0.0) > vd.fator_xi(cat, 0.02, x, 50, 0.0)


@norma
def test_modelo_discreto_a_mao():
    vp = vd.velocidade_de_projeto(40.0, 1.0, 1.0)
    assert vp == pytest.approx(27.6) and vd.q0(vp) == pytest.approx(0.46696, rel=1e-5)
    niveis = [vd.Nivel(10.0, 100.0, 40.0, 0.5), vd.Nivel(20.0, 50.0, 20.0, 1.0)]
    r = vd.resposta(niveis, 0.5, vp, "II", 0.02, 20.0, 7.5)
    assert r.vp_fl == pytest.approx(0.030667, rel=1e-4)
    assert r.medias == pytest.approx((46.696, 28.745), rel=1e-4)
    assert r.flutuantes == pytest.approx((32.8364 * r.xi,) * 2, rel=1e-5)
    assert r.aceleracoes == pytest.approx((0.82091 * r.xi, 1.64182 * r.xi), rel=1e-5)
    assert r.deslocamentos[1] == pytest.approx(1.64182 * r.xi / 9.8696, rel=1e-4)
    # a forma do modo vale com qualquer escala e sinal
    outra = vd.resposta([replace(n, x=-3.0 * n.x) for n in niveis], 0.5, vp, "II", 0.02, 20.0, 7.5)
    assert outra.flutuantes == pytest.approx(r.flutuantes) and outra.aceleracoes == pytest.approx(r.aceleracoes)


@norma
def test_conforto_e_percepcao():
    assert vd.aceleracao_limite(0.2) == pytest.approx(0.083504, rel=1e-4)
    assert vd.aceleracao_limite(0.2, "comercial") == pytest.approx(0.083504 * 1.5, rel=1e-4)
    assert vd.aceleracao_limite(3.0) == pytest.approx(0.0408)                 # acima de 1 Hz, o valor de 1 Hz
    assert [vd.percepcao(a) for a in (0.04, 0.06, 0.2, 0.9, 1.6)] == [
        "Imperceptível", "Perceptível", "Incômoda", "Muito incômoda", "Intolerável"]
    assert len(vd.limites_de_aplicacao(0.15, 210.0)) == 2 and not vd.limites_de_aplicacao(0.3, 100.0)


def _modelo(nivel=dv.ACELERACOES):
    proj, ed = _balanco()
    ed.vento.casos = [replace(ed.vento.casos[0]), replace(ed.vento.casos[0], angulo=math.pi / 2)]
    for chave, valor in (("vento_analise_dinamica", nivel), ("servico_modulo_tf_tqs", 0.0), ("els_fator_modulo", 1.0)):
        proj.criterios.append(Criterio(chave, valor, "edifício", ed.id))
    return proj, ed, cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))


def _frequencias(inercia):
    ei = 0.875 * 5600.0 * math.sqrt(30.0) * 1000.0 * inercia
    m1, m2 = 6.0 / 9.80665, 3.0 / 9.80665
    b, c = (9.0 * m1 + 72.0 * m2) / ei, (9.0 * 72.0 - 22.5 ** 2) * m1 * m2 / ei ** 2
    raiz = math.sqrt(b * b - 4.0 * c)
    return [1.0 / (2 * math.pi * math.sqrt(lam)) for lam in ((b + raiz) / 2, (b - raiz) / 2)]


def test_modos_do_balanco_a_mao():
    proj, ed, snap = _modelo()
    m = dv.modos_do_edificio(proj, ed, snap)
    assert m.massas == pytest.approx((3.0 / 9.80665, 6.0 / 9.80665, 3.0 / 9.80665), rel=1e-9)
    x, y = _frequencias(0.40 * 0.20 ** 3 / 12), _frequencias(0.20 * 0.40 ** 3 / 12)
    primeiro = {}
    for modo in m.modos:
        primeiro.setdefault(modo.tipo, modo)
    # a mola horizontal da base (500 000 kN/m) baixa um pouco as frequências
    assert primeiro["flexão em X"].frequencia == pytest.approx(x[0], rel=2e-3)
    assert primeiro["flexão em Y"].frequencia == pytest.approx(y[0], rel=2e-3)
    achados = [q.frequencia for q in m.modos if q.tipo == "flexão em X"]
    assert achados[1] == pytest.approx(x[1], rel=1e-2)
    assert dv.modo_da_direcao(m, 0.0)[0].numero == primeiro["flexão em X"].numero
    assert dv.modo_da_direcao(m, math.pi / 2)[0].numero == primeiro["flexão em Y"].numero
    # massa efetiva (Clough e Penzien, 13-2): a soma de todos os modos é a massa total; os dois de flexão do balanço levam a
    # dos dois pisos (9 de 12 kN) e o do nó da base sobre a mola, muito mais rígido, leva o resto
    x_ = [q.participacao[0] for q in m.modos if q.tipo == "flexão em X"]
    assert sum(x_[:2]) == pytest.approx(0.75, abs=0.01) and sum(q.participacao[0] for q in m.modos) == pytest.approx(1.0)


def test_massa_concentrada_desconta_a_carga_para_cima():
    import numpy as np
    from estructo.analitico.solver import nucleo as nu
    F = np.zeros(18)
    F[[2, 8, 14]] = -30.0, 10.0, -60.0
    m = nu.massas_nodais(F)
    assert m[1] == 0.0 and m.sum() == pytest.approx(80.0 / 9.80665)
    assert m[2] == pytest.approx(2.0 * m[0])


@norma
def test_resposta_do_edificio_pelo_modelo_discreto():
    """As forças e a aceleração saem de 9.4.3 com as áreas de influência à mão: o balanço tem a fachada da seção (0,40 m no
    vento de X), pisos a 3 e 6 m: A = 0,4·3 = 1,2 e 0,4·1,5 = 0,6 m², Ca = 1,2; categoria II, V0 = 40."""
    proj, ed, snap = _modelo()
    proj.criterios += [Criterio("vento_dinamica_xi_largura", "fachada", "edifício", ed.id),
                       Criterio("vento_dinamica_area", "fachada", "edifício", ed.id)]
    casos, _av = vt.casos_do_edificio(proj, ed)
    d = dv.calcular(proj, ed, snap, casos)
    r = next(k for k in d.casos if k.angulo == 0.0)
    m = d.modos
    modo = next(k for k in m.modos if k.numero == r.modo)
    x1, x2 = modo.pisos[1][0], modo.pisos[2][0]
    m1, m2 = 6.0 / 9.80665, 3.0 / 9.80665
    q = 0.613 * (0.69 * 40.0) ** 2 / 1000.0
    a1, a2, am = 1.2 * 1.2, 1.2 * 0.6, 1.2 * 0.6
    xi = vd.fator_xi("II", 0.02, 27.6 / (r.frequencia * 1800.0), 6.0, 0.4)
    soma = a1 * 0.3 ** 0.15 * x1 + a2 * 0.6 ** 0.15 * x2 + am * 0.075 ** 0.15 * modo.pisos[0][0]
    k = q * soma / (m1 * x1 ** 2 + m2 * x2 ** 2 + 3.0 / 9.80665 * modo.pisos[0][0] ** 2) * xi
    esperadas = (q * a1 * 0.3 ** 0.3 + m1 * k * x1, q * a2 * 0.6 ** 0.3 + m2 * k * x2)
    assert r.projeto.forcas[1:] == pytest.approx(esperadas, rel=1e-9)
    # conforto: a pressão com S3 = 0,54 e o ξ na velocidade dela
    xi_c = vd.fator_xi("II", 0.02, 0.54 * 27.6 / (r.frequencia * 1800.0), 6.0, 0.4)
    assert r.aceleracao_x == pytest.approx(abs(k * x2) / xi * xi_c * 0.54 ** 2, rel=1e-9)
    assert r.aceleracao_y < 1e-6 * r.aceleracao_x


@norma
def test_area_pela_forca_estatica_a_mao():
    """DIN.6 (padrão, como o TQS): Ca·A = F estática ÷ q na cota do piso desde o mais baixo, também com vento só acima da
    cota 3. À mão no balanço (categoria II, classe A: S2 = 1,00·1,00·(z/10)^0,085; V0 = 40): a média do piso é
    X̄ = F·0,69²·(z/10)^0,30 ÷ (z/10)^0,17 = 0,4761·F·(z/10)^0,13: a 3 m 0,4071·F e a 6 m 0,4455·F."""
    for inicial in (None, 3.0):
        proj, ed, snap = _modelo()
        ed.vento.classe = "A"
        ed.vento.casos[0].cota_inicial = inicial
        casos, _av = vt.casos_do_edificio(proj, ed)
        estatica = {p.indice: p.forca for p in casos[0].forcas.pisos}
        r = next(k for k in dv.calcular(proj, ed, snap, casos).casos if k.angulo == 0.0)
        assert r.projeto.medias[1:] == pytest.approx((0.4071 * estatica[1], 0.4455 * estatica[2]), rel=2e-4)
        # flutuante: X̂ = m·x·q0·Σ(Ca·A·(z/10)^p·x)/Σ(m·x²)·ξ, com q0·Ca·A·(z/10)^p = 0,4761·F·(z/10)^(0,15 − 0,17)
        x = [p[0] for p in r_modo(proj, ed, snap, r)]
        m = [3.0 / 9.80665, 6.0 / 9.80665, 3.0 / 9.80665]
        base = casos[0].forcas.na_base * 0.3 ** -0.02 * x[0]      # a meia faixa da base com a cota do 1º piso
        soma = 0.4761 * (base + estatica[1] * 0.3 ** -0.02 * x[1] + estatica[2] * 0.6 ** -0.02 * x[2])
        k = soma / sum(a * b * b for a, b in zip(m, x)) * r.projeto.xi
        assert r.projeto.flutuantes[1:] == pytest.approx((k * m[1] * x[1], k * m[2] * x[2]), rel=1e-6)


def test_aceleracoes_nao_mudam_com_a_area_das_forcas():
    """Decisão do Eng. Rodrigo (24/12/2026): as acelerações são as da norma, com a fachada, nas duas opções; as forças mudam."""
    saida = {}
    for opcao in ("fachada", "força estática"):
        proj, ed, snap = _modelo(dv.FORCAS)
        proj.criterios.append(Criterio("vento_dinamica_area", opcao, "edifício", ed.id))
        casos, _av = vt.casos_do_edificio(proj, ed)
        saida[opcao] = next(k for k in dv.calcular(proj, ed, snap, casos).casos if k.angulo == 0.0)
    a, b = saida.values()
    assert a.aceleracao_x == b.aceleracao_x and a.conforto == b.conforto
    assert a.projeto.forcas != b.projeto.forcas


def r_modo(proj, ed, snap, r):
    return next(k for k in dv.modos_do_edificio(proj, ed, snap).modos if k.numero == r.modo).pisos


def test_medias_da_rodada_com_as_forcas():
    """Rodada EST-OP-DIN-16F (24/12/2026; medida externa): categoria II, classe C, V0 45, pórtico desde 0 e vento desde 6 m.
    Força estática → parcela média do TQS por piso (tf), lida do FOR0001.POR menos massa × aceleração."""
    from types import SimpleNamespace as NS
    v = NS(categoria="II", classe="C", v0=45.0, s1=1.0, s3=1.0)
    base = vd.q0(vd.velocidade_de_projeto(45.0, 1.0, 1.0))
    for z, estatica, media in ((6.0, 4.734, 2.373), (12.0, 9.867, 5.301), (30.0, 12.939, 7.618), (54.0, 14.871, 9.286),
                               (57.0, 7.479, 4.695)):
        assert base * dv.area_pela_forca_estatica(estatica, z, v) * (z / 10.0) ** 0.30 == pytest.approx(media, rel=5e-4)


def test_forcas_do_portico_so_com_o_criterio():
    proj, ed, snap = _modelo(dv.NAO)
    s0, _a = vt.acoes_horizontais(proj, ed, snap)
    proj, ed, snap = _modelo(dv.ACELERACOES)
    s1, _a = vt.acoes_horizontais(proj, ed, snap)
    proj, ed, snap = _modelo(dv.FORCAS)
    s2, _a = vt.acoes_horizontais(proj, ed, snap)

    def soma(s, caso="Vento 0°"):
        return sum(c.forca[0] for c in s.cargas_nodais if c.caso == caso)
    assert soma(s1) == pytest.approx(soma(s0))
    casos, _av = vt.casos_do_edificio(proj, ed)
    r = next(k for k in dv.calcular(proj, ed, snap, casos).casos if k.angulo == 0.0)
    assert soma(s2) == pytest.approx(sum(r.projeto.forcas), rel=1e-6)
    assert soma(s2) != pytest.approx(soma(s0), rel=0.02)
    assert soma(s0) == pytest.approx(r.estatica, rel=1e-6)


def test_massa_dos_nos_internos_do_nucleo_entra_nos_modos():
    """O núcleo cria nós dentro dos trechos das vigas que o snapshot não tem: a massa que cai neles conta no piso. A massa
    é a soma das reações do caso sobre g e o modo fundamental de um prédio regular leva a maior parte dela."""
    from estructo.analitico.solver import snapshot as ss
    from tools.obra_padrao_cargas_tqs import projeto_cargas
    proj = projeto_cargas(1)
    ed = proj.edificios[0]
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    s = dv.snapshot_da_massa(snap, dv.fatores_de_massa(proj, ed, snap), 1.0)
    peso = sum(v[2] for v in ss.resolver_snapshot(s, dv.CASO_MASSA).reacoes.values())
    m = dv.modos_do_edificio(proj, ed, snap)
    assert m.massa_total == pytest.approx(peso / 9.80665, rel=1e-9)
    assert dv.modo_da_direcao(m, 0.0)[1] > 0.5 and dv.modo_da_direcao(m, math.pi / 2)[1] > 0.5
    for k in range(3):
        assert sum(q.participacao[k] for q in m.modos) <= 1.0 + 1e-9


def test_estabilidade_guarda_a_dinamica():
    from estructo.analitico import estabilidade as es
    proj, ed, _snap = _modelo()
    rel = es.do_edificio(proj, ed)
    assert rel.dinamica is not None and [r.angulo for r in rel.dinamica.casos] == [0.0, math.pi / 2]
    proj, ed, _snap = _modelo(dv.NAO)
    assert es.do_edificio(proj, ed).dinamica is None


def test_piso_abaixo_da_cota_inicial_leva_a_parcela_flutuante():
    """O vento começa na cota 3: a faixa de baixo não recebe vento, mas a massa do piso a 3 m vibra. Tudo o que o modelo
    discreto dá acima da base chega ao pórtico, nos dois modos do S2."""
    from estructo.cargas.forcas_vento import COTA_DO_PISO, MEIO_DA_FAIXA
    for modo in (MEIO_DA_FAIXA, COTA_DO_PISO):
        proj, ed, snap = _modelo(dv.FORCAS)
        ed.vento.casos[0].cota_inicial = 3.0
        proj.criterios.append(Criterio("vento_cota_s2", modo, "edifício", ed.id))
        casos, _av = vt.casos_do_edificio(proj, ed)
        r = next(k for k in dv.calcular(proj, ed, snap, casos).casos if k.angulo == 0.0)
        s, _a = vt.acoes_horizontais(proj, ed, snap)
        assert r.projeto.flutuantes[1] > 0.0
        assert sum(c.forca[0] for c in s.cargas_nodais if c.caso == "Vento 0°") == pytest.approx(sum(r.projeto.forcas), rel=1e-6)


def test_vento_obliquo_ao_modo():
    """Vento a 45° sobre um modo só em Y: a força modal é a projeção sen 45° da do vento em Y (mesmas áreas e massas), e a
    aceleração em Y também; em X, nada."""
    pisos = ((0.0, 0.0), (0.0, 0.5), (0.0, 1.0))
    m = dv.ModosDoEdificio((0.0, 3.0, 6.0), (0.3, 0.6, 0.3), (dv.Modo(1, 0.5, (0.0, 0.8, 0.0), pisos),), ({},))
    _proj, ed, _snap = _modelo()
    forcas = vt.fv.forcas_por_piso([0.0, 3.0, 6.0], [1.0, 1.0], 1.0, 40.0, 1.0, 1.0, "II", "A")
    original, vt.larguras_das_faixas = vt.larguras_das_faixas, lambda *_a: [1.0, 1.0]
    try:
        reto, obliquo = (dv.resposta_do_caso(ed, m, vt.CasoDeVento("v", a, 0, forcas, ""), None, 0.02, 0.54, "residencial")
                         for a in (math.pi / 2, math.pi / 4))
    finally:
        vt.larguras_das_faixas = original
    assert reto.aceleracao_y == pytest.approx(reto.conforto.aceleracoes[-1])
    assert obliquo.aceleracao_y == pytest.approx(reto.aceleracao_y * math.sin(math.pi / 4))
    assert obliquo.aceleracao_x == 0.0


def test_massa_nula_ou_topo_sem_massa():
    niveis = [vd.Nivel(10.0, 100.0, 40.0, -0.5), vd.Nivel(20.0, 50.0, 0.0, 0.0)]
    r = vd.resposta(niveis, 0.5, 27.6, "II", 0.02, 20.0, 7.5)
    assert r.flutuantes[0] > 0.0 and r.flutuantes[1] == 0.0
    proj, ed, snap = _modelo(dv.FORCAS)
    proj.criterios.append(Criterio("vento_dinamica_massa_pp", 0.0, "edifício", ed.id))
    casos, _av = vt.casos_do_edificio(proj, ed)
    d, iguais, avisos = dv.do_projeto(proj, ed, snap, casos)
    assert not (d and d.casos) and [k.forcas for k in iguais] == [k.forcas for k in casos] and avisos


def test_resumo_mostra_as_aceleracoes():
    from types import SimpleNamespace as NS
    from estructo import resumo_estrutural as re_
    proj, ed, snap = _modelo()
    casos, _av = vt.casos_do_edificio(proj, ed)
    d = dv.calcular(proj, ed, snap, casos)
    pag = re_.conforto_ao_vento(NS(edificio=ed, projeto=proj), d)
    r = d.casos[0]
    assert f"{r.aceleracao_x:.3f}".replace(".", ",") in pag and r.percepcao in pag and "Flexão em X" in pag
    assert "O pórtico usa as forças estáticas" in pag and "TQS" not in pag
    assert "Não calculadas" in re_.conforto_ao_vento(NS(edificio=ed, projeto=proj), None)


def test_xi_do_edificio_como_linha():
    """DIN.5 (padrão): ξ com ℓ1/h = 0 e a altura total; entre alturas, linear. No modelo pequeno, sem cota
    inicial, só a largura muda."""
    proj, ed, snap = _modelo()
    casos, _av = vt.casos_do_edificio(proj, ed)
    r = next(k for k in dv.calcular(proj, ed, snap, casos).casos if k.angulo == 0.0)
    assert r.projeto.xi == pytest.approx(vd.fator_xi("II", 0.02, 27.6 / (r.frequencia * 1800.0), 6.0, 0.0))
    # linear na altura: a média de 50 e 100 m a 75 m
    x = 0.03
    meio = [vd.fator_xi("II", 0.02, x, h, 0.0) for h in (50, 75, 100)]
    assert meio[1] == pytest.approx((meio[0] + meio[2]) / 2)


def test_xi_e_aceleracao_da_rodada_de_20_pavimentos():
    """Rodada EST-OP-DIN-16 (24/12/2026): frequências 0,31807 e 0,33212 Hz, 57 m, categoria II, V0 45, S3 0,54, ζ 2 %: ξ lido
    1,7099 e 1,6908 (medida externa; a leitura dos ábacos tem ~1 %)."""
    vp = vd.velocidade_de_projeto(45.0, 1.0, 0.54)
    for f, lido in ((0.31807, 1.7099), (0.33212, 1.6908)):
        assert vd.fator_xi("II", 0.02, vp / (f * 1800.0), 57.0, 0.0) == pytest.approx(lido, rel=0.01)


def test_temperatura_e_retracao_nao_entram_na_massa():
    """TR.1: a deformação imposta não tem massa: os modos não mudam com ela."""
    from dataclasses import replace

    from estructo.analitico import contrato as ct
    proj, ed, snap = _modelo()
    antes = dv.modos_do_edificio(proj, ed, snap)
    barra = snap.barras[0].id
    com = replace(snap, casos=snap.casos + (ct.CasoAnalise("T1", "ELS", "temperatura"),), hash="",
                  deformacoes_impostas=(ct.DeformacaoImposta("t", "T1", barra, 1e-4, (0.0, 0.0, 0.0), ()),))
    depois = dv.modos_do_edificio(proj, ed, com)
    assert depois.massas == antes.massas
    assert [m.frequencia for m in depois.modos] == pytest.approx([m.frequencia for m in antes.modos])
