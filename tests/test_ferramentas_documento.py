"""P.2a: ferramentas de desenho e edição do documento (sem Qt). Oráculos à mão em cada teste."""
import math

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferramentas_documento as fd
from estructo.desenho.detalhes_tipicos import Primitiva


def _doc():
    return dd.DocumentoDesenho(objetos=[dd.ObjetoDesenho(1, Primitiva("Linha", [(0.0, 0.0), (1.0, 0.0)]), id="L")])


def _criados(dif):
    return [e.objeto for e in dif.criados]


def test_linha_cria_um_traco_por_trecho_num_so_desfazer_e_u_tira_o_ultimo_ponto():
    doc = _doc()
    f = fd.nova("Linha", nivel=1)
    assert f.clicar(doc, [], (0, 0)) is None and f.pedido == "Próximo ponto"
    f.clicar(doc, [], (1, 0))
    f.clicar(doc, [], (5, 5))
    f.desfazer_ponto()                                     # U: o (5, 5) sai
    f.clicar(doc, [], (1, 1))
    assert [p.pontos for p in f.previa((2, 2))] == [[(0, 0), (1, 0)], [(1, 0), (1, 1)], [(1, 1), (2, 2)]]
    dif = f.concluir(doc)
    assert f.terminou
    assert [(o.nivel, o.primitiva.tipo, o.primitiva.pontos) for o in _criados(dif)] == [
        (1, "Linha", [(0, 0), (1, 0)]), (1, "Linha", [(1, 0), (1, 1)])]
    assert fd.nova("Linha").concluir(doc) is None          # Enter sem trecho: sai sem criar nada


def test_polilinha_aberta_e_fechada():
    doc = _doc()
    f = fd.nova("Polilinha")
    for p in [(0, 0), (2, 0), (2, 1)]:
        f.clicar(doc, [], p)
    o = _criados(f.concluir(doc))[0]
    assert (o.primitiva.tipo, o.primitiva.pontos, o.primitiva.fechada) == ("Polilinha", [(0, 0), (2, 0), (2, 1)], False)
    f = fd.nova("Polilinha")
    for p in [(0, 0), (2, 0), (2, 1)]:
        f.clicar(doc, [], p)
    o = _criados(f.fechar(doc))[0]
    assert o.primitiva.fechada and f.terminou
    f = fd.nova("Polilinha")
    f.clicar(doc, [], (0, 0))
    with pytest.raises(cd.ComandoRecusado, match="repete"):           # duplo clique no mesmo ponto
        f.clicar(doc, [], (0, 0))
    f.clicar(doc, [], (1, 0))
    with pytest.raises(cd.ComandoRecusado, match="três pontos"):
        f.fechar(doc)
    assert not f.terminou and f.pontos == [(0, 0), (1, 0)]            # recusado, o comando continua


def test_retangulo_por_dois_cantos():
    """Cantos (1, 1) e (3, 2): polilinha fechada (1, 1), (3, 1), (3, 2), (1, 2)."""
    doc = _doc()
    f = fd.nova("Retângulo")
    assert f.clicar(doc, [], (1, 1)) is None
    o = _criados(f.clicar(doc, [], (3, 2)))[0]
    assert o.primitiva.pontos == [(1, 1), (3, 1), (3, 2), (1, 2)] and o.primitiva.fechada and f.terminou
    f = fd.nova("Retângulo")
    f.clicar(doc, [], (1, 1))
    with pytest.raises(cd.ComandoRecusado, match="largura e altura"):
        f.clicar(doc, [], (3, 1))


def test_circulo_por_centro_e_ponto():
    """Centro (1, 1), ponto (4, 5): raio = √(3² + 4²) = 5."""
    doc = _doc()
    f = fd.nova("Círculo")
    f.clicar(doc, [], (1, 1))
    assert f.previa((4, 5))[0].raio == pytest.approx(5.0)
    o = _criados(f.clicar(doc, [], (4, 5)))[0]
    assert (o.primitiva.tipo, o.primitiva.pontos, o.primitiva.raio) == ("Círculo", [(1, 1)], pytest.approx(5.0))


@pytest.mark.parametrize("meio, varredura", [((0, 1), math.pi), ((0, -1), -math.pi)])
def test_arco_por_tres_pontos(meio, varredura):
    """(1, 0), meio, (−1, 0): circunferência de centro (0, 0) e raio 1; começa em 0 rad e varre π passando por (0, 1)
    (anti-horário) ou −π passando por (0, −1) (horário)."""
    doc = _doc()
    f = fd.nova("Arco")
    f.clicar(doc, [], (1, 0))
    f.clicar(doc, [], meio)
    p = _criados(f.clicar(doc, [], (-1, 0)))[0].primitiva
    assert p.pontos[0] == pytest.approx((0, 0), abs=1e-12)
    assert (p.raio, p.inicio, p.varredura) == pytest.approx((1.0, 0.0, varredura), abs=1e-12)


def test_arco_de_um_quarto_fora_da_origem():
    """(3, 1), (2 + cos 45°, 1 + sen 45°), (2, 2): centro (2, 1), raio 1, início 0, varredura π/2."""
    doc = _doc()
    f = fd.nova("Arco")
    for q in [(3, 1), (2 + math.sqrt(0.5), 1 + math.sqrt(0.5))]:
        f.clicar(doc, [], q)
    p = _criados(f.clicar(doc, [], (2, 2)))[0].primitiva
    assert (*p.pontos[0], p.raio, p.inicio, p.varredura) == pytest.approx((2, 1, 1, 0, math.pi / 2), abs=1e-12)
    f = fd.nova("Arco")
    f.clicar(doc, [], (0, 0))
    f.clicar(doc, [], (1, 1))
    with pytest.raises(cd.ComandoRecusado, match="alinhados"):
        f.clicar(doc, [], (2, 2))


def test_texto_num_clique():
    doc = _doc()
    f = fd.nova("Texto", nivel=1, texto="N1 Ø10 c/15")
    o = _criados(f.clicar(doc, [], (2, 3)))[0]
    assert (o.anotacao.tipo, o.anotacao.pontos, o.anotacao.texto) == ("Texto", [(2, 3)], "N1 Ø10 c/15") and f.terminou
    with pytest.raises(cd.ComandoRecusado, match="texto"):
        fd.nova("Texto", texto="  ")


def test_mover_copiar_rodar_espelhar_escalar_pela_selecao():
    """A linha L vai de (0, 0) a (1, 0). Mover de (0, 0) para (2, 3): (2, 3)–(3, 3). Rodar em volta de (0, 0) apontando
    (0, 5): 90°, fica (0, 0)–(0, 1). Espelhar pela reta x = 2 (cópia): (4, 0)–(3, 0). Escalar em (0, 0) com referência
    (1, 0) e novo ponto (3, 0): fator 3, (0, 0)–(3, 0)."""
    doc = _doc()
    with pytest.raises(cd.ComandoRecusado, match="Selecione"):
        fd.nova("Mover").clicar(doc, [], (0, 0))

    def usar(nome, pontos):
        f = fd.nova(nome)
        dif = None
        for p in pontos:
            dif = f.clicar(doc, ["L"], p)
        assert f.terminou
        return dif

    dif = usar("Mover", [(0, 0), (2, 3)])
    assert dif.alterados[0].depois.primitiva.pontos == [(2, 3), (3, 3)]
    dif = usar("Copiar", [(0, 0), (2, 3)])
    assert _criados(dif)[0].primitiva.pontos == [(2, 3), (3, 3)]
    dif = usar("Rodar", [(0, 0), (0, 5)])
    assert dif.alterados[0].depois.primitiva.pontos == [pytest.approx((0, 0)), pytest.approx((0, 1))]
    dif = usar("Espelhar", [(2, 0), (2, 1)])
    assert _criados(dif)[0].primitiva.pontos == [pytest.approx((4, 0)), pytest.approx((3, 0))]
    dif = usar("Escalar", [(0, 0), (1, 0), (3, 0)])
    assert dif.alterados[0].depois.primitiva.pontos == [pytest.approx((0, 0)), pytest.approx((3, 0))]
    f = fd.nova("Mover")
    f.clicar(doc, ["L"], (0, 0))
    assert [p.pontos for p in f.previa((1, 1))] == [[(0, 0), (1, 1)]]      # linha elástica da base ao cursor


def test_nomes_e_ferramenta_desconhecida():
    assert set(fd.FERRAMENTAS) == {"Linha", "Polilinha", "Retângulo", "Círculo", "Arco", "Texto", "Mover", "Copiar",
                                   "Rodar", "Espelhar", "Escalar",
                                   "Ferro reto", "Estribo", "Grampo", "Ferro genérico", "Faixa",   # P.3d3
                                   "Tabela de ferros", "Resumo de aço",                            # P.3g2
                                   "Hachura", "Furo na viga",      # editor de armaduras, 22/11/2026
                                   "Quebrar ferro", "Mover ponta", "Mover ponta com traspasse", "Mover ferro",   # 24 e 28/11
                                   "Alterar dobra",                                            # TQS V26, 28/11/2026
                                   "Juntar ferros", "Agrupar ferros", "Verificar furo", "Editar furo",
                                   "Dividir ferro", "Unir ferros", "Armadura lateral",   # 22-23/11/2026
                                   "Adicionar corte", "Ler ferro", "Tag do ferro",   # 23/11/2026
                                   "Duplicar na camada", "Estribo pelas barras",      # 28/11/2026 (TQS)
                                   "Faixa de estribos", "Editar faixa de estribos", "Mover fronteira",   # VIEMF, 28/11/2026
                                   "Grampo manual", "Ferro em corte", "Barras em círculo", "Estribo circular",   # 22/11
                                   # aba «Protensão» da viga protendida (W.7, 23/11/2026)
                                   *("Protensão: " + n for n in ("Eixo", "Seção", "Cota", "Ancoragem", "Encontro",
                                                                 "Mover eixo", "Mover seção", "Mover camada", "Curva",
                                                                 "Apagar", "Elevação do cabo", "Trecho reto do cabo")),
                                   *(n for n in fd.FERRAMENTAS if n.startswith("Metálica: ")),         # MET.30: test_editor_metalica_met30
                                   # anotações do modelador no editor de armaduras (23/11/2026)
                                   "Texto com chamada", "Tag", "Nota", "Título", "Nuvem de revisão",
                                   "Nível em planta", "Nível em vista", "Inclinação", "Cota linear", "Cota alinhada",
                                   "Cota angular", "Comprimento de arco", "Cota de raio", "Cota de diâmetro",
                                   "Cota contínua", "Hachura por contorno", "Hachura retangular", "Eixo horizontal",
                                   "Eixo vertical", "Eixo inclinado", "Elipse", "Polígono",
                                   "Adicionar à faixa", "Duplicar ferro",  # 23/11/2026 12h35 e 12h58
                                   # do modelador no editor e a cota da ponta do ferro de laje (24/11/2026, D-516)
                                   "Estender", "Detalhe típico", "Cotar ponta do ferro",
                                   "Tag inteligente"}                  # CD.2, 04/12/2026
    with pytest.raises(KeyError):
        fd.nova("Spline")
