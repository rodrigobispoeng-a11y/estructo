"""Capturas da AS.7 (trabalho em chapas): xvfb-run -a -s "-screen 0 1900x1100x24" python tools/bench/capturar_as7.py <pasta> [números]."""
from __future__ import annotations

import math
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def modelo():
    """Uma viga com um console de chapa dobrada, e chapas soltas ao lado para cada ferramenta."""
    from test_vistas_de_trabalho_met20c import _galpao

    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import pecas_soldadas as ps
    p, e = _galpao()
    e.barras_metalicas.append(bm.BarraMetalica("L1", inicio=(20.0, 0.0, 3.0), fim=(22.4, 0.0, 3.0), perfil="W 310 × 38,7"))

    def chapa(nome, origem, contorno, u=(1.0, 0.0, 0.0), v=(0.0, 1.0, 0.0), esp=8.0, **mais):
        c = ps.ChapaMetalica(nome, origem=origem, u=u, v=v, contorno=contorno, espessura=esp, **mais)
        e.chapas_metalicas.append(c)
        return c

    def ret(a, b):
        return [(0.0, 0.0), (a, 0.0), (a, b), (0.0, b)]
    furos = [(0.06, 0.05, 21.0), (0.06, 0.15, 21.0), (0.13, 0.05, 21.0), (0.13, 0.15, 21.0)]
    x = {"base": chapa("C1", (20.3, -0.10, 3.159), ret(0.30, 0.20), furos=furos),
         "deitada": chapa("C2", (21.1, -0.10, 3.159), ret(0.28, 0.20), esp=9.5),
         "em_pe": chapa("C3", (21.38, -0.10, 3.159), ret(0.20, 0.16), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), esp=9.5),
         "tala": chapa("C4", (21.8, -0.10, 3.161), ret(0.50, 0.20), esp=12.5)}
    return p, e, x


def main(pasta: str, quais: str = "123456") -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import comandos as cm
    from estructo.modelo import trabalho_em_chapas as tc
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import chapas as ch
    from estructo_ui.vista_trabalho import quadro as qd
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    p, e, x = modelo()
    h = cm.Historico(p)

    def executar(dif) -> bool:
        h.executar(dif)
        v.aplicar(dif)
        return True
    v = JanelaVistaTrabalho(p, e, executar)
    v.setWindowFlag(v.windowFlags().FramelessWindowHint)
    v.move(0, 0)
    v.resize(1840, 1040)
    v.show()
    v.usar(qd.SELECIONAR)
    v.abrir_3d()
    v.caixa_nomes.setChecked(False)
    painel = v.painel_chapas

    def olhar(ponto, escala, giro=60.0, altura=28.0) -> None:
        QTest.qWait(80)
        c = v.quadro_3d._camera()  # noqa: SLF001
        c.giro, c.altura, c.alvo, c.escala = math.radians(giro), math.radians(altura), ponto, escala
        v.quadro_3d.update()
        QTest.qWait(80)

    def clicar(c, onde) -> None:
        """No ponto da chapa aberta, como o cursor em cima dele."""
        v.quadro.onde_clicou = v.quadro._ponto_na_tela(c.ponto(*onde))  # noqa: SLF001
        v._pecas_do_ajuste([c.id])  # noqa: SLF001

    def foto(n: str, nome: str) -> None:
        if n in quais:
            QTest.qWait(250)
            v.grab().save(str(saida / f"AS.7-{n}-{nome}.png"))

    def achar(ident):
        return cm.localizar(e, ident)[3]
    # 1: a aba com recuo, na prévia
    olhar((20.5, 0.0, 3.17), 1500.0, -52.0, 30.0)
    v.usar(ch.DOBRAR)
    painel.altura.definir_valor(0.12)
    painel.recuo.definir_valor(0.02)
    clicar(x["base"], (0.29, 0.1))
    foto("1", "dobrar-aba")
    v.aplicar_ajuste()
    # 2: o furo oblongo nos quatro furos da mesma chapa
    v.usar(ch.OBLONGO)
    painel.furo.definir_valor(tc.POR_MEDIDA)
    painel.comprimento.definir_valor(0.045)
    painel._ao_mudar()  # noqa: SLF001
    foto("2", "furo-oblongo")
    v.aplicar_ajuste()
    # 3: duas chapas em ângulo viram uma dobrada
    v.definir_selecao(())
    v.usar(ch.JUNTAR)
    olhar((21.25, 0.0, 3.2), 1500.0, -120.0, 25.0)
    v._pecas_do_ajuste([x["deitada"].id])  # noqa: SLF001
    v._pecas_do_ajuste([x["em_pe"].id])  # noqa: SLF001
    foto("3", "juntar-em-angulo")
    v.aplicar_ajuste()
    # 4: dividir a tala, com folga
    v.definir_selecao(())
    v.usar(ch.DIVIDIR)
    olhar((22.05, 0.0, 3.16), 1400.0, -60.0, 35.0)
    painel.distancia.definir_valor(0.2)
    painel.folga.definir_valor(0.01)
    clicar(x["tala"], (0.01, 0.1))
    foto("4", "dividir")
    v.aplicar_ajuste()
    # 5: o chanfro de solda no topo de uma das partes e os cantos cortados da outra
    maior = achar(x["tala"].id)
    v.usar(ch.CHANFRAR)
    painel.medida.definir_valor(0.03)
    xs = [q[0] for q in maior.contorno]
    for y in (0.0, 0.2):
        clicar(maior, (max(xs), y))
    v.aplicar_ajuste()
    painel.corte.definir_valor(ch.SOLDA)
    painel._ao_mudar()  # noqa: SLF001
    maior = achar(x["tala"].id)
    clicar(maior, (min(xs), 0.1))
    foto("5", "chanfro-de-solda")
    v.aplicar_ajuste()
    v.close()
    if "6" in quais:
        folha(p, e, [x["base"].id, x["tala"].id, x["deitada"].id], saida)


def folha(p, e, ids, saida: Path, formato: str = "A3") -> None:
    """As chapas trabalhadas, ou os conjuntos dos perfis, numa folha."""
    from capturar_pre11d import png

    from estructo.aco import fabricacao as fb
    from estructo.aplicacoes import metalica_conjuntos as mj
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import folha as fl
    from estructo.desenho import saida_folha
    from estructo.modelo import emissao as em
    f = fb.fabricacao(e)
    nomes = [mj.nome_da_chapa(f.chapas[f.formas_do_modelo[i]]) if i in f.formas_do_modelo else
             next(m.marca for m in f.marcas if i in m.elementos or getattr(m.peca, "elemento_id", "") == i) for i in ids]
    docs, _avisos = md.documentos(e, (), md.Escolha(desenhos=frozenset(nomes)))
    a = em.Folha("Chapas", em.CONTEUDO_METALICA, formato, "")
    e.folhas.append(a)
    x = 35.0
    for d in sorted(docs, key=lambda d: nomes.index(d.nome)):
        e.documentos.append(d)
        v = fl.VistaFolha(folha_id=a.id, documento_id=d.id, nome=d.nome, escala=d.escala, posicao=(0.0, 0.0))
        c = fl.caixa_no_papel(v, d)
        v.posicao = (x - c[0], {"A2": 420.0, "A3": 297.0}[formato] - 27.0 - c[3])
        x += c[2] - c[0] + 14.0
        e.vistas_folha.append(v)
    tmp = Path(tempfile.mkdtemp()) / "f.pdf"
    saida_folha.exportar_pdf(p, e, a, tmp, p.criterios_pranchas)
    png(tmp, saida / "AS.7-6-folha.png", 200)


if __name__ == "__main__":
    main(*sys.argv[1:])
