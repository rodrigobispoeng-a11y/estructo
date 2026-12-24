"""D-2610: estribo da faixa maciça da nervurada unidirecional onde V > VRd1 (a tira ao lado do furo). Oráculos:

1. Faixas de cisalhamento do TQS V26.8 (FOR0003.FAT do modelo-padrão `python -m tools.obra_padrao_lajes_tqs --uni-furo`, Piso 1):
   Vk por metro de largura (tf/m), largura, começo e comprimento (cm). Das faixas maciças, o TQS só lista a tira de 7,5 cm
   da L5 (y = 696,25 cm), em dois trechos de 30 cm.
2. Estribo da tira à mão (NBR 6118, 19.4.2 → 17.4.2.2, modelo I): bw = 7,5 cm, h = 30 cm, d = 27,1 cm, C30, VSd = 14,92 kN:
   - Vc = 0,6·fctd·bw·d = 0,6·1448,3·0,075·0,271 = 17,66 kN > VSd: Asw/s calculado = 0, vale a mínima;
   - mínima 0,2·fctm/fywk·bw = 0,2·2,8966/600·7,5·100 = 0,724 cm²/m (17.4.1.1.1);
   - ø 5.0 de 1 ramo: 0,196/0,724 = 27 cm; smáx = 0,6·27,1 = 16,3 cm (18.3.3.2) → C/16;
   - perna 30 − 2·2,5 = 25 cm; aberto (D-2547): gancho 5, base 3 (a menor; 7,5 − 2·2,5 = 2,5), perna 25 e aba 15 → C = 48 cm;
   - trecho de 30 cm: 1º a 8 cm, teto((30 − 8)/16) + 1 = 3.
"""
import math

import pytest

from estructo.lajes import nervurada as nv
from estructo.lajes import processamento as pl
from tools.obra_padrao_lajes_tqs import projeto_lajes

FAT_TIRA = [(14.3142, 7.5, 680.0, 30.0), (13.7756, 7.5, 790.0, 30.0)]       # y = 696,25 cm


@pytest.fixture(scope="module")
def lajes():
    proj = projeto_lajes(uni_furo=True)
    ed = proj.edificios[0]
    return {lp.nome: lp for lp in pl.processar_pavimento(proj, ed, ed.pavimentos[1].id).lajes.values()}


@pytest.fixture(scope="module")
def tira(lajes):
    (n,) = [n for n in lajes["L5"].nervurada.faixas_macicas("x") if abs(n.coord - 6.9625) < 1e-3]
    return n


def test_so_a_tira_da_l5_pede_estribo_como_o_fat(lajes, tira):
    com = [n for lp in lajes.values() for d in ("x", "y") for n in lp.nervurada.faixas_macicas(d) if n.estribos]
    assert com == [tira]


def test_trechos_e_cortante_da_tira_como_o_fat(tira):
    assert len(tira.estribos) == len(FAT_TIRA)
    for e, (vk, b, x, comp) in zip(sorted(tira.estribos, key=lambda e: min(e.inicio, e.fim)), FAT_TIRA):
        a, f = sorted((e.inicio, e.fim))
        assert (a, f) == (pytest.approx(x / 100, abs=0.02), pytest.approx((x + comp) / 100, abs=0.02))
        assert e.vsd == pytest.approx(1.4 * vk * b / 100 * 9.80665, rel=0.02)


def test_estribo_da_tira_a_mao(tira):
    minima = 0.2 * 0.3 * 30 ** (2 / 3) / 600 * 7.5 * 100
    assert minima == pytest.approx(0.724, abs=1e-3)
    for e in tira.estribos:
        assert e.asw_calc == 0.0 and e.asw_min == pytest.approx(minima, rel=1e-3)
        assert (e.phi, e.ramos, e.linhas, e.s, e.quantidade) == (5.0, 1, 1, pytest.approx(0.16), 3)
        assert (e.altura_cm, e.comprimento_cm) == (25, 48)
        assert e.vc == pytest.approx(0.6 * 0.7 * 0.3 * 30 ** (2 / 3) / 1.4 * 1e3 * 0.075 * tira.d, rel=1e-3)
    assert tira.ok and not tira.avisos


def _faixa(b, n, v):
    """Faixa maciça de h = 30 cm e d = 27,1 cm com n barras em b, V constante de 6,8 a 8,2 m."""
    f = nv.NervuraDim("x", 7.0, b, 0.0, "", v, 0.271, 0.0, 0.0, nv.Arranjo(n, 8.0), faixa=b)
    f.vrd1 = v - 1.0
    nv.estribos_da_faixa(f, 0.30, [(6.8, v), (7.5, v), (8.2, v)], (6.6, 8.4), 0.025, 30.0)
    return f


def test_faixa_media_leva_estribo_fechado():
    """b = 30 cm, V = 60 kN ≤ 0,2·VRd2 = 82,8 kN: ramos a até d = 27,1 cm (18.3.3.2); 25 cm entre faces externas cabem em um
    estribo fechado. Mínima 0,2·2,8966/600·30·100 = 2,90 cm²/m; Vc = 70,6 kN > V. 2 ø 5: 0,393/2,90 = 13,6 → C/13."""
    (e,) = _faixa(0.30, 3, 60.0).estribos
    assert (e.ramos, e.linhas, e.largura_cm, e.s) == (2, 1, 25, pytest.approx(0.13)) and e.ok


def test_faixa_larga_leva_linhas_de_grampos():
    """b = 60 cm, 6 barras a cada 10,8 cm, V = 100 kN ≤ 0,2·VRd2 = 165,5 kN: 55 cm não cabem em 2 ramos a d = 27,1 cm. Mínima
    5,79 cm²/m; Vc = 141 kN > V. Com smáx = 16 cm cada linha de ø 5 dá 0,196/0,16 = 1,227 cm²/m: 5 linhas, uma por barra."""
    (e,) = _faixa(0.60, 6, 100.0).estribos
    assert (e.ramos, e.linhas, e.phi) == (1, 5, 5.0) and e.ok
    assert e.asw_adotada == pytest.approx(5 * math.pi * 0.25 ** 2 / e.s, rel=1e-3) and e.asw_adotada >= 5.79


def test_ultimo_estribo_nao_passa_do_fim_da_faixa():
    """Trecho de 0,70 m até o fim da faixa, C/16: teto((0,70 − 0,08)/0,16) + 1 = 5 peças, a última a 0,72 m, fora. Com 5 peças,
    0,70/4,5 = 15,6 → C/15: a última fica a 0,675 m. Com o fim da faixa a 0,80 m, nada muda."""
    def e():
        return nv.EstriboNervura("a", 1.0, 1.7, 10, 9, 90, 17, 388, 0, 0.7, 5.0, 1, 0.16)
    curta, folgada = e(), e()
    nv.caber_na_faixa(curta, 1.70)
    nv.caber_na_faixa(folgada, 1.80)
    assert (curta.quantidade, curta.s) == (5, pytest.approx(0.15))
    assert (folgada.quantidade, folgada.s) == (5, pytest.approx(0.16))


def test_espacamento_reduzido_abaixo_do_minimo_avisa():
    """b = 30 cm, 3 barras: C/13 no estribo fechado (caso acima). Trecho e faixa de 0,65 m por lado: teto((0,65 − 0,065)/0,13) + 1 = 6
    peças, a última a 0,715 m, fora; com 6, 0,65/5,5 = 11,8 → C/11. Abaixo do mínimo pedido de 13 cm: avisa."""
    f = nv.NervuraDim("x", 7.0, 0.30, 0.0, "", 60.0, 0.271, 0.0, 0.0, nv.Arranjo(3, 8.0), faixa=0.30)
    f.vrd1 = 59.0
    nv.estribos_da_faixa(f, 0.30, [(6.8, 60.0), (7.45, 60.0)], (6.8, 7.45), 0.025, 30.0, s_min=0.13)
    (e,) = f.estribos
    assert (e.quantidade, e.s) == (6, pytest.approx(0.11))
    assert any("abaixo de 13 cm" in a for a in f.avisos)


@pytest.mark.parametrize("fator", [1.8, 2.0, 2.5])
def test_carga_maior_nao_poe_estribo_no_furo_nem_na_cubeta(fator):
    """Cargas × fator: a faixa entre a nervura e o furo pede estribo em todo o comprimento; todas as peças ficam entre as pontas da
    barra (no furo, a 2,5 cm da face)."""
    proj = projeto_lajes(uni_furo=True)
    ed = proj.edificios[0]
    for laje in ed.pavimentos[1].lajes:
        for c in laje.cargas:
            c.valor *= fator
    lajes = pl.processar_pavimento(proj, ed, ed.pavimentos[1].id).lajes.values()
    vistas = 0
    for lp in lajes:
        for d in ("x", "y"):
            for n in (lp.nervurada.faixas_macicas(d) if lp.nervurada else ()):
                faces = lp.painel.faces(d)
                de, ate = (f if p is None else p for p, f in zip(n.pontas, faces))
                for e in n.estribos:
                    sg = 1 if e.lado == "a" else -1
                    ultima = e.inicio + sg * (e.quantidade - 0.5) * e.s
                    for u in (e.inicio + sg * e.s / 2, ultima):
                        assert de - 1e-6 <= u <= ate + 1e-6, (lp.nome, d, n.coord, e)
                    assert e.ok and e.s >= 0.05
                    vistas += 1
    assert vistas > 4


def test_v_acima_do_limite_no_meio_e_um_trecho_so():
    """V passa de VRd1 só perto do meio: um trecho, do cruzamento de um lado ao do outro (interpolação à mão)."""
    perfil = [(0.0, 0.0), (1.0, 10.0), (2.0, 20.0), (3.0, 10.0), (4.0, 0.0)]
    assert nv.trechos_acima(perfil, 15.0) == [(pytest.approx(1.5), pytest.approx(2.5), 20.0)]
    assert nv.trechos_acima(perfil, 25.0) == []


def test_planta_e_memoria_com_o_estribo_da_tira(lajes):
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.lajes import memoria as me
    texto = me.texto(me.memoria_laje(lajes["L5"]))
    assert "Faixa maciça em x, y = 6,96 m" in texto and "pede armadura transversal" not in texto
    proj = projeto_lajes(uni_furo=True)
    ed = proj.edificios[0]
    docs, avisos = ld.documentos(proj, ed, pavimentos={ed.pavimentos[1].id})
    assert not any("armadura transversal" in a for a in avisos)
    pos = next(d for d in docs if d.aplicacao.get("face") == ld.CISALHAMENTO)      # D-2615
    na_tira = [o.ferro for o in pos.objetos if o.ferro is not None and o.ferro.tipo == "estribo"
               and 6.925 < o.ferro.faixa[0][1] < 7.0]
    assert [f.faixa[3] for f in na_tira] == [3, 3]
    assert {f.comprimento_cm for f in na_tira} == {48}
    # nenhum estribo sai da região maciça (x 6,60 a 8,40)
    assert all(6.6 < q[0] < 8.4 for f in na_tira for q in f.faixa[:2])
    titulos = [o.anotacao.texto for o in pos.objetos if o.anotacao is not None]
    assert "ESTRIBOS DAS NERVURAS E DAS FAIXAS MACIÇAS" in titulos
    # os hexágonos (com linha de chamada) não tocam texto de outro ferro
    from estructo.desenho import ferro_desenho as fd
    mm = ld.E / 1000.0
    textos = [ld._caixa_do_texto(t, mm) for o in pos.objetos if o.ferro is not None and not any(o.ferro is f for f in na_tira)
              for t in fd.representacao(o.ferro, ld.E, formato=fd.FORMATO_LAJE).textos]
    r, meio = fd.raio_hexagono_mm() * mm, math.sqrt(3) / 2 * fd.raio_hexagono_mm() * mm
    for f in na_tira:
        x, topo = f.chamada
        assert not any(ld._caixas_se_tocam((x - r, topo - 2 * meio, x + r, topo), c) for c in textos)
        assert not any(ld._segmento_corta_caixa((x, topo - meio), fd.meio_da_faixa(f), c) for c in textos)


def test_leitor_do_fat():
    """Registro sintético no formato de `docs/inventario/TQS-LAJES-FAT.md`, com um vazio (−1) antes."""
    import struct

    from tools.bench.cisalhamento_lajes_tqs import ler_fat
    vazio = struct.pack("<6f", *[-1.0] * 6) + b"\xff" * 4
    dados = b"\0" * 20 + vazio + b"\0" * 10 + struct.pack("<6fi", 14.3142, 680.0, 696.25, 30.0, 7.5, 0.0, -1) + b"\0" * 40
    (f,) = ler_fat(dados)
    assert (f["x"], f["y"], f["comprimento"], f["largura"], f["angulo"]) == (680.0, 696.25, 30.0, 7.5, 0.0)
    assert f["vk"] == pytest.approx(14.3142, abs=1e-4)
