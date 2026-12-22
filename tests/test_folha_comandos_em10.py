"""EM.10 e EM.11 (13/12/2026, Eng. Rodrigo: «abrir uma planta no editor leva alguns segundos [...] deixar quase
instantâneo?»; 3º ranking de desempenho, itens 1 e 3).

EM.10: um comando na folha redesenhava todas as folhas abertas, cada uma do zero (papel, carimbo do template, marca
d'água, tarja, relação e vistas). Agora só a folha à frente se redesenha na hora (as outras ao serem mostradas) e,
quando só a posição, a origem, a escala ou o recorte de vistas mudou, só essas vistas andam na cena.
Oráculo: o desenho inteiro de antes (`VistaFolha._redesenhar_tudo`, o caminho de sempre). A cena depois do comando
tem de dar a mesma imagem, pixel a pixel, que a mesma folha redesenhada do zero, e a mesma de antes depois de desfazer.

EM.11: a tela pedia a perspectiva a 120 dpi e renderizava de novo mesmo com a imagem da emissão (300 dpi) pronta.
Oráculo: a imagem da emissão reduzida pelo próprio Pillow (Lanczos) no teste; nenhum render novo.
"""
from __future__ import annotations

import io

import pytest
from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage, QPainter

from estructo.desenho import folha as fl
from tests.test_folha_p7c import aba  # noqa: F401 (fixture)
from tests.test_folha_p7a import _doc


def _imagem(vista) -> bytes:
    p = vista.papel()
    img = QImage(int(p.largura * 2), int(p.altura * 2), QImage.Format.Format_RGB32)
    img.fill(QColor("white"))
    pintor = QPainter(img)
    vista.cena.render(pintor, QRectF(img.rect()), QRectF(0.0, 0.0, p.largura, p.altura))
    pintor.end()
    return bytes(img.constBits())


def _com_dois(aba):  # noqa: F811
    s2 = _doc("S2")
    aba.hist.executar(fl.documento_no_projeto(aba.ed, s2))
    aba.vista.redesenhar()
    assert aba.inserir_documento()
    aba._atualizar()
    assert aba.inserir_documento()
    vistas = aba.vista.vistas()
    assert len(vistas) == 2
    return vistas


def test_mover_so_anda_a_vista_e_sai_igual_ao_desenho_inteiro(aba):  # noqa: F811
    vista = aba.vista
    v1, _v2 = _com_dois(aba)
    vista.redesenhar()
    antes = _imagem(vista)
    itens_antes = set(vista.cena.items())
    assert vista.mover(v1.id, 12.0, -6.0)
    assert set(vista.cena.items()) == itens_antes            # nada refeito: os mesmos itens, só reposicionados
    movida = _imagem(vista)
    assert movida != antes
    vista._redesenhar_tudo(vista._plano_da_folha())            # oráculo: a folha desenhada do zero
    assert set(vista.cena.items()) != itens_antes
    assert _imagem(vista) == movida
    aba.hist.desfazer()
    vista.redesenhar()
    assert _imagem(vista) == antes


def test_arrasto_volta_ao_lugar_e_conflito_redesenha_tudo(aba):  # noqa: F811
    from PySide6.QtCore import QPointF
    vista = aba.vista
    v1, _v2 = _com_dois(aba)
    vista.redesenhar()
    # a prévia do arrasto anda com o quadro (`setPos`); o comando recusado deixa a folha como estava
    vista.itens_vista[v1.id].setPos(30.0, 30.0)
    vista.redesenhar()
    assert vista.itens_vista[v1.id].pos() == QPointF(0.0, 0.0)
    # levada para cima do carimbo, a vista entra em conflito (vermelha): o desenho inteiro, igual ao oráculo
    c = vista.papel().carimbo
    caixa = fl.caixa_no_papel(v1, next(d for d in aba.ed.documentos if d.id == v1.documento_id))
    itens = set(vista.cena.items())
    assert vista.mover(v1.id, c[0] + 5.0 - caixa[0], c[1] + 5.0 - caixa[1])
    assert v1.id in vista._em_conflito and set(vista.cena.items()) != itens
    depois = _imagem(vista)
    vista._redesenhar_tudo(vista._plano_da_folha())
    assert _imagem(vista) == depois


def test_so_a_folha_da_frente_se_redesenha(qtbot):
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from estructo.modelo.emissao import Folha
    from estructo_ui.janela_principal import JanelaPrincipal
    from tests.test_elementos_fisicos import _edificio
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    ed = adicionar_edificio(projeto, _edificio())
    ed.folhas.append(Folha("Fundações", "Armação de fundações", "A1"))
    ed.folhas.append(Folha("Fundações 2", "Armação de fundações", "A1"))
    ed.documentos.append(_doc("S1"))
    ed.documentos.append(_doc("S2"))
    j.definir_projeto(projeto)
    atras = j.abrir_folha(ed.id, ed.folhas[1].id)
    frente = j.abrir_folha(ed.id, ed.folhas[0].id)
    assert j.abas_centrais.currentWidget() is frente
    n_atras, n_frente = atras.vista.redesenhos, frente.vista.redesenhos
    assert frente.inserir_documento()
    v = frente.vista.vistas()[0]
    n_frente = frente.vista.redesenhos
    assert frente.vista.mover(v.id, 10.0, 0.0)
    assert frente.vista.redesenhos == n_frente + 1               # um desenho por comando (eram dois)
    assert atras.vista.redesenhos == n_atras and atras.redesenhar_pendente
    j.abas_centrais.setCurrentWidget(atras)                       # mostrada, ela se põe em dia
    assert atras.vista.redesenhos == n_atras + 1 and not atras.redesenhar_pendente
    # o painel Propriedades continua o da folha depois do comando e do desfazer (antes o Ctrl+Z deixava o vazio)
    j.abas_centrais.setCurrentWidget(frente)
    frente.vista.selecionar_vista("")
    j.pilha_desfazer.undo()
    assert j.inspector.painel_externo is frente.propriedades


# --- EM.11 -----------------------------------------------------------------------------------------------------------
@pytest.fixture
def renderizador_listrado():
    """Um PNG com listras finas do tamanho pedido (a redução tem o que filtrar), no lugar do VTK."""
    from PIL import Image

    from estructo import perspectiva as pv
    pedidos = []

    def falso(prismas, vista, estilo, largura, altura, elevacao, extensao):
        pedidos.append((largura, altura, estilo.dpi))
        im = Image.new("RGB", (largura, altura), (255, 255, 255))
        for x in range(0, largura, 3):
            for y in range(altura):
                im.putpixel((x, y), (20, 40, 200))
        buf = io.BytesIO()
        im.save(buf, "PNG")
        return buf.getvalue()
    antes = pv._renderizador
    pv.registrar_renderizador(falso)
    yield pedidos
    pv.registrar_renderizador(antes)


def test_tela_reduz_a_imagem_da_emissao_sem_renderizar(renderizador_listrado, monkeypatch):
    from dataclasses import replace

    from PIL import Image

    from estructo import perspectiva as pv
    from estructo.desenho import perspectivas_folha as pf
    from tests.test_em4_perspectivas_gravadas import _sessao_nova
    from tests.test_perspectivas_folha import _gerar, _projeto
    _sessao_nova(monkeypatch)
    projeto, ed = _projeto()
    _gerar(projeto, ed)
    doc = next(d for d in ed.documentos if pf.e_perspectiva(d))
    fig = pf.figuras(doc)[0]
    estilo = replace(pf.estilo_do_documento(doc), dpi=300)
    lmm, amm = 80.0, 60.0
    grande = pf.arquivo_da_figura(ed, fig, estilo, lmm, amm)              # a emissão (ou o «Gerar detalhamento»)
    assert len(renderizador_listrado) == 1
    tela = replace(estilo, dpi=120)
    pequena = pf.arquivo_da_figura(ed, fig, tela, lmm, amm, reduzir_de=300)
    assert len(renderizador_listrado) == 1                                 # nenhum render novo
    lw, la = pv.pixels(lmm, 120), pv.pixels(amm, 120)
    with Image.open(grande) as g, Image.open(pequena) as p:
        assert p.size == (lw, la) == (378, 284)          # 80 e 60 mm × 120 / 25,4, para cima
        oraculo = g.resize((lw, la), Image.Resampling.LANCZOS)
        assert p.tobytes() == oraculo.convert(p.mode).tobytes()
    # depois de reabrir o projeto: a da emissão só no arquivo (lida), a da tela nunca feita
    gravadas = [(v, f"{k} {f}", png) for v, (k, f, png) in pf._GUARDADAS.items()]
    _sessao_nova(monkeypatch)
    pf.carregar_imagens_gravadas(gravadas)
    assert pf.arquivo_da_figura(ed, fig, tela, lmm, amm, reduzir_de=300) is not None
    assert len(renderizador_listrado) == 1
    assert pf._GUARDADAS == pf._LIDAS                                     # a reduzida não vai para o arquivo
    # sem a da emissão, renderiza na resolução da tela, como antes
    _sessao_nova(monkeypatch)
    pf.arquivo_da_figura(ed, fig, tela, lmm, amm, reduzir_de=300)
    assert renderizador_listrado[-1] == (lw, la, 120)
