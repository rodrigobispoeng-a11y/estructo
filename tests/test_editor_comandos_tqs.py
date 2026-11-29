"""Comandos do editor de armaduras no ritual do TQS V26 (pedido do Eng. Rodrigo, 28/11/2026 13h50: «Os comandos de
edição de armadura devem ser iguais também»). Referência: levantamento do editor de vigas da V26 no Mod-Padrão
(editor-vigas-tqs-v26/NOTAS.md): todo comando aceita o clique no TEXTO do ferro, não só na linha; o «Quebrar» é
ferro → Enter → ponto, com o traspasse da caixa «Traspasse».

Oráculos à mão:
- N1 ø 10 de 0 a 6 m em y = 0, chamada «2 N1 ø 10 C=600» com âncora em (2,5; −0,275), altura 2,5 mm a 1:50 (0,125 m):
  o ponto (2,6; −0,20) cai dentro do texto e a 0,20 m da linha (fora do raio de 0,05): escolhe o N1 pelo texto;
  (2,6; −1,0) não cai em nada.
- Quebrar em x = 3 com traspasse de 50 cm: a esquerda vai de 0 a 3,25 e a direita de 2,75 a 6 (meio traspasse para
  cada lado, como os 40φ = 40 cm do teste de 24/11: 3,20 e 2,80)."""
from __future__ import annotations

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferramentas_documento as fdoc
from estructo.desenho import ferramentas_ferro as ffe
from estructo.desenho.ferro_desenho import Ferro
from estructo.modelo.elementos import DesenhoPlanta


def _doc():
    f = Ferro(pontos=[(0.0, 0.0), (6.0, 0.0)], bitola=10.0, marca=1, tipo="reto")
    t = dd.ObjetoDesenho(229, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(2.5, -0.275)], texto="2 N1 ø 10 C=600",
                                                    altura_texto=2.5), id="t", conjunto="N1")
    doc = dd.DocumentoDesenho(tipo="armadura_viga", nome="V1", escala=50,
                              objetos=[dd.ObjetoDesenho(220, ferro=f, id="A", conjunto="N1"), t],
                              niveis=[dd.NivelDesenho(220, "Armaduras"), dd.NivelDesenho(229, "Textos de armação")])
    doc.aplicacao = {"formato": "tqs", "elevacao_topo": 1.0}
    return doc


def test_ferro_escolhido_pelo_texto():
    doc = _doc()
    assert ffe.ferro_perto(doc, (2.6, -0.20), 0.05).id == "A"
    assert ffe.ferro_perto(doc, (2.6, -0.20), 0.05, por_texto=False) is None
    assert ffe.ferro_perto(doc, (2.6, -1.0), 0.05) is None
    assert ffe.ferro_do_texto(doc, (2.6, -0.20), fora=("A",)) is None


def test_quebrar_ferro_enter_e_ponto_com_traspasse_da_caixa():
    doc = _doc()
    f = fdoc.nova("Quebrar ferro", traspasse_cm=50)
    assert f.clicar(doc, [], (2.6, -0.20)) is None          # o texto escolhe o ferro e ele acende
    assert f.ident == "A" and len(f.destacados(doc)) == 1 and "Enter" in f.pedido
    assert f.concluir(doc) is None and not f.terminou       # Enter confirma o ferro
    assert "ponto" in f.pedido
    dif = f.clicar(doc, [], (3.0, 0.03))                    # o ponto vai para o eixo do ferro
    assert f.terminou
    (esq,) = [e.depois for e in dif.alterados if e.id == "A"]
    (dir_,) = [e.objeto for e in dif.criados]
    xs_e = sorted(p[0] for p in esq.ferro.pontos)
    xs_d = sorted(p[0] for p in dir_.ferro.pontos)
    assert (xs_e[0], xs_e[-1]) == (pytest.approx(0.0), pytest.approx(3.25))
    assert (xs_d[0], xs_d[-1]) == (pytest.approx(2.75), pytest.approx(6.0))


def test_quebrar_com_ferro_ja_selecionado_e_traspasse_automatico():
    doc = _doc()
    f = fdoc.nova("Quebrar ferro")
    f.com_selecao(doc, ["A"])
    assert "ponto" in f.pedido
    dif = f.clicar(doc, [], (3.0, 0.0))
    (esq,) = [e.depois for e in dif.alterados if e.id == "A"]
    assert max(p[0] for p in esq.ferro.pontos) == pytest.approx(3.2)         # 40φ = 40 cm (D-517)
    with pytest.raises(cd.ComandoRecusado):
        fdoc.nova("Quebrar ferro").clicar(doc, [], (2.6, -1.0))


def test_altera_ponta_com_valor_em_cm():
    """TQS V26 (VIFAP): ponta, depois «−20» encurta 20 cm (C 670 → 650 no levantamento). Aqui N1 de 0 a 6: −20 na
    ponta direita leva o fim a 5,80; +30 na esquerda leva o início a −0,30."""
    doc = _doc()
    f = fdoc.nova("Mover ponta")
    assert f.clicar(doc, ["A"], (5.95, 0.0)) is None and "cm" in f.pedido
    dif = f.valor(doc, ["A"], -20)
    assert f.terminou
    xs = sorted(p[0] for p in dif.alterados[0].depois.ferro.pontos)
    assert (xs[0], xs[-1]) == (pytest.approx(0.0), pytest.approx(5.80))
    g = fdoc.nova("Mover ponta")
    g.clicar(doc, ["A"], (0.05, 0.0))
    xs = sorted(p[0] for p in g.valor(doc, ["A"], 30).alterados[0].depois.ferro.pontos)
    assert (xs[0], xs[-1]) == (pytest.approx(-0.30), pytest.approx(6.0))
    with pytest.raises(cd.ComandoRecusado):
        fdoc.nova("Mover ponta").valor(doc, ["A"], 10)


def test_altera_dobra_como_no_tqs():
    """TQS V26 (VIFAD): extremidade, «Dobra ? [atual]», «Dobra dupla ? [0]». N1 ø 10 de 0 a 6 em y = 0, abaixo do topo
    da viga (y = 1): positivo, a dobra nova sobe. Dobra de 28 cm no fim: o último trecho mede 28 pela face externa e
    aponta para +y; depois, de novo na mesma ponta, o pedido mostra [28] e 40 troca a medida."""
    from estructo.desenho import forma_ferro as ff
    doc = _doc()
    f = fdoc.nova("Alterar dobra")
    f.clicar(doc, [], (5.97, 0.0))
    assert f.pedido == "Dobra (cm) ? [0]"
    assert f.valor(doc, [], 28) is None and f.pedido.startswith("Dobra dupla")
    dif = f.concluir(doc)                                   # Enter: sem dobra dupla
    assert f.terminou
    cd.aplicar(doc, dif)
    novo = doc.objetos[0].ferro
    assert ff.trechos(novo)[-1].medida_cm == pytest.approx(28.0)
    assert novo.pontos[-1][1] > novo.pontos[-2][1]          # para cima (positivo)
    g = fdoc.nova("Alterar dobra")
    g.clicar(doc, [], (5.97, 0.1))
    assert g.pedido == "Dobra (cm) ? [28]"
    g.valor(doc, [], 40)
    cd.aplicar(doc, g.concluir(doc))
    assert ff.trechos(doc.objetos[0].ferro)[-1].medida_cm == pytest.approx(40.0)


def test_altera_dobra_dupla():
    """Dobra de 28 e dupla de 15 no início: o 1º trecho (a dupla) mede 15 e volta paralelo à barra (+x)."""
    from estructo.desenho import forma_ferro as ff
    doc = _doc()
    f = fdoc.nova("Alterar dobra")
    f.clicar(doc, [], (0.03, 0.0))
    f.valor(doc, [], 28)
    cd.aplicar(doc, f.valor(doc, [], 15))
    novo = doc.objetos[0].ferro
    ts = ff.trechos(novo)
    assert ts[0].medida_cm == pytest.approx(15.0) and ts[1].medida_cm == pytest.approx(28.0)
    assert novo.pontos[0][0] > novo.pontos[1][0]            # a dupla aponta para dentro da barra (+x)


def _doc_tres():
    objs = []
    for k, (y, txt) in enumerate(((0.0, "2 N1 ø 10"), (0.5, "2 N2 ø 10"), (1.0, "3 N3 ø 12.5")), start=1):
        objs.append(dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, y), (6.0, y)], bitola=10.0, marca=k, tipo="reto"),
                                     id=f"F{k}", conjunto=f"N{k}"))
        objs.append(dd.ObjetoDesenho(229, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(2.5, y + 0.05)], texto=txt,
                                                                altura_texto=2.5), id=f"T{k}", conjunto=f"N{k}"))
    return dd.DocumentoDesenho(tipo="armadura_viga", nome="V1", escala=50, objetos=objs,
                               niveis=[dd.NivelDesenho(220, "Armaduras"), dd.NivelDesenho(229, "Textos de armação")])


def test_apagar_renumera_como_no_tqs():
    """TQS V26 (VIFA): apagado o N2, o N3 vira N2 na árvore, no texto e no conjunto; um Ctrl+Z volta tudo."""
    doc = _doc_tres()
    dif = cd.apagar_e_renumerar(doc, ["F2"])
    cd.aplicar(doc, dif)
    por_id = {o.id: o for o in doc.objetos}
    assert set(por_id) == {"F1", "T1", "F3", "T3"}
    assert por_id["F3"].ferro.marca == 2 and por_id["F3"].conjunto == "N2"
    assert por_id["T3"].anotacao.texto == "3 N2 ø 12.5" and por_id["T1"].anotacao.texto == "2 N1 ø 10"
    cd.reverter(doc, dif)
    por_id = {o.id: o for o in doc.objetos}
    assert len(doc.objetos) == 6 and por_id["F3"].ferro.marca == 3 and por_id["T3"].anotacao.texto == "3 N3 ø 12.5"
    # apagar o último não muda ninguém
    doc2 = _doc_tres()
    assert not cd.apagar_e_renumerar(doc2, ["F3"]).alterados
