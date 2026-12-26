"""P.6h1 e P.17f (pedido do Eng. Rodrigo de 13/11/2026 12h00; fila da Geotecnia em 22/11/2026): cortina de estacas como
elemento da planta, lançada como o muro.

Oráculos à mão (regras do MuroCalc, `murocalc/cortina/geometria.distribuir` e `cortina/entradas.s_inicial`, D-82, D-85
e D-112 do app):
1. Espaçada, D 0,60, s 1,00, linha (0; 0) → (5; 0) → (5; 3): trecho 1 com L 5 → n_vãos = teto(5/1) = 5, s real 1,00,
   6 estacas em x = 0..5; trecho 2 com L 3 → 3 vãos, 4 estacas, a do canto (5; 0) contada uma vez: 6 + 3 = 9 estacas.
2. Secante, D 0,60, s 0,45, L 4: n_vãos = 2·teto(4/(2·0,45)) = 2·teto(4,444) = 10 (par); s real 0,40; 11 estacas,
   secundária (armada) nas posições pares, inclusive as duas pontas: 6 secundárias e 5 primárias.
3. s inicial com D 0,60: espaçada 1,5·0,60 = 0,90; justaposta 0,60 + 0,02 = 0,62; secante 0,75·0,60 = 0,45 (o exemplo
   da própria docstring do app: «D 0,60 → s 0,45, e 0,15 m»).
4. Validação (`_validate_cortina` do app): espaçada com s = D recusada; justaposta com s = 0,59 < D recusada; secante
   com s = 0,60 = (D + Dp)/2 sem sobreposição recusada; secante com D 0,60 e Dp 1,00 e s 0,45: e = 0,80 − 0,45 > 0,
   mas 2·s = 0,90 < 1,00 recusada.
5. Planta: viga de coroamento b = 0,80 centrada no eixo, L 5 prolongada em cada ponta até a face externa da estaca da
   ponta + 0,10 (decisão do Eng. Rodrigo de 22/11/2026, D-456): 5 + 2·(0,30 + 0,10) = 5,80; contorno 5,80 × 0,80 =
   4,64 m²; dimensão «Ø60 c/100».
"""
import pytest

from estructo import planta as pl
from estructo.desenho import esquema_plotagem as ep
from estructo.geometria import poligonos as pg
from estructo.modelo import ERRO, validar
from estructo.modelo import comandos as cmd
from estructo.modelo import cortinas as ct
from estructo.modelo.niveis import NivelVinculado, cotas_na_ocorrencia

from test_cargas_k4a import _caso


def _com_cortina(**k):
    proj, ed, tipo, _laje = _caso()
    d = dict(nome="CE1", id="CE1", pontos=[(0.0, 0.0), (5.0, 0.0)])
    d.update(k)
    c = ct.CortinaEstacas(**d)
    tipo.cortinas.append(c)
    return proj, ed, tipo, c


def _erros(proj):
    return [p for p in validar(proj) if p.severidade == ERRO and "cortinas" in p.caminho]


def test_estacas_distribuidas_com_canto_unico():
    c = ct.CortinaEstacas(pontos=[(0.0, 0.0), (5.0, 0.0), (5.0, 3.0)])
    est = ct.estacas_em_planta(c)
    assert len(est) == 9
    assert [(e["x"], e["y"]) for e in est[:6]] == [(float(x), 0.0) for x in range(6)]
    assert [v for e in est[6:] for v in (e["x"], e["y"])] == pytest.approx([5.0, 1.0, 5.0, 2.0, 5.0, 3.0])
    assert all(e["armada"] and e["diametro"] == 0.60 for e in est)
    assert ct.comprimento(c) == pytest.approx(8.0)


def test_secante_alterna_secundaria_e_primaria():
    c = ct.CortinaEstacas(pontos=[(0.0, 0.0), (4.0, 0.0)], tipologia="Secante", espacamento=0.45,
                          diametro_primaria=0.50, largura_viga=0.80)
    est = ct.estacas_em_planta(c)
    assert len(est) == 11 and [e["x"] for e in est] == pytest.approx([0.4 * k for k in range(11)])
    assert [e["armada"] for e in est] == [k % 2 == 0 for k in range(11)]
    assert [e["diametro"] for e in est] == [0.60 if k % 2 == 0 else 0.50 for k in range(11)]


def test_espacamento_inicial_e_viga():
    assert ct.s_inicial("Espaçada", 0.60) == pytest.approx(0.90)
    assert ct.s_inicial("Justaposta", 0.60) == pytest.approx(0.62)
    assert ct.s_inicial("Secante", 0.60) == pytest.approx(0.45)
    assert ct.largura_viga_inicial(0.60) == pytest.approx(0.80) and ct.largura_viga_inicial(0.6, 1.0) == 1.2


@pytest.mark.parametrize("campos", [
    dict(tipologia="Espaçada", espacamento=0.60),
    dict(tipologia="Justaposta", espacamento=0.59),
    dict(tipologia="Secante", espacamento=0.60),
    dict(tipologia="Secante", espacamento=0.45, diametro_primaria=1.00, largura_viga=1.20),
    dict(largura_viga=0.50),
    dict(pontos=[(0.0, 0.0)]),
])
def test_validacao_recusa(campos):
    proj, _ed, _tipo, _c = _com_cortina(**campos)
    assert _erros(proj)


def test_padrao_valido_arquivo_e_comandos(tmp_path):
    from estructo.modelo import arquivo
    proj, ed, tipo, c = _com_cortina()
    assert not _erros(proj)
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "c.estr"))
    pav = next(p for p in lido.edificios[0].pavimentos if p.id == tipo.id)
    (c2,) = pav.cortinas
    assert (c2.id, c2.pontos, c2.tipologia, c2.diametro) == ("CE1", [(0.0, 0.0), (5.0, 0.0)], "Espaçada", 0.60)
    d = cmd.alterar(ed, "CE1", diametro=0.50)
    assert d.alterados[0].depois.diametro == 0.50
    d = cmd.espelhar(ed, ["CE1"], (0.0, 1.0), (1.0, 1.0), apagar_originais=True)   # o solo contido troca de lado
    assert d.alterados[0].depois.lado_contido == "Direito"
    assert d.alterados[0].depois.pontos == [(0.0, 2.0), (5.0, 2.0)]


def test_niveis_vinculados_derivam_topo_e_escavacao():
    """Topo no pavimento (desnível 0) e fundo da escavação 4,00 m abaixo dele: dfs = 0 e H = 4,00."""
    _proj, ed, tipo, c = _com_cortina()
    c.nivel_topo = NivelVinculado(None, 0.0)
    c.nivel_escavacao = NivelVinculado(None, 4.0)
    from estructo.modelo.niveis import sincronizar_niveis
    assert "CE1" in sincronizar_niveis(ed)
    assert c.dfs == pytest.approx(0.0) and c.altura_escavacao == pytest.approx(4.0)
    cotas = cotas_na_ocorrencia(ed, c, tipo.id)
    assert cotas["topo"] - cotas["base"] == pytest.approx(4.0)


def test_figura_na_planta():
    _proj, ed, tipo, c = _com_cortina()
    (f,) = [f for f in pl.figuras_da_planta(ed, tipo.id) if f.tipo == "Cortina"]
    assert (f.elemento_id, f.titulo, f.dimensao) == ("CE1", "CE1", "Ø60 c/100")
    assert pg.area(f.contornos[0]) == pytest.approx(4.64)
    assert len(f.arestas) == 6 * pl.SEGMENTOS_CIRCULO_ESTACA          # 6 estacas, círculo em segmentos
    assert set(ep.PARTES["Cortina"]) == {"contorno", "preenchimento", "estacas", "titulo", "dimensao"}
    assert ep.padrao().propriedades("Cortina", "estacas", "formas").estilo_linha == "Tracejada"


# --- tela -----------------------------------------------------------------------------------------------------------
from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo)


def test_ferramenta_cortina_como_o_muro(janela_planta):
    """Geotecnia › Cortina de estacas: cada clique é um vértice; Enter conclui; Delete apaga e Ctrl+Z desfaz."""
    janela, planta, ed, tipo = janela_planta
    assert janela.iniciar_cortina() and planta.comando == "cortina"
    for p in ((30.0, 40.0), (40.0, 40.0)):
        planta.ponto_escolhido(p)
    assert planta.concluir_e_selecionar()
    (c1,) = tipo.cortinas
    assert (c1.nome, c1.pontos) == ("CE1", [(30.0, 40.0), (40.0, 40.0)])
    assert [i for i in planta.cena.items() if i.data(1) == "linhas_cortina"]
    janela._selecionar_do_3d(frozenset({c1.id}))
    assert janela.apagar_selecao() and tipo.cortinas == []
    janela.pilha_desfazer.undo()
    assert [x.id for x in tipo.cortinas] == [c1.id]


def test_painel_troca_tipologia_com_espacamento_inicial(janela_planta):
    """Trocar para secante põe s = 0,45 (D 0,60); D 0,80 alarga a viga para 1,00 (D + 0,20); uma ação no Ctrl+Z."""
    from estructo_ui.janelas import elementos as jel
    janela, planta, ed, tipo = janela_planta
    c1 = ct.CortinaEstacas(nome="CE1", pontos=[(30.0, 40.0), (40.0, 40.0)])
    assert janela._executar_dominio(cmd.criar(ed, c1, tipo.id))
    janela._ao_clicar_no_3d(c1.id, False)
    assert janela.inspector.descricao.tipo == jel.DESCRICAO_CORTINA.tipo
    o = janela.inspector.objetos[0]
    assert (o.get("estacas"), o.get("comprimento")) == ("11", "10,00 m")
    janela._aplicar_propriedades({"tipologia": "Secante"})
    assert (tipo.cortinas[0].tipologia, tipo.cortinas[0].espacamento) == ("Secante", pytest.approx(0.45))
    janela.pilha_desfazer.undo()
    assert (tipo.cortinas[0].tipologia, tipo.cortinas[0].espacamento) == ("Espaçada", 1.00)
    janela._ao_clicar_no_3d(c1.id, False)
    janela._aplicar_propriedades({"diametro": 0.80, "espacamento": 1.20})
    assert (tipo.cortinas[0].diametro, tipo.cortinas[0].largura_viga) == (0.80, pytest.approx(1.00))


def test_solidos_da_cortina_no_3d():
    """D-458: CE1 (0; 0) → (5; 0), padrões: viga 0,80 × 0,75 × 5,80 = 3,48 m³ (5,00 + 2·(0,30 + 0,10), D-456) do topo (cota da planta, dfs 0) até
    topo − 0,75; 6 estacas Ø60 da face de baixo da viga até topo − H (3,00) − 1,00 (toco de vista): 4,00 − 0,75 = 3,25 m
    cada, volume π·0,30²·3,25 = 0,9189 m³ (o círculo tem a mesma área do Ø, D-81)."""
    import math
    from estructo.geometria import solidos as so
    _proj, ed, tipo, c = _com_cortina()
    pr = so.solidos_do_edificio(ed)[c.id]
    viga = [p for p in pr if p.tipo == "Cortina"]
    estacas = [p for p in pr if p.tipo == "Estaca"]
    assert viga and len(estacas) == 6 * len(viga)
    v = viga[0]
    assert v.volume == pytest.approx(3.48) and v.altura == pytest.approx(0.75)
    e = next(p for p in estacas if p.ocorrencia == v.ocorrencia)
    assert (e.z1, v.z0) == (pytest.approx(v.z0), pytest.approx(v.z0))
    assert v.z1 - e.z0 == pytest.approx(4.00)
    assert e.volume == pytest.approx(math.pi * 0.30 ** 2 * 3.25, rel=1e-3)
    assert so.solidos_do_elemento(ed, c.id) == pr
