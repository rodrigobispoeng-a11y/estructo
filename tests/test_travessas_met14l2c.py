"""MET.14l2c: travessas entre dois perfis (D-4277). Oráculos: um quadro plano montado barra a barra aqui no teste (cortante e momento nas travessas e nos perfis), a
integração ponto a ponto dos cordões e contas à mão nas docstrings."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import secoes as se
from estructo.aco import travessas as tr
from estructo.aco.ligacao_mef import LigacaoInvalida
from estructo.aco.materiais import Aco

A36 = Aco("ASTM A36", 250.0, 400.0)
U8, W = 'U 8" × 17,10', "W 200 × 46,1"
F = tr.Forcas


def _par(presa: str = tr.SOLDADA, perfil: str = U8, largura: float = 250.0, casos: dict | None = None, **k) -> tr.Travessas:
    return replace(tr.sugerir(se.secao(perfil), A36, largura, 6.0, presa, casos=casos or {"C": F(400.0)}), **k)


def _conta(r: tr.Resultado, titulo: str, caso: str = "C"):
    return next(x for _, c, x in r.verificacoes if x.titulo == titulo and c in (caso, ""))


# --- a geometria ----------------------------------------------------------------------------------------------------------
def test_a_distancia_entre_os_centros_depende_do_lado_da_alma():
    """U 8" × 17,10: b = 57,4 e xg = 14,5 mm. De fora a fora 250 mm: almas por fora, 250 − 2·14,5 = 221 mm; costas com costas, 250 − 2·(57,4 − 14,5) = 164. O vão da chapa é o
    mesmo: 250 − 2·57,4 = 135. No W 200 × 46,1 (b = 203), com 600 de fora a fora: 397."""
    assert 1000 * _par().h0 == pytest.approx(221.0, abs=0.5) and 1000 * _par(alma_por_fora=False).h0 == pytest.approx(164.0, abs=0.7)
    assert _par().vao == pytest.approx(135.2, abs=0.2)
    assert 1000 * _par(perfil=W, largura=600.0).h0 == pytest.approx(397.0)


@pytest.mark.parametrize("presa", [tr.SOLDADA, tr.PARAFUSADA])
@pytest.mark.parametrize("perfil,largura", [(U8, 250.0), ('U 6" × 12,20', 200.0), ('U 12" × 30,80', 400.0), (W, 600.0), ("W 150 × 22,5", 450.0)])
def test_a_medida_de_partida_cumpre_as_disposicoes(presa, perfil, largura):
    r = tr.verificar(_par(presa, perfil, largura, {"C": F(100.0)}))
    assert [x.titulo for _, c, x in r.verificacoes if not c and not x.ok] == [] and r.ok


@pytest.mark.parametrize("mexe,texto", [
    ({"perfil": lambda: se.secao('L 3" × 5/16"')}, "dois perfis U"), ({"perfil": lambda: se.secao("U 200 × 75 × 4,75")}, "formado a frio"), ({"largura": 115.0}, "quase se encostam"), ({"passo": 2.5}, "pelo menos duas no vão"), ({"altura": 650.0}, "umas sobre as outras"),
    ({"sobrepoe": 60.0}, "passa da mesa"), ({"sobrepoe": 30.0}, "pelo menos 40 mm"), ({"sobrepoe": 55.0}, "não cabe o cordão"), ({"t": 0.0}, "positivos"), ({"presa": "colada"}, "soldadas ou parafusadas"),
    ({"casos": {}}, "um caso de carga"), ({"presa": tr.PARAFUSADA, "furos": ((25.0, 0.0),)}, "pelo menos dois parafusos"),
    ({"presa": tr.PARAFUSADA, "furos": ((60.0, 40.0), (60.0, -40.0))}, "fora da parte da chapa")])
def test_o_que_nao_se_calcula(mexe, texto):
    with pytest.raises(LigacaoInvalida, match=texto):
        tr.verificar(replace(_par(), **{k: v() if callable(v) else v for k, v in mexe.items()}))


@pytest.mark.parametrize("perfil,largura,por_fora,x,cabe", [
    (W, 600.0, True, 100.0, False), (W, 600.0, True, 65.0, True), (W, 600.0, True, 75.0, False), (W, 600.0, True, 130.0, True), (W, 600.0, True, 120.0, False),
    (U8, 250.0, True, 38.0, True), (U8, 250.0, True, 40.0, False), (U8, 250.0, False, 20.0, True), (U8, 250.0, False, 17.0, False)])
def test_a_porca_fica_fora_da_alma(perfil, largura, por_fora, x, cabe):
    """Parafuso de 12,7. No W 200 × 46,1 (b = 203, alma de 7,2, raio de 10,3 mm) a alma vai de 97,9 a 105,1: o centro fica até 97,9 − 10,3 − 12,7 = 74,9 ou depois de 128,1. No
    U 8" (b = 57,4, alma de 5,6): até 57,4 − 5,6 − 12,7 = 39,1 com a alma do lado de fora, e depois de 5,6 + 12,7 = 18,3 com ela do lado do vão."""
    t = _par(tr.PARAFUSADA, perfil, largura, alma_por_fora=por_fora, d=12.7, furos=((x, -40.0), (x, 40.0)), sobrepoe=57.0 if perfil == U8 else 170.0)
    if cabe:
        tr.verificar(t)
    else:
        with pytest.raises(LigacaoInvalida, match="bate na alma"):
            tr.verificar(t)


def test_cobrimento_minimo_da_chapa_soldada():
    """W 310 × 97,0: mesa de 15,4 mm e chapa de 19: 5·15,4 = 77 mm."""
    for sobrepoe, cabe in ((75.0, False), (80.0, True)):
        t = _par(perfil="W 310 × 97,0", largura=900.0, t=19.0, sobrepoe=sobrepoe)
        if cabe:
            tr.verificar(t)
        else:
            with pytest.raises(LigacaoInvalida, match="cinco vezes"):
                tr.verificar(t)


def test_a_sugestao_aperta_o_passo_na_barra_curta():
    """U 8" × 17,10 com 200 mm entre as mesas e 3 m: esbeltez de cada U até 3/4 da da barra."""
    t = tr.sugerir(se.secao(U8), A36, 315.0, 3.0, casos={"C": F(10.0)})
    assert t.passo < 0.6 and _conta(tr.verificar(t), "Esbeltez do perfil entre travessas").ok


def test_travessa_parafusada_so_com_protensao():
    with pytest.raises(LigacaoInvalida, match="protendido"):
        tr.verificar(_par(tr.PARAFUSADA, classe="ASTM A307"))


def test_mesa_estreita_nao_leva_a_solda():
    with pytest.raises(LigacaoInvalida, match="estreita demais"):
        _par(perfil='U 3" × 6,10')


# --- os esforços ----------------------------------------------------------------------------------------------------------
def _quadro(t: tr.Travessas, paineis: int, p: float) -> tuple[float, float, float]:
    """Dois perfis engastados embaixo, ligados pelas travessas dos dois planos, com `p` kN de lado no alto: (cortante, momento na ponta da travessa no eixo do perfil, momento no
    perfil) no painel do meio. Quadro plano elástico linear, com quatro barras de seis graus de liberdade por painel."""
    s, h0, a, e = t.perfil, t.h0, t.passo, 2e8
    n = paineis + 1
    nos = [(x, k * a) for x in (0.0, h0) for k in range(n)]
    ks, barras = np.zeros((6 * n, 6 * n)), []

    def barra(i: int, j: int, area: float, inercia: float) -> None:
        (x0, y0), (x1, y1) = nos[i], nos[j]
        c = math.hypot(x1 - x0, y1 - y0)
        q, w = (x1 - x0) / c, (y1 - y0) / c
        k = np.zeros((6, 6))
        k[np.ix_((0, 3), (0, 3))] = e * area / c * np.array([[1, -1], [-1, 1]])
        k[np.ix_((1, 2, 4, 5), (1, 2, 4, 5))] = e * inercia / c ** 3 * np.array(
            [[12, 6 * c, -12, 6 * c], [6 * c, 4 * c * c, -6 * c, 2 * c * c], [-12, -6 * c, 12, -6 * c], [6 * c, 2 * c * c, -6 * c, 4 * c * c]])
        g = np.zeros((6, 6))
        for b in (0, 3):
            g[b:b + 3, b:b + 3] = [[q, w, 0], [-w, q, 0], [0, 0, 1]]
        gl = [3 * i, 3 * i + 1, 3 * i + 2, 3 * j, 3 * j + 1, 3 * j + 2]
        ks[np.ix_(gl, gl)] += g.T @ k @ g
        barras.append((k @ g, gl))
    for lado in (0, n):
        for k in range(paineis):
            barra(lado + k, lado + k + 1, s.area, s.iy)
    for k in range(n):
        barra(k, n + k, 2 * t.altura * t.t / 1e6, 2 * t.t * t.altura ** 3 / 12e12)
    f = np.zeros(6 * n)
    f[3 * (n - 1)] = f[3 * (2 * n - 1)] = p / 2
    livres = [i for i in range(6 * n) if i // 3 not in (0, n)]
    u = np.zeros(6 * n)
    u[livres] = np.linalg.solve(ks[np.ix_(livres, livres)], f[livres])
    pontas = [k @ u[gl] for k, gl in barras]
    meio = paineis // 2
    return abs(pontas[2 * paineis + meio][1]) / 2, abs(pontas[2 * paineis + meio][2]) / 2, max(abs(pontas[meio][2]), abs(pontas[meio][5]))


def test_as_travessas_e_os_perfis_levam_o_que_o_quadro_da():
    """V = 20 kN em 5 painéis de 0,60 m, h0 = 221 mm: em cada chapa, 20·0,60/0,221/2 = 27,1 kN. No pé do painel do meio a barra leva 20·3·0,60 = 36 kN·m, e em cada perfil ficam
    20·0,60/4 = 3,0 do pórtico mais 36·54,9/5.409 = 0,37 do próprio perfil: 3,37 kN·m."""
    t = _par(casos={"V": F(0.0, 36.0, 20.0)})
    c = tr.esforcos(t)[2][0]
    assert (c.travessa, c.m_banzo) == pytest.approx((27.1, 3.366), rel=0.003)
    v, m, no_perfil = _quadro(t, 5, 20.0)
    assert c.travessa == pytest.approx(v, rel=0.03) and c.travessa * t.h0 / 2 == pytest.approx(m, rel=0.03)
    assert c.m_banzo == pytest.approx(no_perfil, rel=0.03)


def test_a_curvatura_inicial_e_a_segunda_ordem_a_mao():
    """N = 400 kN, L = 6 m, passo 0,60, chapas de 230 × 8. A = 21,68 cm² e Iy = 54,9 cm⁴ de um U. Ief = 0,5·22,11²·21,68 + 2·54,9 = 5.409 cm⁴ (a esbeltez da barra, 54, dá µ = 1);
    Ne = π²·20.000·5.409/600² = 29.660/10 → 2.966 kN; Ib = 0,8·23³/12 = 811 cm⁴; Sv = 24·20.000·54,9/(60²·(1 + 2·54,9·22,11/(2·811·60))) = 7.142 kN, e o teto é
    2π²·20.000·54,9/60² = 6.020 kN. Ncr = 1/(1/2.966 + 1/6.020) = 1.987 kN. M = 400·6/500/(1 − 400/1.987) = 6,01 kN·m; V = π·6,01/6 = 3,15 kN; no perfil, 200 +
    6,01·0,2211·21,68e-4/(2·5.409e-8) = 226,6 kN."""
    r = tr.verificar(_par())
    c = r.casos[0]
    assert (1e8 * r.ief, r.sv, r.ncr) == pytest.approx((5409, 6020, 1987), rel=2e-3)
    assert (c.m, c.v, c.banzo) == pytest.approx((6.01, 3.147, 226.6), rel=2e-3)


def test_acima_da_forca_critica_nao_atende():
    r = tr.verificar(_par(casos={"C": F(2500.0)}))
    assert r.casos[0].fora and not r.ok and _conta(r, "Perfil entre travessas, comprimido").sd == math.inf


def test_na_tracao_com_momento_o_perfil_mais_tracionado_se_confere():
    """N = −300 kN e M = 20 kN·m: 150 + 20/0,2211·(0,2211²·21,68/2/5.409e-4 …) ≈ 150 + 88,6 = 238,6 kN num perfil e 61,4 no outro, os dois à tração."""
    r = tr.verificar(_par(casos={"T": F(-300.0, 20.0)}))
    x = [x for _, _, x in r.verificacoes if x.titulo.startswith("Perfil entre travessas")]
    assert [y.titulo for y in x] == ["Perfil entre travessas, tracionado"]
    assert next(p.valor for p in x[0].passos if p.simbolo == "N no perfil") == pytest.approx(238.6, rel=2e-3)


# --- a chapa e a ligação --------------------------------------------------------------------------------------------------
def test_a_solda_contra_a_integracao_dos_cordoes():
    """V = 27,1 kN no meio da chapa: os três cordões (50, 230 e 50 mm) partidos em pedaços de 0,1 mm, com a força e o momento em torno do centro deles somados ponto a ponto."""
    t = _par(casos={"V": F(0.0, 0.0, 20.0)})
    v, a, h = tr.esforcos(t)[2][0].travessa, t.sobrepoe, t.altura
    y, x = np.arange(-h / 2 + 0.05, h / 2, 0.1), np.arange(0.05, a, 0.1)
    p = np.concatenate([np.column_stack([np.full(len(y), a), y]), *(np.column_stack([x, np.full(len(x), k * h / 2)]) for k in (1, -1))])
    centro = p.mean(axis=0)
    r = p - centro
    m = -v * (t.vao / 2 + centro[0])                          # a força para cima, do lado do vão, à esquerda do centro
    f = np.column_stack([-m * r[:, 1], m * r[:, 0]]) / ((r ** 2).sum() * 0.1) + np.array([0.0, v / (0.1 * len(p))])
    assert _conta(tr.verificar(t), "Solda de filete", "V").sd == pytest.approx(1000 * np.linalg.norm(f, axis=1).max(), rel=2e-3)


def test_a_solda_a_mao():
    """Filete de 5 mm com E70: 0,6·485·(5/√2)/1,35 = 762 N/mm, sem o ganho com o ângulo."""
    assert _conta(tr.verificar(_par()), "Solda de filete").rd == pytest.approx(762.1, rel=1e-3)


def test_os_parafusos_a_mao():
    """V = 20 kN: 27,1 kN em cada chapa. Dois parafusos a 30 mm da borda da mesa e a 160 mm um do outro: braço de 135,2/2 + 30 = 97,6 mm, M = 2.649 kN·mm. Em cada um,
    2.649/160 = 16,6 kN ao longo da chapa e 27,1/2 = 13,6 de través: 21,4 kN. Flexão na linha dos furos, com 12,7 + 1,5 + 2 = 16,2 mm: Z = 8·230²/4 − 2·16,2·8·80 = 85,1 cm³;
    85,1·400/1,35 = 25,2 kN·m."""
    t = _par(tr.PARAFUSADA, casos={"V": F(0.0, 0.0, 20.0)}, furos=((30.0, -80.0), (30.0, 80.0)), altura=230.0, d=12.7, sobrepoe=55.0)
    r = tr.verificar(t)
    assert _conta(r, "Cisalhamento no parafuso", "V").sd == pytest.approx(21.4, rel=3e-3)
    # em serviço, 0,7·21,4 = 15,0 kN contra 0,80·0,30·53 = 12,7 kN (FTb do A325 de 12,7 e superfície laminada, sem pintura): desliza
    assert (_conta(r, "Deslizamento em serviço", "V").sd, _conta(r, "Deslizamento em serviço", "V").rd) == pytest.approx((15.0, 12.72), rel=5e-3)
    x = _conta(r, "Flexão da travessa nos furos", "V")
    assert (x.sd, x.rd) == pytest.approx((2.649, 25.2), rel=3e-3)
    # bloco: 195 mm em pé e 25 deitados: Agv = 1.560, Anv = 1.560 − 1,5·16,2·8 = 1.366, Ant = (25 − 8,1)·8 = 135 mm²: (min(0,6·400·1.366; 0,6·250·1.560) + 400·135)/1,35 = 213 kN
    assert _conta(r, "Rasgamento em bloco da travessa", "V").rd == pytest.approx(213.4, rel=3e-3)


def test_a_chapa_a_mao():
    """Chapa de 230 × 8 em A36 com vão de 135 mm: λ = 135,2·√12/8 = 58,5; λp = 0,13·E·√(J·A)/Mpl com J = 230·8³/3 = 39.253 mm⁴ e A = 1.840 mm² (√ = 8.499 mm³) e
    Mpl = 105.800·250 = 26,45 kN·m: 8,4; λr = 2·E·√(J·A)/Mr, Mr = 70.533·250 = 17,63 kN·m: 193. MRd = (26,45 − 8,82·(58,5 − 8,4)/(193 − 8,4))/1,1 = 21,9 kN·m.
    Cortante: 0,6·250·1.840/1,1 = 251 kN."""
    r = tr.verificar(_par())
    assert _conta(r, "Flexão da travessa junto do perfil").rd == pytest.approx(21.87, rel=2e-3)
    assert _conta(r, "Cortante na travessa").rd == pytest.approx(250.9, rel=1e-3)


def test_a_travessa_fraca_reprova_e_a_barra_perde_forca_critica():
    """Chapas de 60 × 8 em vez de 230 × 8: Ib = 14,4 cm⁴, e Sv cai de 6.020 para 24·20.000·54,9/(3.600·(1 + 2·54,9·22,11/(2·14,4·60))) = 3.048 kN."""
    r = tr.verificar(_par(altura=60.0, casos={"V": F(100.0, 0.0, 40.0)}))
    assert r.sv == pytest.approx(3048, rel=3e-3)
    assert not _conta(r, "Flexão da travessa junto do perfil", "V").ok


def test_furos_descontam_as_duas_mesas_na_tracao():
    """Um furo de 12,7 + 3,5 = 16,2 mm em cada mesa de 9,5 mm: An = 2.168 − 2·16,2·9,5 = 1.860 mm²; 1.860·400/1,35 = 551 kN, acima de 2.168·250/1,1 = 493 kN: governa a bruta.
    Com dois por mesa, An = 1.552 e 460 kN."""
    um = _par(tr.PARAFUSADA, casos={"T": F(-100.0)}, d=12.7, furos=((30.0, -80.0), (30.0, 80.0)))
    dois = replace(um, furos=tuple((x, y) for x in (15.0, 37.0) for y in (-80.0, 80.0)))
    rd = [next(p.valor for p in _conta(tr.verificar(t), "Perfil entre travessas, tracionado", "T").passos if p.simbolo == "NRd") for t in (um, dois)]
    assert rd == pytest.approx([493.0, 460.0], rel=0.01)


# --- a chapa entre os dois perfis (1046) ----------------------------------------------------------------------------------
def test_a_chapa_espacadora_a_mao():
    """Duas L 3" × 5/16" (A = 11,48 cm², rmin = 1,50 cm) com chapa de 6,3 mm: Iy = 2·(62,9 + 11,48·2,512²) = 270,5 cm⁴ e ry = 3,43 cm. Em 3 m, com chapas soldadas a cada 0,75:
    87,4 na barra e 50,1 entre chapas, acima de 40; Ne = (π²·20.000·270,5/300²)·87,4²/(87,4² + (0,5·50,1)²) = 593·0,924 = 548 kN. N = 150 kN: V = π·150/500/(1 − 150/548) =
    1,298 kN, e cada chapa junta 1,298·(11,48·2,512)/270,5·75 = 10,4 kN. Com parafuso sem protensão, 87,4² + 50,1² no lugar: Ne = 446 kN e 11,35 kN."""
    s = se.secao('2L 3" × 5/16" (6,3 mm)')
    f, contas = tr.na_espacadora(s, A36, 3.0, 0.75, 150.0)
    assert f == pytest.approx(10.38, rel=3e-3) and all(c.ok for c in contas)
    assert tr.na_espacadora(s, A36, 3.0, 0.75, 150.0, parafuso=15.9, protendido=False)[0] == pytest.approx(11.35, rel=5e-3)


def test_a_chapa_espacadora_recusa_o_que_nao_e_dela():
    par = se.secao('2L 3" × 5/16" (6,3 mm)')
    for argumentos, texto in (((se.secao(U8), A36, 3.0, 0.75, 10.0), "costas"), ((par, A36, 3.0, 1.5, 10.0), "pelo menos duas"), ((par, A36, 3.0, 0.75, 5000.0), "flamba antes")):
        with pytest.raises(LigacaoInvalida, match=texto):
            tr.na_espacadora(*argumentos)


def test_a_chapa_espacadora_dos_dois_u():
    s = se.secao('2U 4" × 8,04 (6,3 mm)')
    menos, mais = (tr.na_espacadora(s, A36, 3.0, 0.6, n, parafuso=12.7)[0] for n in (50.0, 100.0))
    assert mais > 2 * menos                                 # a 2ª ordem cresce mais que a força
