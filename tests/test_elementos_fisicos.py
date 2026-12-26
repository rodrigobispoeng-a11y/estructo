"""H.1: elementos físicos com ID e revisão (contrato PhysicalElement, PLANEJAMENTO 8.1 e 8.2).

Oráculos independentes, calculados à mão e anotados em cada teste:
- áreas por decomposição em retângulos (não pela fórmula do laço usada no código);
- extensão vertical do pilar pela soma das alturas das plantas;
- relações conferidas pela leitura direta da regra (mesma planta, tipo certo, ID existente).
"""
import pytest

from estructo.geometria import poligonos as pg
from estructo.modelo import ERRO, Edificio, Obra, Pavimento, Projeto, adicionar_edificio, duplicar_edificio, validar
from estructo.modelo import arquivo_provisorio as arq
from estructo.modelo import elementos as el

# Laje em L: retângulo 6 × 4 mais retângulo 3 × 2 em cima à esquerda.
L = [(0.0, 0.0), (6.0, 0.0), (6.0, 4.0), (3.0, 4.0), (3.0, 6.0), (0.0, 6.0)]


def _quadrado(x, y, lado=1.0):
    return [(x, y), (x + lado, y), (x + lado, y + lado), (x, y + lado)]


# --- geometria ---------------------------------------------------------------------------------
def test_area_da_laje_em_l_pela_decomposicao():
    # oráculo: 6·4 + 3·2 = 24 + 6 = 30 m²
    assert pg.area(L) == pytest.approx(30.0)
    assert pg.area_assinada(L) == pytest.approx(30.0)              # anti-horário: positiva
    assert pg.area_assinada(list(reversed(L))) == pytest.approx(-30.0)


def test_poligono_simples_e_defeitos():
    assert pg.problemas_poligono(L) == []
    assert pg.problemas_poligono([(0, 0), (2, 2), (2, 0), (0, 2)])    # gravata: lados se cruzam
    assert pg.problemas_poligono([(0, 0), (1, 0)])                     # 2 vértices
    assert pg.problemas_poligono([(0, 0), (1, 0), (2, 0)])            # colinear: lados sobrepostos / área nula
    assert pg.problemas_poligono([(0, 0), (1, 0), (1, 1), (1, 0.0000001), (0, 1)])   # vértice repetido
    # lado que volta sobre o vizinho: (0,0)→(4,0)→(2,0)→(2,3)
    assert pg.problemas_poligono([(0, 0), (4, 0), (2, 0), (2, 3)])


def test_ponto_no_poligono_em_l():
    assert pg.ponto_no_poligono((1.0, 5.0), L) == pg.DENTRO       # braço do L
    assert pg.ponto_no_poligono((4.5, 5.0), L) == pg.FORA         # no recorte do L
    assert pg.ponto_no_poligono((6.0, 2.0), L) == pg.BORDA


def test_polilinha_da_viga():
    # oráculo: 3 + 4 = 7 m
    assert pg.comprimento([(0, 0), (3, 0), (3, 4)]) == pytest.approx(7.0)
    assert pg.problemas_polilinha([(0, 0), (3, 0), (3, 4)]) == []
    assert pg.problemas_polilinha([(0, 0)])
    assert pg.problemas_polilinha([(0, 0), (0, 0), (3, 0)])      # trecho nulo
    assert pg.problemas_polilinha([(0, 0), (4, 0), (2, 0)])      # volta sobre si


# --- edifício de teste --------------------------------------------------------------------------
def _edificio():
    e = Edificio("Torre", "Residencial", pavimentos=[
        Pavimento("Fundação", -1.5, 1.5, "Fundação"), Pavimento("Térreo", 0.0, 3.0, "Térreo"),
        Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8), Pavimento("Cobertura", 26.04, 3.0, "Cobertura")])
    return e


def _pav(e, nome):
    return next(p for p in e.pavimentos if p.nome == nome)


def _pilar(e, nome, nasce, morre, x=0.0, y=0.0):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=_pav(e, nasce).id, morre_pavimento_id=_pav(e, morre).id)
    el.converter_pilar_antigo(e, p)   # D-590: montado na convenção antiga
    el.sincronizar_lances(e, p)
    e.pilares.append(p)
    return p


def _modelo():
    """Planta Tipo com P1 e P2, V1 entre eles, V2 apoiada em V1, laje L1 com furo e abertura A1."""
    e = _edificio()
    p1 = _pilar(e, "P1", "Fundação", "Tipo", 0.0, 0.0)
    p2 = _pilar(e, "P2", "Fundação", "Tipo", 6.0, 0.0)
    tipo = _pav(e, "Tipo")
    v1 = el.Viga("V1", pontos=[(0.0, 0.0), (6.0, 0.0)], apoios=[p1.id, p2.id])
    v2 = el.Viga("V2", pontos=[(3.0, 0.0), (3.0, 4.0)], apoios=[v1.id])
    tipo.vigas += [v1, v2]
    laje = el.Laje("L1", contorno=list(L), furos=[_quadrado(1.0, 1.0)], espessura=0.12, vigas_contorno=[v1.id])
    tipo.lajes.append(laje)
    tipo.aberturas.append(el.Abertura("A1", laje_id=laje.id, contorno=_quadrado(4.0, 1.0, 0.8)))
    return e


def _erros(e, trecho=""):
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    adicionar_edificio(proj, e)
    return [p for p in validar(proj) if p.severidade == ERRO and trecho in p.caminho]


def test_modelo_consistente_sem_erros():
    assert _erros(_modelo()) == []


def test_viga_sem_eixo_e_aviso_e_nao_erro():
    e = _edificio()
    _pav(e, "Tipo").vigas.append(el.Viga("V9"))     # criada pelo painel, sem lançamento gráfico
    assert _erros(e) == []


# --- laje ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("furo", [
    [(0.0, 1.0), (1.0, 1.0), (1.0, 2.0), (0.0, 2.0)],        # encosta na borda x = 0
    _quadrado(4.0, 4.5),                                      # no recorte do L (fora)
    _quadrado(2.5, 3.5, 1.0),                                 # cruza o canto reentrante (3, 4)
])
def test_furo_fora_ou_encostado_no_contorno_e_erro(furo):
    e = _modelo()
    _pav(e, "Tipo").lajes[0].furos = [furo]
    assert _erros(e, "lajes[0].furos[0]")


def test_furos_sobrepostos_e_erro():
    e = _modelo()
    _pav(e, "Tipo").lajes[0].furos = [_quadrado(1.0, 1.0), _quadrado(1.5, 1.5)]
    assert _erros(e, "lajes[0].furos[1]")


def test_espessura_e_contorno_invalidos():
    e = _modelo()
    laje = _pav(e, "Tipo").lajes[0]
    laje.espessura = 0.0
    laje.contorno = [(0, 0), (2, 2), (2, 0), (0, 2)]
    assert _erros(e, "lajes[0].espessura") and _erros(e, "lajes[0].contorno")


def test_laje_contornada_por_viga_de_outra_planta_e_erro():
    e = _modelo()
    v_terreo = el.Viga("V1", pontos=[(0, 0), (6, 0)])
    _pav(e, "Térreo").vigas.append(v_terreo)
    _pav(e, "Tipo").lajes[0].vigas_contorno.append(v_terreo.id)
    assert _erros(e, "lajes[0].vigas_contorno")


# --- abertura -----------------------------------------------------------------------------------
def test_abertura_fora_da_laje_ou_sem_laje_e_erro():
    e = _modelo()
    a = _pav(e, "Tipo").aberturas[0]
    a.contorno = _quadrado(4.0, 4.5)           # no recorte do L
    assert _erros(e, "aberturas[0].laje_id")
    a.contorno, a.laje_id = _quadrado(4.0, 1.0, 0.8), "inexistente"
    assert _erros(e, "aberturas[0].laje_id")


def test_abertura_sobre_furo_e_erro():
    e = _modelo()
    _pav(e, "Tipo").aberturas[0].contorno = _quadrado(1.5, 1.5, 0.8)    # cobre parte do furo (1..2)
    assert _erros(e, "aberturas[0].laje_id")


# --- apoios da viga -----------------------------------------------------------------------------
def test_extensao_vertical_do_pilar():
    e = _modelo()
    p1 = e.pilares[0]
    # oráculo: base na Fundação (−1,50); topo = cota do Tipo 3,00 + 8 × 2,88 = 26,04
    assert el.extensao_vertical(e, p1) == pytest.approx((-1.5, 26.04))
    assert el.pilar_alcanca(e, p1, _pav(e, "Cobertura"))          # chega à cobertura (26,04)
    curto = _pilar(e, "P3", "Fundação", "Térreo")
    # oráculo: topo = 0,00 + 3,00 = 3,00 → chega ao Tipo (3,00), não à Cobertura
    assert el.pilar_alcanca(e, curto, _pav(e, "Tipo"))
    assert not el.pilar_alcanca(e, curto, _pav(e, "Cobertura"))


def test_viga_apoiada_em_pilar_que_nao_chega_a_planta_e_erro():
    e = _modelo()
    curto = _pilar(e, "P3", "Fundação", "Térreo")
    cob = _pav(e, "Cobertura")
    cob.vigas.append(el.Viga("VC1", pontos=[(0, 0), (6, 0)], apoios=[curto.id]))
    assert _erros(e, "vigas[0].apoios")


@pytest.mark.parametrize("caso", ["si_mesma", "outra_planta", "inexistente", "repetido"])
def test_apoios_invalidos(caso):
    e = _modelo()
    tipo = _pav(e, "Tipo")
    v2 = tipo.vigas[1]
    if caso == "si_mesma":
        v2.apoios = [v2.id]
    elif caso == "outra_planta":
        vt = el.Viga("VT", pontos=[(0, 0), (1, 0)])
        _pav(e, "Térreo").vigas.append(vt)
        v2.apoios = [vt.id]
    elif caso == "inexistente":
        v2.apoios = ["nao-existe"]
    else:
        v2.apoios = [tipo.vigas[0].id, tipo.vigas[0].id]
    assert _erros(e, "vigas[1].apoios")


# --- identidade -----------------------------------------------------------------------------------
def test_renomear_nao_quebra_relacoes():
    e = _modelo()
    tipo = _pav(e, "Tipo")
    tipo.vigas[0].nome = "V12"
    e.pilares[0].nome = "P101"
    assert _erros(e) == []
    assert ("apoio", tipo.vigas[0].id) in el.indice_por_id(e)[tipo.vigas[1].id].relacoes


def test_id_repetido_entre_elementos_e_erro():
    e = _modelo()
    tipo = _pav(e, "Tipo")
    tipo.aberturas[0].id = tipo.lajes[0].id
    assert any("ID repetido" in p.mensagem for p in _erros(e))


def test_contrato_elemento_fisico():
    e = _modelo()
    e.fck_pilares, e.fck = 40.0, 30.0
    _pav(e, "Térreo").fck_pilares = 50.0
    ind = el.indice_por_id(e)
    p1 = ind[e.pilares[0].id]
    tipo = _pav(e, "Tipo")
    assert (p1.tipo, p1.revisao, p1.nome) == ("Pilar", 0, "P1")
    # D-590: cada lance fica na planta a que chega e tem o fck dela (como no TQS)
    assert p1.pavimento_ids == tuple(_pav(e, n).id for n in ("Térreo", "Tipo", "Cobertura"))
    assert p1.material == (50.0, 40.0, 40.0)              # fck por planta: Térreo diferenciado
    assert p1.secao == ((0.20, 0.40, (), ()),) * 3      # (b, h, polígono, abas): retangular, sem polígono nem abas (K.2e3)
    laje = ind[tipo.lajes[0].id]
    assert (laje.tipo, laje.secao, laje.material) == ("Laje", (0.12,), (30.0,))
    assert laje.relacoes == (("viga_contorno", tipo.vigas[0].id),)
    assert [x.nome for x in el.dependentes(e, tipo.vigas[0].id)] == ["V2", "L1"]
    assert [x.nome for x in el.dependentes(e, tipo.lajes[0].id)] == ["A1"]
    assert {x.tipo for x in ind.values()} == set(el.TIPOS_ELEMENTO)


# --- arquivo e cópia ----------------------------------------------------------------------------
def test_arquivo_preserva_ids_relacoes_e_geometria(tmp_path):
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    adicionar_edificio(proj, _modelo())
    caminho = arq.salvar(proj, tmp_path / "p.estructo.json")
    lido = arq.abrir(caminho)
    assert lido.edificios[0] == proj.edificios[0]
    laje = _pav(lido.edificios[0], "Tipo").lajes[0]
    assert laje.contorno[3] == (3.0, 4.0) and isinstance(laje.furos[0][0], tuple)


def test_arquivo_recusa_campo_desconhecido_na_laje():
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    adicionar_edificio(proj, _modelo())
    dados = arq.para_dicionario(proj)
    dados["projeto"]["edificios"][0]["pavimentos"][2]["lajes"][0]["inventado"] = 1
    with pytest.raises(arq.ArquivoInvalido, match="lajes"):
        arq.de_dicionario(dados)


def test_duplicar_edificio_religa_todas_as_relacoes():
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    origem = adicionar_edificio(proj, _modelo())
    copia = duplicar_edificio(proj, origem, "Torre B")
    ids_origem = set(el.indice_por_id(origem))
    ids_copia = set(el.indice_por_id(copia))
    assert not ids_origem & ids_copia
    for elemento in el.elementos_fisicos(copia):
        for papel, alvo in elemento.relacoes:
            if papel in ("nasce_em", "morre_em"):
                assert alvo in {p.id for p in copia.pavimentos}
            else:
                assert alvo in ids_copia
    assert [p for p in validar(proj) if p.severidade == ERRO] == []


# --- achados do revisor (rodada 1) --------------------------------------------------------------
def test_tolerancia_em_distancia_nao_cresce_com_a_razao_dos_lados():
    # lado de 1 cm cruzado a ~18° por um lado de 100 m: cruzam de fato (conferido à mão: o lado longo
    # passa por y = 0 em x ≈ 0,0050, dentro de 0..0,01)
    assert pg.segmentos_se_tocam((0, 0), (0.01, 0), (0.02, 0.005), (-94.863, -31.623))
    poligono = [(0, 0), (0.01, 0), (0.01, -0.02), (0.03, -0.02), (0.03, 0.005), (0.02, 0.005),
                (-94.863, -31.623), (-100, 5)]
    assert pg.problemas_poligono(poligono)
    # triângulo pequeno e retângulo com um lado de 60 m, sem ponto comum
    a = [(0, 0), (0.01, 0.01), (0, 0.01)]
    b = [(0.006, -60), (0.5, -60), (0.5, 0.003), (0.006, 0.003)]
    # oráculo à mão: o triângulo só tem y ≥ x; no retângulo y ≤ 0,003 e x ≥ 0,006 → y < x: sem ponto comum
    assert not pg.se_sobrepoem(a, b)


def test_eixo_de_viga_que_se_cruza_e_erro():
    assert pg.problemas_polilinha([(0, 0), (4, 0), (4, 4), (2, 4), (2, -2)])


def test_ponto_malformado_no_arquivo_nao_e_corrigido():
    with pytest.raises(ValueError):
        pg.normalizar([[1.0, 2.0, 3.0]])
    with pytest.raises(ValueError):
        pg.normalizar([[True, 2.0]])


@pytest.mark.parametrize("campo,valor", [("apoios", 5), ("apoios", [[1]]), ("revisao", -3), ("revisao", 1.5)])
def test_dados_malformados_sao_acusados_sem_quebrar(campo, valor):
    e = _modelo()
    setattr(_pav(e, "Tipo").vigas[1], campo, valor)
    assert _erros(e, f"vigas[1].{campo}")


def test_aberturas_sobrepostas_e_erro():
    e = _modelo()
    tipo = _pav(e, "Tipo")
    tipo.aberturas.append(el.Abertura("A2", laje_id=tipo.lajes[0].id, contorno=_quadrado(4.4, 1.4, 0.8)))
    assert _erros(e, "aberturas[1].laje_id")


def test_pilar_que_nasce_em_viga_nao_apoia_viga_da_planta_da_base():
    # DUVIDAS D-20, hipótese conservadora
    e = _modelo()
    p = _pilar(e, "P9", "Tipo", "Tipo", 3.0, 0.0)
    tipo = _pav(e, "Tipo")
    assert el.pilar_alcanca(e, p, tipo)               # nasce na fundação/solo (padrão): apoia
    p.nasce_em = "Viga"
    assert not el.pilar_alcanca(e, p, tipo)
    assert el.pilar_alcanca(e, p, _pav(e, "Cobertura"))


def test_template_nao_leva_lajes_nem_aberturas(tmp_path):
    from estructo.modelo import template_edificio as tpl
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    origem = adicionar_edificio(proj, _modelo())
    modelo = tpl.do_projeto(proj, origem)
    assert all(not p.lajes and not p.aberturas and not p.vigas for p in modelo.edificio.pavimentos)
    caminho = tmp_path / "t.json"
    tpl.salvar(modelo, caminho)
    lido = tpl.ler(caminho)
    assert all(not p.lajes and not p.aberturas for p in lido.edificio.pavimentos)
    novo = adicionar_edificio(proj, tpl.novo_edificio(lido, "Torre B"))
    assert novo.id != origem.id
    assert [p for p in validar(proj) if p.severidade == ERRO] == []
