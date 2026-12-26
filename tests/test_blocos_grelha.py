"""Q.3c: R3, grelha sobre molas (`fundacoes.blocos.grelha`).

Oráculos: cálculo à mão em cada teste. Viga contínua sobre três molas (compatibilidade de deslocamentos, Euler-
Bernoulli), limite rígido = Nokkentved, estática do bloco (soma de forças e de momentos) e bloco determinado depois de
desligar a estaca tracionada.
"""
import pytest

from estructo.fundacoes.blocos import grelha as gr
from estructo.fundacoes.blocos import reacoes as rc
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo

K = 2.0e5          # kN/m
E_RIGIDO = 1.0e12  # kN/m²: bloco muito mais rígido que as estacas


def _bloco(estacas, contorno, h=0.80, pilar=(0.0, 0.0, 0.30, 0.30), k=K, **kw):
    x, y, b, hp = pilar
    return Bloco("B", tuple(contorno), h, tuple(Estaca(f"E{i}", ex, ey, 0.40, rigidez_axial=k, **kw)
                                               for i, (ex, ey) in enumerate(estacas, 1)),
                 (PilarNoBloco("P1", x, y, retangulo(b, hp)),), embutimento=0.05)


def _carga(pp=False, **esf):
    return Carregamento("C", {"P1": Esforcos(**esf)}, com_peso_proprio=pp)


def _r(res):
    return [e.normal for e in res.estacas]


LINHA = [(-1.2, 0.0), (0.0, 0.0), (1.2, 0.0)]
FAIXA = [(-1.6, -0.3), (1.6, -0.3), (1.6, 0.3), (-1.6, 0.3)]
QUATRO = [(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)]
QUADRADO = [(-0.95, -0.95), (0.95, -0.95), (0.95, 0.95), (-0.95, 0.95)]


def test_viga_sobre_tres_molas():
    """Faixa 0,60 × 0,80 sobre 3 estacas a 1,20 m, P = 1000 kN sobre a do meio. Tirando a mola central e pondo a carga
    líquida 2R no meio do vão 2a: flecha relativa 2R·(2a)³/(48·EI) = R·a³/(3·EI). Compatibilidade:
    (P − 2R)/k = R/k + R·a³/(3·EI) → R = P/(3 + k·a³/(3·EI)).
    E = 24 150 MPa (Ecs do C25, granito: αi = 0,8 + 0,2·25/80 = 0,8625; Eci = 5600·√25 = 28 000; 8.2.8);
    I = 0,6·0,8³/12 = 0,0256 m⁴; EI = 618 240 kN·m²; k·a³/(3·EI) = 2·10⁵·1,728/1 854 720 = 0,186335;
    R = 1000/3,186335 = 313,840 kN; meio = 1000 − 2·313,840 = 372,320 kN."""
    b = _bloco(LINHA, FAIXA)
    r = gr.grelha_sobre_molas(b, _carga(N=1000.0))
    assert _r(r) == pytest.approx([313.840, 372.320, 313.840], abs=2e-3)
    assert r.nao_absorvido_momento == pytest.approx((0.0, 0.0, 0.0), abs=1e-6)
    # o módulo padrão é o Ecs do fck do bloco (mesmo resultado que passar 24 150 MPa)
    r2 = gr.calcular(b, _carga(N=1000.0), modulo=2.415e7).reacoes
    assert _r(r2) == pytest.approx(_r(r), rel=1e-12)
    # a malha (passo) não muda a viga de Euler-Bernoulli com carga nodal, enquanto nenhum nó novo cai dentro do
    # pilar; com passo 0,10 os nós a ±0,10 ficam na seção (±0,15): o trecho rígido sob o pilar enrijece a viga e a
    # estaca do meio recebe menos
    assert _r(gr.calcular(b, _carga(N=1000.0), passo=0.2).reacoes) == pytest.approx(_r(r), rel=1e-9)
    assert _r(gr.calcular(b, _carga(N=1000.0), passo=0.1).reacoes)[1] < _r(r)[1]


def test_momento_em_torno_da_linha_das_estacas_nao_e_absorvido():
    """Estacas alinhadas em x: Mx = 30 kN·m inteiro vai ao travamento (D-210); as reações são as do N."""
    r = gr.grelha_sobre_molas(_bloco(LINHA, FAIXA), _carga(N=1000.0, Mx=30.0))
    assert r.nao_absorvido_momento == pytest.approx((30.0, 0.0, 0.0), abs=1e-6)
    assert _r(r) == pytest.approx([313.840, 372.320, 313.840], abs=2e-3)
    assert any("D-210" in a for a in r.avisos)


def test_limite_rigido_e_nokkentved_com_forca_horizontal():
    """4 estacas a ±0,60, N = 1000, My = 120, Vx = 50 no topo (h = 0,80, cabeças a 0,05): My nas cabeças =
    120 + 0,75·50 = 157,5 kN·m; Nokkentved: 1000/4 ± 157,5/(4·0,6) = 250 ± 65,625 → 315,625 (+x) e 184,375 (−x).
    Vx = 50 kN não é absorvida pela grelha."""
    b = _bloco(QUATRO, QUADRADO)
    r = gr.calcular(b, _carga(N=1000.0, My=120.0, Vx=50.0), modulo=E_RIGIDO).reacoes
    assert _r(r) == pytest.approx([184.375, 315.625, 315.625, 184.375], rel=1e-5)
    assert r.nao_absorvido_forca == pytest.approx((50.0, 0.0, 0.0))
    assert _r(r) == pytest.approx(_r(rc.nokkentved(b, _carga(N=1000.0, My=120.0, Vx=50.0))), rel=1e-5)


def test_peso_proprio_com_contorno_assimetrico():
    """Contorno de x = −0,95 a 1,55 (2,50 × 1,90), h = 0,80: W = 25·2,5·1,9·0,8 = 95 kN no centroide x = 0,30.
    Limite rígido: (1000 + 95)/4 = 273,75 ± 95·0,30/(4·0,6) = ± 11,875 → 285,625 (+x) e 261,875 (−x).
    Confere o momento de transporte de cada célula ao seu nó."""
    cont = [(-0.95, -0.95), (1.55, -0.95), (1.55, 0.95), (-0.95, 0.95)]
    r = gr.calcular(_bloco(QUATRO, cont), _carga(pp=True, N=1000.0), modulo=E_RIGIDO).reacoes
    assert _r(r) == pytest.approx([261.875, 285.625, 285.625, 261.875], rel=1e-5)


def test_equilibrio_bloco_flexivel_de_tres_estacas_com_peso_proprio():
    """Bloco triangular, pilar fora do centro, peso próprio: ΣR = N + W e Σx·R = M_Oy, Σy·R = −M_Ox (estática;
    W = γ·A·h com a área do triângulo)."""
    est = [(-0.6, -0.35), (0.6, -0.35), (0.0, 0.69)]
    cont = [(-1.15, -0.70), (1.15, -0.70), (0.0, 1.30)]
    b = _bloco(est, cont, pilar=(0.1, 0.0, 0.25, 0.40))
    c = _carga(pp=True, N=900.0, Mx=40.0, My=-25.0)
    r = gr.grelha_sobre_molas(b, c)
    area = 0.5 * 2.30 * 2.00
    W = 25.0 * area * 0.80
    assert sum(_r(r)) == pytest.approx(900.0 + W, rel=1e-9)
    O = r.origem
    assert sum(e.normal * (x - O[0]) for e, (x, _y) in zip(r.estacas, est)) == pytest.approx(r.momento[1], abs=1e-6)
    assert sum(e.normal * (y - O[1]) for e, (_x, y) in zip(r.estacas, est)) == pytest.approx(-r.momento[0], abs=1e-6)


def test_cinco_estacas_com_a_do_centro_sob_o_pilar():
    """Pilar 0,80 × 0,80 sobre a estaca central: os nós da grelha dentro da seção seguem o pilar (corpo rígido).
    N = 2000: ΣR = 2000 e as quatro dos cantos iguais (simetria)."""
    est = QUATRO + [(0.0, 0.0)]
    b = _bloco(est, QUADRADO, pilar=(0.0, 0.0, 0.80, 0.80))
    r = gr.calcular(b, _carga(N=2000.0))
    assert sum(_r(r.reacoes)) == pytest.approx(2000.0, rel=1e-9)
    assert _r(r.reacoes)[:4] == pytest.approx([_r(r.reacoes)[0]] * 4, rel=1e-9)
    assert _r(r.reacoes)[4] > _r(r.reacoes)[0]          # a do centro, mais carregada com o bloco flexível


def test_estaca_sem_tracao():
    """3 estacas em linha, P = 300 kN e My = 300 kN·m sobre a do meio. Rígido: 100 − 300·1,2/2,88 = −25 kN na de
    −x (tração). Sem ela, o bloco fica isostático: R3 = 300/1,2 = 250 e R2 = 300 − 250 = 50 kN."""
    b = _bloco(LINHA, FAIXA)
    c = _carga(N=300.0, My=300.0)
    assert _r(gr.grelha_sobre_molas(b, c))[0] < 0
    r = gr.grelha_sobre_molas(b, c, sem_tracao={"E1", "E2", "E3"})
    assert _r(r) == pytest.approx([0.0, 50.0, 250.0], abs=1e-6)
    assert "sem tração" in r.metodo and any("E1" in a for a in r.avisos)


def test_fora_do_dominio_e_rigidez_que_falta():
    with pytest.raises(rc.ForaDoDominio, match="inclinada"):
        gr.grelha_sobre_molas(_bloco(QUATRO, QUADRADO, inclinacao=10.0), _carga(N=100.0))
    with pytest.raises(rc.ForaDoDominio, match="uma estaca"):
        gr.grelha_sobre_molas(_bloco([(0.0, 0.0)], QUADRADO), _carga(N=100.0))
    with pytest.raises(rc.ForaDoDominio, match="alinhadas"):
        gr.grelha_sobre_molas(_bloco([(-0.5, -0.5), (0.5, 0.5)], QUADRADO), _carga(N=100.0))
    with pytest.raises(ValueError, match="rigidez axial"):
        gr.grelha_sobre_molas(_bloco(QUATRO, QUADRADO, k=None), _carga(N=100.0))


def test_criterio_escolhe_a_grelha():
    from dataclasses import replace

    from estructo.fundacoes.blocos.criterios import parametros
    crit = replace(parametros(), metodo_reacoes="Grelha sobre molas (R3)")
    assert crit.reacoes() is gr.grelha_sobre_molas
    b = _bloco(LINHA, FAIXA)
    c = _carga(N=300.0, My=300.0)
    r = replace(crit, estacas_sem_tracao=True).reacoes()(b, c)
    assert _r(r) == pytest.approx([0.0, 50.0, 250.0], abs=1e-6)
