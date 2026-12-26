"""Títulos de lajes na planta de fôrmas (OBRA-3 R02 folha 023, Cobertura, 10/12/2026).

- L314 tem contorno em «U» (faixa de borda à esquerda, faixa no pé e o vão de 4,18 × 3,08 m no canto de baixo à
  direita): o centróide cai fora da laje, junto do P18, e o título saía sobre o pilar; a entrega 021 escreve o título
  no vão. O título vai para o ponto da laje mais longe das bordas (polo de inacessibilidade) quando o centróide cai
  fora dela ou colado na borda (a menos de `pl.FOLGA_MINIMA_TITULO_LAJE`).
- L306 é uma faixa de 46 cm ao longo da borda direita; o centróide cai sobre o P9 e o título (com o h= e o nível)
  ficava em cima do pilar e do título dele. Na plotagem o título escorrega ao longo da laje até o primeiro lugar sem
  pilar nem título de pilar, como a entrega (L306 entre o P8 e o P9).
"""
import math

import pytest

from estructo import planta as pl
from estructo.geometria import poligonos as pg
from estructo.modelo import Edificio, Pavimento
from estructo.modelo.elementos import Laje


def _u():
    # «U» deitado (m): faixa esquerda x 0..0,5 (y 0..10), pé y 0..0,8 (x 0..8) e o bloco x 4..8, y 0..3
    return [(0.0, 0.0), (8.0, 0.0), (8.0, 3.0), (4.0, 3.0), (4.0, 0.8), (0.5, 0.8), (0.5, 10.0), (0.0, 10.0)]


def test_centroide_fora_ou_na_borda_da_laje_vai_para_o_ponto_mais_longe_das_bordas():
    contorno = _u()
    # à mão: área = faixa 0,5·10 = 5 + pé 3,5·0,8 = 2,8 + bloco 4·3 = 12 → 19,8 m²;
    # x̄ = (5·0,25 + 2,8·2,25 + 12·6)/19,8 = 79,55/19,8 = 4,018; ȳ = (5·5 + 2,8·0,4 + 12·1,5)/19,8 = 44,12/19,8 = 2,228
    c = pg.centroide(contorno)
    assert c == pytest.approx((4.018, 2.228), abs=1e-3)
    # 1,8 cm da face x = 4 do bloco: colado na borda, o título sairia em cima da viga do canto de dentro
    assert min(pg.distancia_ponto_segmento(c, a, b) for a, b in zip(contorno, contorno[1:] + contorno[:1])) < 0.02
    p = pl.ponto_do_titulo_da_laje(contorno)
    # o maior círculo inscrito está no bloco 4 × 3: raio 1,5 (meia altura do bloco), centro em y = 1,5 e x de 5,5
    # (a face x = 4 só existe acima de y = 0,8: a 1,5 dela) a 6,5 (a 1,5 da face x = 8); a busca acha a menos de 3 cm
    assert pg.ponto_no_poligono(p, contorno) == pg.DENTRO
    assert 5.5 - 0.03 <= p[0] <= 6.5 + 0.03 and p[1] == pytest.approx(1.5, abs=0.03)


def test_laje_com_centroide_dentro_fica_no_centroide():
    q = [(0.0, 0.0), (5.0, 0.0), (5.0, 4.0), (0.0, 4.0)]
    assert pl.ponto_do_titulo_da_laje(q) == pytest.approx((2.5, 2.0))


def test_figura_da_laje_em_u_tem_o_titulo_dentro():
    pav = Pavimento("Cobertura", 17.2, 3.0, "Cobertura")
    pav.lajes.append(Laje("L314", contorno=_u(), espessura=0.16))
    Edificio("Q", "Residencial", pavimentos=[pav])
    f = next(f for f in pl._figuras_lajes(pav, "ativo") if f.tipo == "Laje")
    assert 5.47 <= f.posicao_rotulo[0] <= 6.53 and f.posicao_rotulo[1] == pytest.approx(1.5, abs=0.03)


def _faixa_com_pilar():
    # faixa de 0,46 m × 20 m (como a L306) e um pilar 19/40 encostado nela no meio da altura (como o P9)
    faixa = ((8.10, -10.0), (8.56, -10.0), (8.56, 10.0), (8.10, 10.0))
    laje = pl.Figura("L306", "Laje", "L306", (faixa,), titulo="L306", dimensao="h=16", nivel=17.2,
                     posicao_rotulo=(8.33, 0.0))
    pc = ((7.91, -0.20), (8.10, -0.20), (8.10, 0.20), (7.91, 0.20))
    pilar = pl.Figura("P9", "Pilar", "P9", (pc,), titulo="P9", dimensao="19/40", posicao_rotulo=(8.10, -0.20))
    return laje, pilar


def test_titulo_da_laje_sai_de_cima_do_pilar_ao_longo_da_laje():
    laje, pilar = _faixa_com_pilar()
    k = 50 / 1000.0
    assert pl._tocam(pl.caixa_titulo_laje(laje, laje.posicao_rotulo, k), pl._caixa_de(pilar.contornos))
    saida = {f.elemento_id: f for f in pl.afastar_titulos_de_lajes([laje, pilar], 50)}
    nova = saida["L306"]
    caixa = pl.caixa_titulo_laje(nova, nova.posicao_rotulo, k)
    assert not pl._tocam(caixa, pl._caixa_de(pilar.contornos))
    assert not pl._tocam(caixa, pl._caixa_titulo_pilar(pilar, pilar.posicao_rotulo, k))
    # escorrega só ao longo da faixa (x fica), dentro dela e o mínimo possível (menos de 30 mm de papel = 1,5 m)
    assert nova.posicao_rotulo[0] == pytest.approx(8.33)
    assert pg.ponto_no_poligono(nova.posicao_rotulo, laje.contornos[0]) == pg.DENTRO
    assert 0 < math.dist(nova.posicao_rotulo, laje.posicao_rotulo) < 1.5
    assert saida["P9"] is pilar


def test_titulo_de_laje_livre_e_movido_pelo_grip_nao_mudam():
    laje, pilar = _faixa_com_pilar()
    livre = pl.Figura("L1", "Laje", "L1", (((0, 0), (5, 0), (5, 4), (0, 4)),), titulo="L1", dimensao="h=16",
                      nivel=17.2, posicao_rotulo=(2.5, 2.0))
    from dataclasses import replace
    movida = replace(laje, titulo_movido=True)
    assert pl.afastar_titulos_de_lajes([livre, movida, pilar], 50) == [livre, movida, pilar]


def test_centroide_fora_da_laje():
    # «L» fino: faixa x 0..0,4 (y 0..6) e faixa y 0..0,4 (x 0..6); centróide (1,6; 1,6), fora das duas faixas
    contorno = [(0.0, 0.0), (6.0, 0.0), (6.0, 0.4), (0.4, 0.4), (0.4, 6.0), (0.0, 6.0)]
    assert pg.ponto_no_poligono(pg.centroide(contorno), contorno) == pg.FORA
    p = pl.ponto_do_titulo_da_laje(contorno)
    assert pg.ponto_no_poligono(p, contorno) == pg.DENTRO
    # o maior círculo inscrito fica no canto das duas faixas: centro (r; r), tangente às faces x = 0 e y = 0 e
    # passando pelo vértice de dentro (0,4; 0,4): √2·(0,4 − r) = r → r = 0,4·√2/(1 + √2) = 0,2343
    r = 0.4 * math.sqrt(2) / (1 + math.sqrt(2))
    assert min(pg.distancia_ponto_segmento(p, a, b)
               for a, b in zip(contorno, contorno[1:] + contorno[:1])) == pytest.approx(r, abs=0.005)


def _titulos_dentro(doc, contorno) -> int:
    """Quantos nomes de laje e «h=» o documento tem, todos com a caixa do texto inteira dentro do contorno."""
    from estructo.aplicacoes import laje_desenho as ld
    mm = doc.escala / 1000.0
    textos = [o.anotacao for o in doc.objetos if o.anotacao is not None and o.nivel == ld.N_NOME]
    for t in textos:
        assert all(pg.ponto_no_poligono(q, contorno) == pg.DENTRO for q in ld._caixa_texto(t, mm, False)), (doc.nome, t.texto)
    return len(textos)


@pytest.mark.parametrize("reentrancia", ["em cima", "de lado"])
def test_titulo_dentro_do_contorno_da_laje_em_u(reentrancia):
    """Pedido do Eng. Rodrigo (24/12/2026): na treliçada em U o nome e o «h=» saíam no vão da reentrância, fora da laje."""
    from estructo.aplicacoes import cabos_laje_desenho as cld
    from estructo.aplicacoes import laje_desenho as ld
    from test_trelicada_recortada_tr2 import _u_trelicada
    proj, ed, tipo, laje = _u_trelicada(3.0)
    if reentrancia == "de lado":                 # a mesma laje deitada (x ↔ y), com as vigotas em y
        for e in (*ed.pilares, *tipo.vigas, laje):
            for campo in ("pontos", "contorno"):
                if getattr(e, campo, None):
                    setattr(e, campo, [(y, x) for x, y in getattr(e, campo)])
            if hasattr(e, "x"):
                e.x, e.y = e.y, e.x
        laje.nervura.angulo = 90.0
    contorno = [tuple(p) for p in laje.contorno]
    docs, _avisos = ld.documentos(proj, ed)
    plantas = [d for d in docs if d.nome.endswith(("positiva", "negativa"))]
    assert len(plantas) == 2
    for doc in (*plantas, ld.documento_forma(ed, tipo), cld.documento(ed, tipo)):
        assert _titulos_dentro(doc, contorno) == 2, doc.nome
