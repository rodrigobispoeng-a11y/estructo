"""C.12.3a: arquivo de isopletas (formato, leitura estrita), consulta ponto → V0 e UF do ponto.

Oráculos independentes: cálculo manual passo a passo nos comentários de cada teste.

Arquivo SINTÉTICO `tests/dados/isopletas_sintetico.geojson`: linhas e valores inventados sobre
uma área fictícia no oceano (lon 10 a 11, lat −1 a 1); nada vem do mapa da NBR 6123.
  A30: lon = 10,0 (lat −1 a 1), V0 = 30 m/s
  B35: lon = 10,2 (lat −1 a 1), V0 = 35 m/s
  C40: lon = 10,4 (lat −1 a 1) e um anel fechado (quadrado lon 10,6 a 10,8, lat −0,1 a 0,1), V0 = 40

Constante do cálculo manual: 1° de arco de círculo máximo = π/180 · 6371,0088 km = 111,1951 km.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from estructo.cargas.isopletas import (
    DUVIDA, REGRA_INTERPOLACAO, IsopletasInvalidas, ler_isopletas, ler_isopletas_bytes,
)
from estructo.geografia import (
    CAMINHO_CONTORNO_PADRAO, ContornoInvalido, ProjecaoLocal, carregar_contorno_ufs, contorno_padrao,
    distancia_ponto_polilinha, intersecao_raio_segmento, ponto_em_poligono, uf_do_ponto,
)

DADOS = Path(__file__).parent / "dados"
SINTETICO = DADOS / "isopletas_sintetico.geojson"
KM_POR_GRAU = math.pi / 180 * 6371.0088   # 111,1951 km


def _base(**extra) -> dict:
    d = json.loads(SINTETICO.read_text(encoding="utf-8"))
    d.update(extra)
    return d


def _bytes(d) -> bytes:
    return json.dumps(d).encode("utf-8")


def _problemas(dados: bytes) -> list[str]:
    with pytest.raises(IsopletasInvalidas) as e:
        ler_isopletas_bytes(dados, "teste.geojson")
    return [p.caminho for p in e.value.problemas]


# --- leitura ---------------------------------------------------------------------------------

def test_leitura_do_arquivo_sintetico():
    m = ler_isopletas(SINTETICO)
    assert m.arquivo == "isopletas_sintetico.geojson"
    assert m.norma == "NBR 6123:1988"
    assert m.digitalizado_por == "Testes automáticos do Estructo"
    assert m.data == "2026-11-05"
    assert m.valores == (30.0, 35.0, 40.0)
    assert [i.nome for i in m.isopletas] == ["A30", "B35", "C40"]
    assert len(m.isopletas[2].partes) == 2
    # O ponto repetido não existe; os 3 pontos de A30 ficam (o do meio é colinear, mas distinto).
    assert len(m.isopletas[0].partes[0]) == 3
    assert m.limites == (10.0, -1.0, 10.8, 1.0)
    assert m.avisos == ()


@pytest.mark.parametrize("campo", ["norma", "fonte", "digitalizado_por", "data"])
def test_metadado_obrigatorio_ausente(campo):
    d = _base()
    del d[campo]
    assert campo in _problemas(_bytes(d))


def test_norma_e_data_validas():
    assert _problemas(_bytes(_base(norma="NBR 6123"))) == ["norma"]
    assert _problemas(_bytes(_base(data="05/11/2026"))) == ["data"]
    assert _problemas(_bytes(_base(data="2026-02-30"))) == ["data"]
    m = ler_isopletas_bytes(_bytes(_base(norma="NBR 6123:2023")), "x.geojson")
    assert m.norma == "NBR 6123:2023"


def test_erros_com_caminho_do_campo_e_todos_listados():
    d = _base()
    d["features"][0]["properties"]["v0"] = "30"                       # texto
    d["features"][1]["properties"]["v0"] = -5                         # negativo
    d["features"][2]["geometry"]["coordinates"][1][2] = [10.8]        # coordenada incompleta
    d["features"].append({"type": "Feature", "properties": {"v0": 45},
                          "geometry": {"type": "Polygon", "coordinates": []}})
    d["features"].append({"type": "Feature", "properties": {"v0": True},
                          "geometry": {"type": "LineString", "coordinates": [[200.0, 0.0], [10, 0]]}})
    assert _problemas(_bytes(d)) == [
        "features[0].properties.v0",
        "features[1].properties.v0",
        "features[2].geometry.coordinates[1][2]",
        "features[3].geometry.type",
        "features[4].properties.v0",
        "features[4].geometry.coordinates[0]",
    ]


@pytest.mark.parametrize("conteudo, trecho", [
    (b"\xff\xfe{", "UTF-8"),
    (b"{\"type\": ", "JSON inválido na linha 1"),
    (b"{\"a\": 1, \"a\": 2}", "chave repetida"),
    (b"{\"v\": NaN}", "JSON inválido"),
    (b"[" * 100000 + b"]" * 100000, "JSON inválido"),
    (b"[1, 2]", "FeatureCollection"),
    (b"{\"v\": 1" + b"9" * 5000 + b"}", "JSON inválido"),
])
def test_conteudo_ilegivel_nunca_da_excecao_crua(conteudo, trecho):
    with pytest.raises(IsopletasInvalidas) as e:
        ler_isopletas_bytes(conteudo, "ruim.geojson")
    assert trecho in str(e.value)


def test_linha_curta_crs_e_lista_vazia():
    d = _base(crs={"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::31983"}})
    d["features"][1]["geometry"]["coordinates"] = [[10.2, 0.0], [10.2, 0.0]]   # 2 pontos iguais
    assert _problemas(_bytes(d)) == ["crs", "features[1].geometry.coordinates"]
    assert _problemas(_bytes(_base(features=[]))) == ["features"]
    ok = _base(crs={"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}})
    assert ler_isopletas_bytes(_bytes(ok)).valores == (30.0, 35.0, 40.0)


def test_avisos_fora_da_faixa_e_um_so_valor():
    d = _base()
    d["features"] = [d["features"][0]]
    d["features"][0]["properties"]["v0"] = 55
    m = ler_isopletas_bytes(_bytes(d))
    assert [a.caminho for a in m.avisos] == ["features[0].properties.v0", "features"]


def test_arquivo_ausente_e_grande_demais(tmp_path, monkeypatch):
    with pytest.raises(IsopletasInvalidas) as e:
        ler_isopletas(tmp_path / "nao_existe.geojson")
    assert "não foi possível abrir" in str(e.value)
    import estructo.cargas.isopletas as mod
    monkeypatch.setattr(mod, "TAMANHO_MAX_BYTES", 100)
    with pytest.raises(IsopletasInvalidas) as e:
        ler_isopletas(SINTETICO)
    assert "limite" in str(e.value)


# --- consulta --------------------------------------------------------------------------------

def test_entre_isopletas_adota_o_maior_valor():
    # Ponto (10,05; 0). Cálculo manual (lat 0: cos φ0 = 1):
    #   distância a A30 = 0,05° · 111,1951 = 5,560 km (mais próxima, ponto mais próximo (10,0; 0),
    #   interno à linha); raio para leste (oposto a A30) cruza B35 em lon 10,2;
    #   distância a B35 = 0,15° · 111,1951 = 16,679 km. Cercam o ponto: 30 e 35 → V0 = máx = 35.
    m = ler_isopletas(SINTETICO)
    r = m.consultar(10.05, 0.0)
    assert r.v0 == 35.0
    assert [(c.v0, c.papel) for c in r.candidatas] == [(30.0, "mais próxima"), (35.0, "do outro lado")]
    assert r.candidatas[0].distancia_km == pytest.approx(0.05 * KM_POR_GRAU, rel=1e-9)
    assert r.candidatas[1].distancia_km == pytest.approx(0.15 * KM_POR_GRAU, rel=1e-9)
    # C40 mais próxima: lon 10,4 → 0,35° = 38,918 km.
    assert r.distancias_por_valor[40.0] == pytest.approx(0.35 * KM_POR_GRAU, rel=1e-9)
    assert r.origem == ("isopletas 30 e 35 m/s do arquivo isopletas_sintetico.geojson (NBR 6123:1988) "
                        f"(lon 10,05, lat 0), maior valor adotado — hipótese conservadora {DUVIDA}")


def test_entre_isopletas_mais_proxima_e_a_de_maior_valor():
    # Ponto (10,33; 0,5): C40 a 0,07° de longitude, B35 a 0,13° (ambas escaladas por cos 0,5°).
    # Mais próxima C40; raio para oeste cruza B35. V0 = máx(40, 35) = 40.
    m = ler_isopletas(SINTETICO)
    r = m.consultar(10.33, 0.5)
    assert r.v0 == 40.0
    assert [c.v0 for c in r.candidatas] == [40.0, 35.0]
    k = KM_POR_GRAU * math.cos(math.radians(0.5))
    assert r.candidatas[0].distancia_km == pytest.approx(0.07 * k, rel=1e-6)
    assert "isopletas 35 e 40 m/s" in r.origem


def test_interpolacao_linear_alternativa():
    # (10,05; 0): V0 = 30 + (35 − 30) · 5,560 / (5,560 + 16,679) = 30 + 5 · 0,25 = 31,25 m/s.
    # (10,33; 0,5): V0 = 40 + (35 − 40) · 0,07 / (0,07 + 0,13) = 40 − 5 · 0,35 = 38,25 m/s.
    m = ler_isopletas(SINTETICO)
    r = m.consultar(10.05, 0.0, regra=REGRA_INTERPOLACAO)
    assert r.v0 == pytest.approx(31.25, rel=1e-9)
    assert "NÃO conservadora" in r.origem
    assert m.consultar(10.33, 0.5, regra=REGRA_INTERPOLACAO).v0 == pytest.approx(38.25, rel=1e-6)
    # A regra padrão continua a conservadora.
    assert m.consultar(10.05, 0.0).regra == "maior"
    with pytest.raises(ValueError):
        m.consultar(10.05, 0.0, regra="media")


def test_sobre_a_linha():
    # (10,2; 0,3) está sobre B35 (distância 0) → V0 = 35.
    r = ler_isopletas(SINTETICO).consultar(10.2, 0.3)
    assert r.v0 == 35.0
    assert [(c.v0, c.papel) for c in r.candidatas] == [(35.0, "sobre a linha")]
    assert r.origem.startswith("isopleta 35 m/s do arquivo isopletas_sintetico.geojson (NBR 6123:1988)")
    assert DUVIDA in r.origem


def test_dentro_de_anel_fechado_mesmo_valor_dos_dois_lados():
    # MUDANÇA DE CRITÉRIO para o lado conservador (revisão do C.12.3a), ainda NÃO aprovada pelo
    # Eng. Rodrigo (DUVIDAS D-16). Antes: V0 = valor do anel. Agora: sem valor, porque dentro de
    # uma região cercada por isopletas de mesmo valor pode haver máximo local acima da linha.
    # (10,7; 0,05): mais próxima é o lado de cima do anel C40 (lat 0,1; 0,05° = 5,560 km); o raio
    # para o sul cruza o lado de baixo do mesmo anel (lat −0,1). Dos dois lados 40 → V0 = None.
    m = ler_isopletas(SINTETICO)
    for regra in ("maior", REGRA_INTERPOLACAO):
        r = m.consultar(10.7, 0.05, regra=regra)
        assert r.v0 is None and r.origem == ""
        assert "região entre isopletas de mesmo valor 40 m/s" in r.motivo
        assert DUVIDA in r.motivo
        assert [(c.v0, c.papel) for c in r.candidatas] == [(40.0, "mais próxima"), (40.0, "do outro lado")]
        assert r.candidatas[0].distancia_km == pytest.approx(0.05 * KM_POR_GRAU, rel=1e-9)
        assert r.candidatas[1].distancia_km == pytest.approx(0.05 * KM_POR_GRAU, rel=1e-9)


def test_faixa_entre_duas_linhas_distintas_de_mesmo_valor():
    # Arquivo derivado do sintético: B35 trocada por 30. Ponto (10,05; 0): mais próxima A30
    # (lon 10,0), raio para leste cruza a linha de lon 10,2, agora também 30 → mesmo valor dos
    # dois lados, valor interno desconhecido → V0 = None (D-16, hipótese conservadora).
    d = _base()
    d["features"][1]["properties"]["v0"] = 30
    r = ler_isopletas_bytes(_bytes(d), "x.geojson").consultar(10.05, 0.0)
    assert r.v0 is None
    assert "mesmo valor 30 m/s" in r.motivo
    assert [c.indice for c in r.candidatas] == [0, 1]


def test_inteiro_gigante_nao_da_excecao_crua():
    # Inteiro JSON com 401 dígitos não cabe em float (OverflowError em float()/math.isfinite).
    d = _base()
    d["features"][0]["properties"]["v0"] = 10 ** 400
    d["features"][1]["geometry"]["coordinates"][0] = [10 ** 400, 0]
    assert _problemas(_bytes(d)) == ["features[0].properties.v0", "features[1].geometry.coordinates[0]"]
    # Consulta com coordenada gigante: sem valor, sem exceção.
    assert ler_isopletas(SINTETICO).consultar(10 ** 400, 0).v0 is None


def test_fora_da_cobertura():
    m = ler_isopletas(SINTETICO)
    # (9,5; 0): mais próxima A30 (0,5°), raio para oeste não cruza nada → além da isopleta extrema.
    r = m.consultar(9.5, 0.0)
    assert r.v0 is None and r.origem == ""
    assert "isopleta extrema 30 m/s" in r.motivo
    assert [c.v0 for c in r.candidatas] == [30.0]
    # (10,05; 1,5): o ponto mais próximo de A30 é a extremidade (10,0; 1,0) → além do fim das linhas.
    r = m.consultar(10.05, 1.5)
    assert r.v0 is None
    assert "extremidade" in r.motivo
    # Coordenada inválida.
    assert m.consultar(float("nan"), 0.0).v0 is None


# --- geometria (oráculos manuais) ------------------------------------------------------------

def test_projecao_local_e_distancias():
    # Em lat 60°, 1° de longitude = 111,1951 · cos 60° = 55,5976 km; 1° de latitude = 111,1951 km.
    proj = ProjecaoLocal(0.0, 60.0)
    x, y = proj(1.0, 60.0)
    assert x == pytest.approx(KM_POR_GRAU * 0.5, rel=1e-12) and y == pytest.approx(0.0, abs=1e-12)
    assert proj(0.0, 61.0)[1] == pytest.approx(KM_POR_GRAU, rel=1e-12)
    # Ponto (0; 0) à polilinha (−1; 1)–(1; 1)–(1; 3): mais próximo (0; 1), d = 1, interno.
    d, q, extremo = distancia_ponto_polilinha((0.0, 0.0), ((-1.0, 1.0), (1.0, 1.0), (1.0, 3.0)))
    assert (d, q, extremo) == (1.0, (0.0, 1.0), False)
    # Ponto (3; 4) à polilinha (0; 0)–(0; −1): extremidade (0; 0), d = 5 (triângulo 3-4-5).
    assert distancia_ponto_polilinha((3.0, 4.0), ((0.0, 0.0), (0.0, -1.0))) == (5.0, (0.0, 0.0), True)
    # Raio de (0; 0) na direção (1; 1) cruza o segmento (2; 0)–(0; 2) em (1; 1): s = 1.
    assert intersecao_raio_segmento((0, 0), (1, 1), (2, 0), (0, 2)) == pytest.approx(1.0)
    assert intersecao_raio_segmento((0, 0), (-1, -1), (2, 0), (0, 2)) is None


def test_ponto_em_poligono_com_buraco():
    externo = ((0, 0), (4, 0), (4, 4), (0, 4), (0, 0))
    buraco = ((1, 1), (3, 1), (3, 3), (1, 3), (1, 1))
    assert ponto_em_poligono(0.5, 0.5, (externo, buraco))
    assert not ponto_em_poligono(2, 2, (externo, buraco))
    assert not ponto_em_poligono(5, 2, (externo, buraco))


# --- contorno das UFs (Natural Earth) --------------------------------------------------------

def test_contorno_distribuido_pequeno_com_origem_e_licenca():
    assert CAMINHO_CONTORNO_PADRAO.stat().st_size < 300 * 1024
    c = contorno_padrao()
    assert len(c.ufs) == 27
    assert "Natural Earth" in c.origem and "publico" in c.licenca.lower()
    # Extremos do Brasil continental: oeste nascente do rio Moa (AC) ≈ −73,99°; leste Ponta do
    # Seixas (PB) ≈ −34,79°; sul arroio Chuí (RS) ≈ −33,75°; norte monte Caburaí (RR) ≈ 5,27°.
    # A base 1:50 milhões do Natural Earth não traz as ilhas oceânicas (Fernando de Noronha,
    # Trindade): o limite leste é o do continente.
    x0, y0, x1, y1 = c.limites
    assert -74.5 < x0 < -73.5 and -35.0 < x1 < -34.6 and -34.0 < y0 < -33.5 and 5.0 < y1 < 5.5


@pytest.mark.parametrize("lon, lat, uf", [
    (-47.8825, -15.7942, "DF"),   # Brasília
    (-51.1628, -23.3045, "PR"),   # Londrina
    (-60.0217, -3.1190, "AM"),    # Manaus
    (-46.6333, -23.5505, "SP"),   # São Paulo
    (-51.2300, -30.0331, "RS"),   # Porto Alegre
    (-43.9378, -19.9208, "MG"),   # Belo Horizonte
    (-35.9760, -8.2830, "PE"),    # Caruaru
    (-49.2648, -16.6869, "GO"),   # Goiânia
])
def test_uf_de_cidades_conhecidas(lon, lat, uf):
    assert uf_do_ponto(lon, lat) == uf


@pytest.mark.parametrize("lon, lat", [(-30.0, -20.0), (-58.38, -34.60), (10.0, 0.0), (float("nan"), 0.0)])
def test_fora_do_brasil(lon, lat):
    assert uf_do_ponto(lon, lat) is None


def test_contorno_invalido(tmp_path):
    p = tmp_path / "ruim.geojson"
    p.write_text('{"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {},'
                 ' "geometry": {"type": "Polygon", "coordinates": []}}]}', encoding="utf-8")
    with pytest.raises(ContornoInvalido, match=r"features\[0\]\.properties\.uf"):
        carregar_contorno_ufs(p)
    p.write_bytes(b"\x00\x01")
    with pytest.raises(ContornoInvalido):
        carregar_contorno_ufs(p)
    with pytest.raises(ContornoInvalido):
        carregar_contorno_ufs(tmp_path / "nao_existe.geojson")
    # Inteiro JSON gigante (10**400) numa coordenada: OverflowError tratado, caminho do campo.
    anel = "[[" + "1" + "0" * 400 + ", 0], [1, 0], [1, 1], [0, 0]]"
    p.write_text('{"type": "FeatureCollection", "features": [{"type": "Feature", "properties": '
                 '{"uf": "XX"}, "geometry": {"type": "Polygon", "coordinates": [' + anel + ']}}]}',
                 encoding="utf-8")
    with pytest.raises(ContornoInvalido, match=r"features\[0\]\.geometry\.coordinates\[0\]\[0\]\[0\]"):
        carregar_contorno_ufs(p)
