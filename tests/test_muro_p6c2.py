"""P.6c2 (D-158): ferramenta Muro na planta (lançada como uma viga), desenho em planta, painel e esquema de plotagem.

Casos à mão (exemplo lint do MuroCalc, o mesmo do P.6c1: H = 4,45; t = 0,25; h = 0,25; B = 2,80; a = 0,70; dente
0,25 × 0,40 em x = 2,55), linha de (0; 0) a (10; 0), aterro à esquerda (+y):
- topo do fuste em planta: da face livre (y = 0, a linha) à face do aterro no topo (y = t = 0,25): 10 × 0,25 = 2,50 m²;
- base em planta: de x = 0 (y = −a = −0,70) a x = B (y = B − a = 2,10): 10 × 2,80 = 28,0 m², 4 arestas;
- dimensão "25/445" (t/H em cm); trapezoidal t topo 0,20 e t pé 0,25: "20-25/445" e a aresta do pé em y = 0,25;
- título no início de leitura (como a viga), acima da face de cima do primeiro trecho (y = 0,25), a
  min(0,15; 10/4) = 0,15 m da ponta: (0,15; 0,25), ângulo 0.
"""
import pytest

from estructo import planta as pl
from estructo.desenho import esquema_plotagem as ep
from estructo.desenho import parametros_visualizacao as pv
from estructo.geometria import poligonos as pg
from estructo.modelo import comandos as cmd
from estructo.modelo import muros as mu

from test_muro_p6c1 import _com_muro


def _figura(ed, tipo):
    return [f for f in pl.figuras_da_planta(ed, tipo.id) if f.tipo == "Muro"]


def test_figura_do_muro_na_planta():
    _proj, ed, tipo, m = _com_muro()
    (f,) = _figura(ed, tipo)
    assert (f.elemento_id, f.titulo, f.camada, f.dimensao) == ("M1", "M1", "ativo", "25/445")
    assert pg.area(f.contornos[0]) == pytest.approx(2.50)          # anti-horário
    assert sorted({round(y, 9) for p in f.contornos[0] for y in (p[1],)}) == [0.0, 0.25]
    assert len(f.arestas) == 4
    ys = sorted({round(c[1], 9) for a in f.arestas for c in a})
    assert ys == [pytest.approx(-0.70), pytest.approx(2.10)]
    assert f.posicao_rotulo == pytest.approx((0.15, 0.25)) and f.angulo_rotulo == 0.0
    assert f.desnivel is None


def test_trapezoidal_desnivel_e_invalido():
    _proj, ed, tipo, m = _com_muro(espessura_topo=0.20, dfs=0.50)
    (f,) = _figura(ed, tipo)
    assert f.dimensao == "20-25/445" and f.desnivel == pytest.approx(-0.50)
    assert pg.area(f.contornos[0]) == pytest.approx(2.0)
    assert len(f.arestas) == 5
    (pe,) = [a for a in f.arestas if a[0][1] == pytest.approx(0.25) and a[1][1] == pytest.approx(0.25)]
    assert abs(pe[1][0] - pe[0][0]) == pytest.approx(10.0)
    m.ponta = 2.60                                                   # o fuste sai da base: não desenha
    assert not _figura(ed, tipo)


def test_aterro_a_direita_espelha_a_base():
    _proj, ed, tipo, _m = _com_muro(lado_aterro="Direito")
    (f,) = _figura(ed, tipo)
    ys = sorted({round(c[1], 9) for a in f.arestas for c in a})
    assert ys == [pytest.approx(-2.10), pytest.approx(0.70)]


def test_esquema_de_plotagem_e_visualizacao_tem_o_muro():
    assert set(ep.PARTES["Muro"]) == {"contorno", "preenchimento", "base", "titulo", "dimensao"}
    assert ep.NOMES_PARTES["base"]
    partes = {p for _c, _r, ps in pv.ABAS["Lajes"] for p in ps}
    assert {("Muro", "contorno"), ("Muro", "base")} <= partes


# --- tela -----------------------------------------------------------------------------------------------------------
from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo)


def test_ferramenta_muro_como_a_viga(janela_planta, tmp_path):
    """Geotecnia › Muro de arrimo: cada clique é um vértice; Enter conclui e volta ao Selecionar; U desfaz o vértice.
    A planta desenha o fuste e a base; o muro vai e volta pelo arquivo; Delete apaga e Ctrl+Z desfaz."""
    from estructo.modelo import arquivo
    janela, planta, ed, tipo = janela_planta
    assert janela.iniciar_muro() and planta.comando == "muro"
    for p in ((30.0, 40.0), (40.0, 40.0), (45.0, 45.0)):
        planta.ponto_escolhido(p)
    assert planta.desfazer_ponto() and planta.pontos_em_andamento() == [(30.0, 40.0), (40.0, 40.0)]
    assert not tipo.muros
    assert planta.concluir_e_selecionar()
    (m1,) = tipo.muros
    assert planta.comando != "muro"
    assert (m1.nome, m1.pontos) == ("M1", [(30.0, 40.0), (40.0, 40.0)])
    assert any(f.tipo == "Muro" and f.elemento_id == m1.id for f in planta.figuras)
    assert [i for i in planta.cena.items() if i.data(1) == "linhas_muro"]
    lido = arquivo.abrir(arquivo.salvar(janela.projeto, tmp_path / "m.estr"))
    pav = next(p for p in lido.edificios[0].pavimentos if p.id == tipo.id)
    assert [(x.id, x.pontos) for x in pav.muros] == [(m1.id, m1.pontos)]
    janela._selecionar_do_3d(frozenset({m1.id}))
    assert janela.apagar_selecao() and tipo.muros == []
    janela.pilha_desfazer.undo()
    assert [x.id for x in tipo.muros] == [m1.id]


def test_muro_no_painel_pelo_dominio(janela_planta):
    """O painel mostra a seção e as quantidades (à mão: padrão do domínio, 1,14 m²/m; 10 m: 11,40 m³), sem o arranjo
    das armaduras (P.6c3a, D-270: sai do dimensionamento); altera pelo `alterar` (uma ação no Ctrl+Z); o que a
    validação recusa não muda nada."""
    from estructo_ui.janelas import elementos as jel
    janela, planta, ed, tipo = janela_planta
    m1 = mu.Muro(nome="M1", pontos=[(30.0, 40.0), (40.0, 40.0)])
    assert janela._executar_dominio(cmd.criar(ed, m1, tipo.id))
    janela._ao_clicar_no_3d(m1.id, False)
    assert janela.inspector.descricao.tipo == jel.DESCRICAO_MURO.tipo      # P.6c7d: com os pavimentos nas escolhas de nível
    o = janela.inspector.objetos[0]
    assert (o.get("area"), o.get("comprimento"), o.get("volume")) == ("1,140 m²/m", "10,00 m", "11,400 m³")
    assert o.get("talao") == "150,0 cm"
    assert not any(p.grupo == "Armaduras" or "." in p.chave or p.chave in ("altura_corte", "emenda")
                   for p in jel.DESCRICAO_MURO.propriedades)
    assert o.get("integrado") is True and any(p.chave == "integrado" and p.grupo == "Análise"
                                               for p in jel.DESCRICAO_MURO.propriedades)
    janela._aplicar_propriedades({"integrado": False})
    assert tipo.muros[0].integrado is False
    janela.pilha_desfazer.undo()
    assert tipo.muros[0].integrado is True
    janela._ao_clicar_no_3d(m1.id, False)
    janela._aplicar_propriedades({"altura": 4.0})
    assert tipo.muros[0].altura == pytest.approx(4.0)
    janela.pilha_desfazer.undo()
    assert tipo.muros[0].altura == pytest.approx(3.0)
    janela._ao_clicar_no_3d(m1.id, False)
    janela._aplicar_propriedades({"ponta": 1.90})                   # 1,90 + 0,20 > B = 2,00: recusado
    assert tipo.muros[0].ponta == pytest.approx(0.30)
