"""Ferro realista no 3D (frente «Detalhe de armadura em 3D», 23/11/2026): estribo com ganchos de 135° e defasagem,
engarrafamento das barras alinhadas. Oráculos à mão no próprio teste."""
import math

import pytest

from estructo.colisao import barra3d as b3
from estructo.colisao import distancia as dist
from estructo.colisao import realista as rl


def _anel(b=0.20, h=0.50, phi=8.0):
    return b3.Barra3D("e", ((0.0, 0.0, 0.0), (0.0, b, 0.0), (0.0, b, h), (0.0, 0.0, h)), bitola=phi, uso="estribo",
                      fechada=True, papel="estribo")


def test_ponta_do_gancho_135():
    # NBR 6118:2023 9.4.6.1: ponta reta máx(5øt; 5 cm)
    assert rl.ponta_135(8.0) == pytest.approx(0.05)
    assert rl.ponta_135(12.5) == pytest.approx(0.0625)


def test_estribo_com_ganchos_comprimento_a_mao():
    """Oráculo: ø8 50A, pino 3ø = 24 mm (Tabela 9.2), r = 12 + 4 = 16 mm no eixo. O anel 20 × 50 (eixo) desenvolve
    1,40 − 4·(2r − πr/2). Com os ganchos no canto: os lados continuam terminando a r do canto, a dobra de 90° desse canto
    (πr/2) sai e entram duas de 135° (2·3πr/4) e as duas pontas de 5 cm; a defasagem d = 1,15·8 mm inclina o lado do
    canto 1 ao 2 (√(0,50² + d²) − 0,50)."""
    r = 0.016
    anel = 1.40 - 4 * (2 * r - math.pi * r / 2)
    assert b3.comprimento_desenvolvido(_anel()) == pytest.approx(anel, abs=1e-9)
    d = 1.15 * 0.008
    esperado = anel - math.pi * r / 2 + 2 * 3 * math.pi * r / 4 + 2 * 0.05 + (math.hypot(0.50, d) - 0.50)
    e = rl.estribo_com_ganchos(_anel())
    assert not e.fechada and e.id == "e"
    assert b3.comprimento_desenvolvido(e) == pytest.approx(esperado, abs=1e-9)


def test_ganchos_em_cima_e_para_dentro():
    # Manual de boas práticas cap. 7: ganchos em cima, sem alternar; as pontas entram no núcleo a 45°
    e = rl.estribo_com_ganchos(_anel())
    for ponta, vizinho in ((e.pontos[0], e.pontos[1]), (e.pontos[-1], e.pontos[-2])):
        assert ponta[2] < vizinho[2] and 0.0 < ponta[1] < 0.20          # dentro da seção, abaixo da dobra
        dz, dy = vizinho[2] - ponta[2], vizinho[1] - ponta[1]
        assert abs(dz) == pytest.approx(abs(dy), rel=1e-9)                # 45°
    assert min(p[2] for p in e.pontos) == pytest.approx(0.0)


def test_defasagem_separa_as_pontas_sem_sobreposicao():
    """As duas pontas são paralelas e ficam a 2r uma da outra no plano (tangentes à mesma dobra) e a um diâmetro
    envolvente fora do plano: as cápsulas nominais do trecho do gancho não se cruzam com o lado que fecha."""
    e = rl.estribo_com_ganchos(_anel())
    d = 1.15 * 0.008
    assert e.pontos[-1][0] - e.pontos[0][0] == pytest.approx(d)
    caps = b3.capsulas(e, envolvente=False)
    curva = b3.curva(e)
    n = len(curva)
    inicio = [c for c in caps if c.trecho <= 1]                           # 1ª ponta e a sua dobra
    fecho = [c for c in caps if c.trecho >= n - 4]                        # último lado, dobra e 2ª ponta
    for a in inicio:
        for f in fecho:
            assert dist.segmentos(a.a, a.b, f.a, f.b)[0] >= a.raio + f.raio - 1e-9


def test_estribo_de_torcao_com_lado_sobreposto():
    """«C = normal + b» (exemplo do escritório). À mão: o lado de chegada passa a fazer a dobra de 90° no canto 0
    (+πr/2) e corre o lado de cima inteiro menos r de cada ponta (+0,20 − 2r) até o gancho no canto seguinte."""
    normal = b3.comprimento_desenvolvido(rl.estribo_com_ganchos(_anel()))
    torcao = b3.comprimento_desenvolvido(rl.estribo_com_ganchos(_anel(), voltas_extra=1))
    r = 0.016
    assert torcao - normal == pytest.approx(0.20 + r * (math.pi / 2 - 2), abs=1e-9)


def test_realista_so_mexe_em_estribo_fechado():
    longa = b3.Barra3D("l", ((0, 0, 0), (1, 0, 0)), bitola=10)
    saida = rl.realista([_anel(), longa])
    assert not saida[0].fechada and saida[1] is longa


def test_engarrafamento_a_menor_desvia_1_para_6():
    """ø16 de 0 a 3 m e ø10 de 2 a 5 m no mesmo eixo: a ø10 corre encostada (desvio (18,4 + 11,5)/2 = 14,95 mm) de 2 a
    3 m e volta ao eixo em 6 × 14,95 = 89,7 mm."""
    a = b3.Barra3D("a", ((0, 0, 0), (3, 0, 0)), bitola=16)
    b = b3.Barra3D("b", ((2, 0, 0), (5, 0, 0)), bitola=10)
    (na, nb), contatos = rl.engarrafar([a, b], (0, 1, 0))
    assert na is a
    desvio = (1.15 * 16 + 1.15 * 10) / 2000.0
    ys = [p[1] for p in nb.pontos]
    assert ys[0] == pytest.approx(desvio) and ys[-1] == pytest.approx(0.0)
    volta = next(p for p in nb.pontos if abs(p[1]) < 1e-12)
    assert volta[0] - 3.0 == pytest.approx(6 * desvio)
    assert contatos == {frozenset(("a", "b"))}
    # as nominais não se interpenetram no trecho comum
    for ca in b3.capsulas(na, envolvente=False):
        for cb in b3.capsulas(nb, envolvente=False):
            assert dist.segmentos(ca.a, ca.b, cb.a, cb.b)[0] >= ca.raio + cb.raio - 1e-9


def test_engarrafamento_bitolas_iguais_desvia_a_que_comeca_depois():
    a = b3.Barra3D("a", ((0, 0, 0), (3, 0, 0)), bitola=12.5)
    b = b3.Barra3D("b", ((2, 0, 0), (5, 0, 0)), bitola=12.5)
    (na, nb), _ = rl.engarrafar([b, a], (0, 1, 0))
    assert nb is a and na is not b


def test_sem_engarrafar_barras_paralelas_afastadas():
    a = b3.Barra3D("a", ((0, 0, 0), (3, 0, 0)), bitola=16)
    b = b3.Barra3D("b", ((2, 0.05, 0), (5, 0.05, 0)), bitola=10)
    saida, contatos = rl.engarrafar([a, b], (0, 1, 0))
    assert saida == [a, b] and not contatos


def test_alavanca_no_3d_com_estribos_realistas():
    """Sapata, alavanca e muro: a colocação do documento sai com os estribos abertos nos ganchos (135° + defasagem para o
    meio da distribuição). Com o 1º e o último estribo fora da dobra do gancho do topo (D-550, opção A do Eng. Rodrigo:
    antes a 7 cm, a ponta do gancho de 135° entrava na dobra da barra de canto ø16, de x = 5,8 a 10,6 cm; agora a
    11,5 cm), o estribo realista não cria conflito novo em relação ao anel; os da D-383 continuam."""
    from estructo.aplicacoes import alavanca_desenho as ad
    from estructo.colisao import colocacao as co
    from estructo.colisao import ocorrencias as oc
    from tests.test_colisao_alavanca import _caso
    d, d2 = _caso()
    c = co.do_documento(ad.novo(d, d2))
    est = sorted((b for b in c.barras if b.papel == "estribo" and b.uso == "estribo" and b.id.startswith("N5#")),
                 key=lambda b: b.pontos[2][0])
    assert est and not any(b.fechada for b in est)
    # a defasagem vai para dentro da viga nas duas pontas
    assert est[0].pontos[-1][0] > est[0].pontos[0][0] and est[-1].pontos[-1][0] < est[-1].pontos[0][0]
    anel, _h, _c = co.barras_alavanca(d, d2)

    def graves(barras):
        return {(o.classe, o.ids) for o in oc.verificar(barras, c.hospedeiros, c.contatos) if o.severidade != "leve"}
    novos = graves(c.barras) - graves(anel)
    assert novos == set()
    assert est[0].pontos[2][0] == pytest.approx(0.115)


def test_defasagem_local_so_no_fim_do_lado_que_fecha():
    """D-551 (pilar e bloco): o estribo fica no plano até 3r + 6d antes do vértice do gancho do fim; aí sobe d em rampa
    1:6 e segue a d do plano. À mão, ø8 50A (r = 16 mm), d = 1,15 · 8 = 9,2 mm: comprimento = o do estribo com ganchos
    no plano + o inclinado da rampa (√(36d² + d²) − 6d) + as duas dobras de θ = atan(1/6) com raio r (rθ − 2r·tg(θ/2)
    cada)."""
    r, d = 0.016, 1.15 * 0.008
    anel = 1.40 - 4 * (2 * r - math.pi * r / 2)
    th = math.atan(1.0 / 6.0)
    esperado = (anel - math.pi * r / 2 + 2 * 3 * math.pi * r / 4 + 2 * 0.05 + (math.hypot(6 * d, d) - 6 * d)
                + 2 * (r * th - 2 * r * math.tan(th / 2)))
    e = rl.estribo_com_ganchos(_anel(), local=True)
    assert b3.comprimento_desenvolvido(e) == pytest.approx(esperado, abs=1e-9)
    # canto dos ganchos (0; 0,20; 0,50), o lado que chega vem de (0; 0,20; 0): no plano até z = 0,50 + √2r − 3r − 6d
    v2 = 0.50 + math.sqrt(2) * r
    no_plano = [p for p in e.pontos if abs(p[0]) < 1e-12]
    fora = [p for p in e.pontos if abs(p[0] - d) < 1e-12]
    assert len(no_plano) + len(fora) == len(e.pontos)
    assert any(p[1] == pytest.approx(0.20) and p[2] == pytest.approx(v2 - 3 * r - 6 * d) for p in no_plano)
    assert any(p[1] == pytest.approx(0.20) and p[2] == pytest.approx(v2 - 3 * r) for p in fora)
    assert len(fora) == 3                                                 # fim da rampa, vértice e ponta do gancho


def test_gancho_abraca_a_barra_que_encosta_na_de_canto():
    """D-551 opção A (Eng. Rodrigo, 23/11/2026): a barra ø16 que encosta na de canto ao longo do lado de cima faz o
    gancho do fim virar 90° no canto e 45° depois dela; a ponta entra depois das duas.

    À mão, estribo ø8 (r = 16 mm), canto dos ganchos (y, z) = (0,20; 0,50), lado que sai para −y, lado que chega +z.
    Barra de canto ø16 no centro da dobra (0,184; 0,484); a que encosta nela, tangente ao lado de cima, (0,168; 0,488):
    a = 0,032, c = 0,012, u = a − c = 0,020. A ponta do gancho sem abraço passaria em u = √2·r = 0,022627, a
    |0,020 − 0,022627|/√2 = 1,9 mm do eixo dela (< (8 + 16)/2 = 12 mm): abraço = u = 0,020 (r = 16 ≥ 12), e o vértice
    dos 45° em y = 0,20 − 0,022627 − 0,020 = 0,157373. O outro gancho não muda."""
    barras = [b3.Barra3D(i, ((-0.5, y, z), (0.5, y, z)), bitola=16.0, uso="longitudinal", papel="longitudinal")
              for i, (y, z) in (("c", (0.184, 0.484)), ("x", (0.168, 0.488)))]
    ini, fim = rl._abraco(_anel(), 2, barras)
    assert ini == 0.0 and fim == pytest.approx(0.020, abs=2e-5)
    e = rl.estribo_com_ganchos(_anel(), canto=2, local=True, abraco_fim=fim)
    w2 = e.pontos[-2]
    assert (w2[1], w2[2]) == pytest.approx((0.157373, 0.50), abs=5e-5)
    # 90° no canto (o vértice do canto está na cadeia) e 45° em w2: a ponta paralela à bissetriz (−y, −z)
    assert (e.pontos[-3][1], e.pontos[-3][2]) == pytest.approx((0.20, 0.50))
    t = e.pontos[-1]
    assert (w2[1] - t[1]) == pytest.approx(w2[2] - t[2]) and w2[1] > t[1]
    from estructo.colisao import ocorrencias as oc
    assert [o for o in oc.interpenetracoes([e] + barras) if "e" in o.ids] == []
    sem = rl.estribo_com_ganchos(_anel(), canto=2, local=True)
    assert [o for o in oc.interpenetracoes([sem] + barras) if "e" in o.ids] != []     # sem o abraço, cruza
