"""Fôrma do Ático da OBRA-3 R02 (10/12/2026): título de viga curta entre pilares e laje pequena com desnível."""
from estructo import planta as pl


def _ret(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _viga(x0, x1, largura=0.19):
    # viga horizontal de x0 a x1, face de cima em y = 0; o título começa em x0, sobre a face de cima
    return pl.Figura("v", "Viga", "V403", (_ret(x0, -largura, x1, 0.0),), titulo="V403", dimensao="19/50",
                     posicao_rotulo=(x0, 0.0), ancora_rotulo="inicio")


def _pilar(x0, x1):
    return pl.Figura("p", "Pilar", "P12", (_ret(x0, -0.30, x1, 0.0),), titulo="P12")


def test_titulo_que_cabe_no_trecho_livre_e_a_largura_da_viga():
    cabe, largura = pl.rotulo_da_viga_cabe(_viga(0.0, 3.0), [], 0.2, 1.0)
    assert cabe
    assert abs(largura - 0.19) < 1e-9          # a outra face, 19 cm abaixo do ponto do título


def test_titulo_que_passa_por_cima_do_pilar_nao_cabe():
    # V403 do Ático: 1,23 m livres e o título de 1,6 m chega ao P12
    viga, pilar = _viga(0.0, 1.53), _pilar(1.23, 1.53)
    assert not pl.rotulo_da_viga_cabe(viga, [pilar], 0.0, 1.6)[0]
    assert pl.rotulo_da_viga_cabe(viga, [pilar], 0.0, 1.1)[0]


def test_titulo_maior_que_a_viga_nao_cabe():
    assert not pl.rotulo_da_viga_cabe(_viga(0.0, 1.0), [], 0.0, 1.5)[0]


def test_pilar_fora_da_faixa_da_viga_nao_atrapalha():
    longe = pl.Figura("p", "Pilar", "P1", (_ret(0.5, -2.0, 0.8, -1.7),))
    assert pl.rotulo_da_viga_cabe(_viga(0.0, 3.0), [longe], 0.0, 2.0)[0]


def test_marca_de_nivel_que_sai_da_laje_pequena():
    # L401 de 1,64 m: a marca 0,5 m abaixo do título sai da laje; 0,2 m abaixo cabe
    laje = _ret(0.0, 0.0, 1.2, 1.6)
    assert pl.cabe_abaixo_na_laje(laje, (0.6, 0.6), 0.2)
    assert not pl.cabe_abaixo_na_laje(laje, (0.6, 0.1), 0.2)


def test_hachura_branca_do_pilar_que_nasce_sobre_o_cinza():
    """Eng. Rodrigo, 10/12/2026: pilar que nasce sobre pilar que morre ou viga com desnível leva hachura sólida
    branca (cor verdadeira), que tapa o cinza no CAD e no PDF."""
    from estructo.desenho import planta_dxf as pd
    t = pd.Traco("Pilar", pd.PARTE_FUNDO_NASCE, "hachura", (_ret(0.0, 0.0, 0.19, 0.30),), padrao="SOLID")
    dxf, _rel = pd.gravar([t], unidade="cm", escala=50.0)
    h = [e for e in dxf.modelspace() if e.dxftype() == "HATCH"]
    assert len(h) == 1 and h[0].dxf.solid_fill == 1 and h[0].rgb == (255, 255, 255)


def test_folha_de_vigas_no_menor_formato_que_couber(monkeypatch):
    """Vigas do Ático e do Hall em A2 como a entrega (030 e 019): a folha nova vai ao menor formato, até o mínimo
    dos critérios, onde a montagem ainda põe tudo numa folha."""
    from types import SimpleNamespace
    from estructo.desenho import arvore_detalhes as ad
    from estructo.desenho import gerar_folhas as gf
    from estructo.modelo.pranchas import CriteriosPranchas
    cabe = {"A1": True, "A2": True, "A3": False}
    folha = SimpleNamespace(id="f", formato="A1")

    def puxar(_e, _fid, _ids, _c):
        return SimpleNamespace(novas=[] if cabe[folha.formato] else ["outra"], nao_couberam=[], formato=folha.formato)
    monkeypatch.setattr(ad, "puxar_com_continuacao", puxar)
    c = CriteriosPranchas()
    c.formato_minimo_vigas = "A3"
    p = gf._no_menor_formato(None, folha, [], puxar(None, "f", [], c), "Armação de vigas", c)
    assert folha.formato == "A2" and p.formato == "A2"
    folha.formato = "A1"
    c.menor_formato_vigas = False
    assert gf._no_menor_formato(None, folha, [], puxar(None, "f", [], c), "Armação de vigas", c).formato == "A1"


def test_niveis_do_corte_vermelhos_com_tracejado_e_triangulo_cheio():
    """Cortes 033/034 × entrega 031/032 (10/12/2026): linha do nível vermelha até a vertical, tracejado preto até a
    marca, triângulo vermelho cheio; vertical vermelha com o traço a 45° em cada nível."""
    from estructo.desenho import cortes_edificio as ce
    assert ce.CAMADAS["CORTE-NIVEL"][0] == 1 and ce.CAMADAS["CORTE-NIVEL-TRACO"][0] == 7
    from estructo.desenho import saida_folha as sf
    assert sf.COR_COTA_PLANTA_PDF == "#A50000"


def test_planta_de_lajes_so_na_regiao_da_laje_pequena():
    """Cartão de 10/12/2026 (032 do Ático): a laje pequena diante da estrutura recorta a planta em volta dela."""
    from types import SimpleNamespace as N
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import documento as dd
    from estructo.desenho.detalhes_tipicos import Primitiva
    laje = N(contorno=_ret(0.0, 0.0, 1.6, 1.6))
    pav = N(lajes=[laje], vigas=[N(pontos=[(0.0, 0.0), (10.0, 0.0)]), N(pontos=[(0.0, 8.0), (10.0, 8.0)])],
            aberturas=[])
    j = ld.janela_das_lajes(pav)
    assert j == (-0.6, -0.6, 2.2, 2.2)
    assert ld.janela_das_lajes(N(lajes=[N(contorno=_ret(0.0, 0.0, 10.0, 8.0))], vigas=pav.vigas, aberturas=[])) is None
    objetos = [dd.ObjetoDesenho(nivel=1, primitiva=Primitiva("Linha", [(0.0, 0.0), (10.0, 0.0)])),
               dd.ObjetoDesenho(nivel=1, primitiva=Primitiva("Linha", [(5.0, 5.0), (9.0, 5.0)]))]
    rotulos = [{"origem": (0.5, 0.1)}, {"origem": (8.0, 0.1)}]
    ld._recortar(objetos, rotulos, j)
    assert len(objetos) == 1 and objetos[0].primitiva.pontos == [(0.0, 0.0), (2.2, 0.0)]
    assert rotulos == [{"origem": (0.5, 0.1)}]
