"""TK.4: as armaduras do edifício como grupos de barras do Tekla. Oráculo: filas postas à mão e a contagem das barras do edifício-exemplo."""
import math
from collections import Counter
from pathlib import Path

import pytest

from estructo.bim.exportar_ifc import BarraIFC
from estructo.modelo import arquivo
from estructo.tekla.armaduras import armaduras_do_edificio, armaduras_para_tekla, nas_pecas_do_envio, quantas
from estructo.tekla.casar import casar
from estructo.tekla.enviar import edificio_para_tekla
from estructo.tekla.simular import leitura

EXEMPLO = Path(__file__).parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"
VIGA = {"pecas": [{"id": "v:pav:1:1", "classe": "Viga", "nome": "V1", "tipo": "Viga", "perfil": "500*200", "material": "C30", "altura": [0, 0, 1],
                   "inicio": [0, 0, 2750], "fim": [4000, 0, 2750]},
                  {"id": "v:pav:1:2", "classe": "Viga", "nome": "V1", "tipo": "Viga", "perfil": "500*200", "material": "C30", "altura": [0, 0, 1],
                   "inicio": [4300, 0, 2750], "fim": [8000, 0, 2750]}],
        "malha": dict.fromkeys(("x", "y", "z", "rotulo_x", "rotulo_y", "rotulo_z"), "")}


def _estribo(x, passo=0.0):
    """Estribo de 14 × 44 cm em x, com a ponta que fecha uma bitola ao lado, como no 3D."""
    q = ((-0.07, 2.53), (0.07, 2.53), (0.07, 2.97), (-0.07, 2.97), (-0.07, 2.55))
    return tuple((x + (passo if k == 4 else 0.0), y, z) for k, (y, z) in enumerate(q))


def _barra(posicao, bitola, pontos, uso="longitudinal", **mais):
    return BarraIFC("v", "pav", posicao, bitola, tuple(pontos), uso=uso, **mais)


def test_estribos_viram_um_grupo_por_trecho_de_viga():
    xs = [0.05, 0.15, 0.25, 0.45, 4.35, 4.55]
    barras = [_barra("N1", 5.0, _estribo(x, 0.005), "estribo", aco="60A") for x in reversed(xs)]
    r, avisos = armaduras_para_tekla(barras, VIGA)
    assert avisos == [] and [a["id"] for a in sorted(r, key=lambda a: a["id"])] == ["v:pav:1:1", "v:pav:1:2"]
    (g,), (h,) = (next(a["barras"] for a in r if a["id"] == i) for i in ("v:pav:1:1", "v:pav:1:2"))
    assert (g["nome"], g["bitola"], g["aco"], g["raio"]) == ("N1", "5", "CA-60", 7.5)          # pino de 3 bitolas
    assert g["pontos"] == [[50.0, y * 1000, z] for y, z in ((-0.07, 2530.0), (0.07, 2530.0), (0.07, 2970.0), (-0.07, 2970.0), (-0.07, 2550.0))]
    assert (g["direcao"], g["espacos"], h["espacos"]) == ([1.0, 0.0, 0.0], [100.0, 100.0, 200.0], [200.0])


def test_barras_retas_lado_a_lado_e_a_que_fica_so():
    camada = [_barra("N2", 12.5, ((0.03, y, 2.54), (3.97, y, 2.54))) for y in (-0.06, 0.0, 0.06)]
    emenda = _barra("N2", 12.5, ((0.33, 0.0, 2.54), (4.27, 0.0, 2.54)))         # a mesma forma, andando ao longo dela: não é grupo
    (a,), _ = armaduras_para_tekla([*camada, emenda], VIGA)
    assert sorted(len(g["espacos"]) + 1 for g in a["barras"]) == [1, 3] and quantas([a]) == 4
    grupo = max(a["barras"], key=lambda g: len(g["espacos"]))
    assert grupo["espacos"] == [60.0, 60.0] and abs(grupo["direcao"][1]) == 1.0 and grupo["raio"] == 31.25


def test_catalogo_do_tekla_da_o_nome_da_bitola():
    catalogo = {"barras": [{"aco": "CA50", "bitola": "12.50"}, {"aco": "A500HW", "bitola": "10"}, {"aco": "CA60", "bitola": "5.0"}]}
    reta = ((0.03, 0.0, 2.54), (3.97, 0.0, 2.54))
    (a,), avisos = armaduras_para_tekla([_barra("N1", 12.5, reta), _barra("N2", 10.0, reta)], VIGA, catalogo)
    assert [(g["aco"], g["bitola"]) for g in a["barras"]] == [("CA50", "12.50")]
    assert avisos == ["O catálogo de barras do Tekla não tem: CA-50 Ø10. Essas barras não foram."]


def test_desvio_da_espera_do_pilar_fica():
    """A barra do pilar com o pé dobrado e o desvio de 13 mm para a emenda: só o estribo é posto no plano."""
    pontos = ((0.6, 0.12, 2.0), (0.5, 0.05, 2.0), (0.5, 0.05, 2.9), (0.49, 0.04, 2.98), (0.49, 0.04, 3.5))
    (a,), _ = armaduras_para_tekla([_barra("N1", 12.5, pontos)], VIGA)
    assert a["barras"][0]["pontos"] == [pytest.approx([1000 * c for c in q]) for q in pontos]


def test_cordoalha_e_barra_sem_peca_ficam_com_aviso():
    reta = ((0.03, 0.0, 2.54), (3.97, 0.0, 2.54))
    longe = tuple((x, y + 9.0, z) for x, y, z in reta)
    r, avisos = armaduras_para_tekla([_barra("C1", 12.7, reta, "cordoalha"), _barra("N1", 10.0, longe)], VIGA)
    assert r == [] and len(avisos) == 2


def test_edificio_exemplo_inteiro():
    e = arquivo.abrir(EXEMPLO).edificios[0]
    barras, _ = armaduras_do_edificio(e)
    envio = edificio_para_tekla(e)
    r, avisos = armaduras_para_tekla(barras, envio)
    assert avisos == [] and quantas(r) == len(barras) and sum(len(a["barras"]) for a in r) < len(barras) / 5
    donos = {p["id"]: p["id"].split(":")[0] for p in envio["pecas"]}
    assert Counter(donos[a["id"]] for a in r for g in a["barras"] for _ in range(len(g["espacos"]) + 1)) == Counter(b.elemento_id for b in barras)
    # cada barra desfeita do grupo está no lugar de uma do detalhamento: o primeiro ponto, a menos da bitola do estribo que vai plano
    primeiros = {(b.posicao, b.uso == "estribo", tuple(round(1000 * c) for c in b.pontos[0])) for b in barras}
    for a in r[::5]:
        for g in a["barras"]:
            s = 0.0
            for d in (0.0, *g["espacos"]):
                s += d
                p = [c + s * u for c, u in zip(g["pontos"][0], g["direcao"] or (0, 0, 0))]
                assert any(n == g["nome"] and math.dist(p, q) <= 1.5 * g["diametro"] * estribo + 1 for n, estribo, q in primeiros)


def test_peca_feita_no_tekla_recebe_as_armaduras_e_a_mudada_la_nao():
    e = arquivo.abrir(EXEMPLO).edificios[0]
    envio = edificio_para_tekla(e)
    lido = leitura(envio)
    for k, p in enumerate(lido["pecas"]):
        p["guid"] = f"g{k}"
    pilares = [p for p in lido["pecas"] if p["tipo"] == "Pilar"]
    la, mudada = pilares[0], pilares[1]
    la.update(id="", tipo="", base=None)                                         # feita no Tekla, no mesmo lugar
    mudada["perfil"] = "777*200"
    ids = [p["id"] for p in envio["pecas"] if p["tipo"] == "Pilar"][:3]
    dados = casar(envio, envio, lido)
    vao, avisos = nas_pecas_do_envio([{"id": i, "nome": f"P{k}", "barras": []} for k, i in enumerate(ids)], dados)
    assert [(a["id"], a.get("guid")) for a in vao] == [(ids[0], la["guid"]), (ids[2], None)] and "P1 não foram" in avisos[0]


def test_a_marca_muda_com_a_armadura():
    reta = ((0.03, 0.0, 2.54), (3.97, 0.0, 2.54))
    a, b, c = (armaduras_para_tekla([_barra("N1", phi, reta)], VIGA)[0][0]["marca"] for phi in (10.0, 10.0, 12.5))
    assert a == b != c


@pytest.mark.parametrize("inclinada", (False, True))
def test_estribo_plano_na_barra_inclinada(inclinada):
    """O estribo de uma escada: a fila anda pela inclinação do plano dele."""
    c, s = (0.8, 0.6) if inclinada else (1.0, 0.0)
    barras = [_barra("N1", 5.0, [(x * c - (z - 2.75) * s, y, x * s + (z - 2.75) * c + 2.75) for x, y, z in _estribo(x0)], "estribo") for x0 in (0.1, 0.2, 0.3)]
    (a,), _ = armaduras_para_tekla(barras, VIGA)
    (g,) = a["barras"]
    assert g["espacos"] == pytest.approx([100.0, 100.0], abs=0.02) and g["direcao"] == pytest.approx([c, 0.0, s], abs=1e-4)


def test_barra_lisa_da_alca():
    """PRE.23d: a alça é A36; não pode virar CA-36 nem pegar a CA-50 da mesma bitola."""
    from estructo.tekla.armaduras import _Aco
    assert _Aco(None).nome("A36", 20.0) == ("A36", "20")
    catalogo = _Aco({"barras": [{"aco": "CA-50", "bitola": "20.0"}, {"aco": "A36", "bitola": "16"}]})
    assert catalogo.nome("A36", 16.0) == ("A36", "16")
    assert catalogo.nome("A36", 20.0) is None and catalogo.faltam == {"A36 Ø20"}
