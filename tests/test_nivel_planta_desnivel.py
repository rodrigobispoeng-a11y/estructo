"""Pedido do Eng. Rodrigo (11/11/2026 09h17): o nível em planta (desenho Nível, sem texto digitado) acompanha o DFS da
viga e o rebaixo da laje sob o símbolo."""
from estructo.geometria import poligonos as pg
from estructo.modelo import comandos as cm
from estructo.modelo.elementos import DesenhoPlanta
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)


def _ponto_dentro(planta, tipo_figura, ident):
    f = next(f for f in planta.figuras if f.tipo == tipo_figura and f.elemento_id == ident)
    anel = max(f.contornos, key=lambda c: abs(pg.area(c)) if len(c) >= 3 else 0.0)
    c = pg.centroide(anel)
    assert pg.ponto_no_poligono(c, anel) == pg.DENTRO
    return c


def test_nivel_em_planta_acompanha_dfs_e_rebaixo(janela_planta):  # noqa: F811
    """Oráculo manual: cota da planta C; viga com DFS 0,20 → C − 0,20; laje com rebaixo 0,15 → C − 0,15; fora de
    viga e laje → C; texto digitado não muda; Ctrl+Z volta a C."""
    janela, planta, ed, tipo = janela_planta
    cota = planta.edificio.instancias_de(planta.pavimento_ativo)[0].cota
    viga = next(v for v in tipo.vigas if abs(v.dfs) < 1e-9)
    laje = next(lj for lj in tipo.lajes if abs(lj.rebaixo) < 1e-9)
    pv, pl_ = _ponto_dentro(planta, "Viga", viga.id), _ponto_dentro(planta, "Laje", laje.id)
    nv, nl = DesenhoPlanta("Nível", "N1", pontos=[pv]), DesenhoPlanta("Nível", "N2", pontos=[pl_])
    fora = DesenhoPlanta("Nível", "N3", pontos=[(-1000.0, -1000.0)])
    fixo = DesenhoPlanta("Nível", "N4", pontos=[pv], texto="+9,99")
    tipo.desenhos.extend([nv, nl, fora, fixo])
    planta.redesenhar()
    fmt = lambda v: f"{'+' if v >= -5e-4 else ''}{planta._formatar(v)}".replace("+-", "-")   # noqa: E731
    assert planta.texto_do_nivel(nv) == planta.texto_do_nivel(nl) == fmt(cota)
    assert janela._executar_dominio(cm.alterar(ed, viga.id, dfs=0.20))
    assert janela._executar_dominio(cm.alterar(ed, laje.id, rebaixo=0.15))
    assert planta.texto_do_nivel(nv) == fmt(cota - 0.20)
    assert planta.texto_do_nivel(nl) == fmt(cota - 0.15)
    assert planta.texto_do_nivel(fora) == fmt(cota)
    assert planta.texto_do_nivel(fixo) == "+9,99"
    janela.pilha_desfazer.undo()
    janela.pilha_desfazer.undo()
    assert planta.texto_do_nivel(nv) == planta.texto_do_nivel(nl) == fmt(cota)


def test_grip_do_texto_do_nivel_cria_linha_de_chamada(janela_planta):  # noqa: F811
    """Pedido de 11/11/2026 09h16: o nível em planta tem dois grips, o símbolo e o texto; arrastar o texto grava o
    segundo ponto e desenha a chamada (do círculo até o ponto) e o traço horizontal sob o texto, do lado para onde o
    texto foi; largar o texto sobre o símbolo tira a chamada; Ctrl+Z volta."""
    from PySide6.QtWidgets import QGraphicsSimpleTextItem
    from estructo.modelo import validar
    janela, planta, ed, tipo = janela_planta
    d = DesenhoPlanta("Nível", "N1", pontos=[(0.0, 0.0)])
    tipo.desenhos.append(d)
    planta.redesenhar()
    planta.selecionar({d.id})
    ident, grips = planta.vertices_do_grip()
    assert ident == d.id and len(grips) == 2 and grips[0] == (0.0, 0.0) and grips[1][0] > 0 and grips[1][1] == 0.0
    assert janela._mover_vertice(planta, d.id, 1, (1.0, -1.0))
    assert d.pontos == [(0.0, 0.0), (1.0, -1.0)]
    assert not [p for p in validar(janela.projeto) if "N1" in p.mensagem]
    itens = planta.itens_desenho[d.id]
    texto = next(i for i in itens if isinstance(i, QGraphicsSimpleTextItem))
    caixa = texto.mapRectToParent(texto.boundingRect())
    assert caixa.left() > 1.0 and min(caixa.top(), caixa.bottom()) > -1.0           # texto à direita, acima do traço
    caminho = texto.parentItem().path()
    fim = caminho.elementAt(caminho.elementCount() - 1)
    assert fim.y == -1.0 and fim.x > caixa.right() - 1e-9                          # traço horizontal sob o texto
    inicio = caminho.elementAt(caminho.elementCount() - 3)
    assert 0 < inicio.x < 1.0 and -1.0 < inicio.y < 0                              # a chamada sai da borda do círculo
    assert janela._mover_vertice(planta, d.id, 1, (-1.0, 1.0))                     # para a esquerda: texto à esquerda
    texto = next(i for i in planta.itens_desenho[d.id] if isinstance(i, QGraphicsSimpleTextItem))
    assert texto.mapRectToParent(texto.boundingRect()).right() < -1.0
    assert janela._mover_vertice(planta, d.id, 1, (0.0, 0.0))                      # sobre o símbolo: sem chamada
    assert d.pontos == [(0.0, 0.0)]
    janela.pilha_desfazer.undo()
    assert d.pontos == [(0.0, 0.0), (-1.0, 1.0)]


def test_marca_de_nivel_desce_abaixo_do_circulo_do_dfs(janela_planta):  # noqa: F811
    """Pedido de 11/11/2026 09h22: com rebaixo, a marca de nível automática da laje (símbolo, traço e texto) não
    encosta no círculo do desnível embaixo do h; sem rebaixo, fica onde ficava (9 mm abaixo do ponto do título)."""
    from estructo import planta as pl
    janela, planta, ed, tipo = janela_planta
    laje = next(lj for lj in tipo.lajes if abs(lj.rebaixo) < 1e-9 and lj.marcas_nivel is None)
    f = next(f for f in planta.figuras if f.elemento_id == laje.id)
    x, y = f.posicao_rotulo
    assert planta.posicoes_marcas_nivel(f) == ((x, y - pl.altura_no_modelo(pl.MARCA_NIVEL_ABAIXO_MM,
                                                                            planta.escala_vista)),)
    assert janela._executar_dominio(cm.alterar(ed, laje.id, rebaixo=0.20))
    titulo = planta.rotulos[laje.id]
    circulo = next(c for c in titulo.childItems() if c.data(1) == "circulo_desnivel")
    marca = planta.marcas_nivel_itens[pl.id_da_marca_nivel(laje.id, 0)]
    caixa = marca.sceneBoundingRect()
    for filho in marca.childItems():
        caixa = caixa.united(filho.sceneBoundingRect())
    assert not caixa.intersects(circulo.sceneBoundingRect())
    assert caixa.bottom() < circulo.sceneBoundingRect().top()          # (y para cima) toda a marca abaixo do círculo
