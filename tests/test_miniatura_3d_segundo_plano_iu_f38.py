"""IU.F38 (11/12/2026, fluidez do salvar): a miniatura 3D dos Recentes, refeita depois de salvar uma mudança, era
desenhada na linha da interface (OBRA-7: ~0,7 s de tela parada a cada Ctrl+S com mudança). Agora a cena é montada na
linha da interface (`miniaturas_modelo.preparar_3d`, que lê o modelo e a vista 3D aberta) e o desenho do VTK sai noutra
linha, sem ler o modelo. Teste de tela, sem cálculo; oráculos: a imagem igual pixel a pixel à de `imagem_3d` feita
toda na linha da interface (o desenho de antes), a linha em que o desenho roda e a guarda da miniatura."""
from __future__ import annotations

import threading

from estructo_ui.principal import miniaturas_modelo as mm


def _modelo():
    from tools.exemplo_3d import projeto_exemplo
    p = projeto_exemplo(recursos_recentes=False)
    return p, p.edificios[0]


def test_desenho_noutra_linha_igual_ao_da_linha_da_interface(qtbot):
    from unittest.mock import MagicMock

    from estructo import cena3d
    _p, e = _modelo()
    aberta = cena3d.Cena3D(MagicMock())
    aberta.carregar(e)
    for escuro in (False, True):
        for pronta in (None, aberta):
            referencia = mm.imagem_3d(e, escuro, cena_pronta=pronta)
            assert referencia is not None and not referencia.isNull()
            desenho = mm.preparar_3d(e, escuro, cena_pronta=pronta)
            saida = {}
            linha = threading.Thread(target=lambda: saida.setdefault("img", desenho()))
            linha.start()
            linha.join()
            assert saida["img"] == referencia


def test_desenho_nao_le_o_modelo(qtbot, monkeypatch):
    """Depois de montada, a cena da miniatura só guarda um retrato dos pavimentos (id e cota): o modelo pode mudar na
    linha da interface enquanto o desenho roda."""
    from unittest.mock import MagicMock

    from estructo import cena3d
    _p, e = _modelo()
    aberta = cena3d.Cena3D(MagicMock())
    aberta.carregar(e)
    referencia = mm.imagem_3d(e, cena_pronta=aberta)
    cenas = []
    original = mm._desenhar_3d
    monkeypatch.setattr(mm, "_desenhar_3d", lambda janela, r, cena: (cenas.append(cena), original(janela, r, cena))[1])
    desenho = mm.preparar_3d(e, cena_pronta=aberta)
    assert cenas == []                                   # nada desenhado ainda
    e.pavimentos[0].nome = "mudou no meio"               # o usuário edita na linha da interface
    assert desenho() == referencia
    retrato = cenas[0].edificio
    assert retrato is not e and isinstance(retrato, mm._RetratoDoEdificio)
    assert [(p.id, p.cota) for p in retrato.pavimentos] == [(p.id, p.cota) for p in e.pavimentos]


def test_salvar_refaz_a_miniatura_3d_noutra_linha(qtbot, tmp_path, monkeypatch):
    from PySide6.QtCore import QSettings

    from estructo.modelo import comandos as cm
    from estructo_ui import preferencias as pref
    from estructo_ui.janela_principal import JanelaPrincipal
    p, e = _modelo()
    c = QSettings(str(tmp_path / "u.ini"), QSettings.Format.IniFormat)
    pref.gravar(c, pref.Preferencias(pasta_recuperacao=str(tmp_path / "rec")))
    j = JanelaPrincipal(c)
    qtbot.addWidget(j)
    j.show()
    j.definir_projeto(p, str(tmp_path / "obra.estr"))
    chave = mm.chave_edificio(e.id)
    qtbot.waitUntil(lambda: j.miniaturas_modelo().obter_imagem(chave) is not None
                    and getattr(j, "_desenho_3d", None) is None and not j._miniaturas_pedidas, timeout=20000)
    linhas = []
    original = mm._desenhar_3d
    monkeypatch.setattr(mm, "_desenhar_3d", lambda *a: (linhas.append(threading.current_thread().name),
                                                       original(*a))[1])
    antes = j.miniaturas_modelo().obter_imagem(chave)
    assert j._executar_dominio(cm.mover(e, [e.pilares[0].id], 0.5, 0.0))
    assert j.salvar_projeto()
    qtbot.waitUntil(lambda: bool(linhas) and getattr(j, "_desenho_3d", None) is None and not j._miniaturas_pedidas,
                    timeout=20000)
    assert linhas == ["miniatura-3d"]                    # o desenho do VTK saiu da linha da interface
    depois = j.miniaturas_modelo().obter_imagem(chave)
    assert depois is not None and depois is not antes    # guardada a nova
    vista = next(v.cena for v in j._vistas_3d() if v.cena.edificio is e)
    assert depois == mm.imagem_3d(e, j.vista_principal.fundo_escuro, cena_pronta=vista)
    assert (mm.MiniaturasModelo.pasta_do_projeto(str(tmp_path / "obra.estr")) / f"{chave}.png").is_file()
    j.close()


def test_desenho_de_outro_projeto_e_descartado(qtbot):
    """Projeto trocado enquanto o 3D é desenhado: a imagem do anterior não entra nas miniaturas do novo; fechar a
    janela espera a linha do desenho."""
    import pytest

    from estructo_ui.janela_principal import JanelaPrincipal
    p, e = _modelo()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    j.definir_projeto(p)
    qtbot.waitUntil(lambda: getattr(j, "_desenho_3d", None) is None and not j._miniaturas_pedidas, timeout=20000)
    evento = threading.Event()
    original = mm._desenhar_3d
    guardadas = []

    def lento(*a):
        evento.wait(10)
        return original(*a)
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(mm, "_desenhar_3d", lento)
        j._miniaturas_pedidas.append(("edificio", e.id))
        j._desenhar_miniatura_pedida()
        d = j._desenho_3d
        assert d is not None and d.linha.is_alive()
        q, _outro = _modelo()
        j.definir_projeto(q)                             # outro projeto, com o desenho do anterior em curso
        mp.setattr(j, "_guardar_miniatura", lambda origem, img: guardadas.append(origem))
        evento.set()
        d.linha.join()
        j._concluir_desenho_3d()
        assert d.imagem is not None and guardadas == []  # desenhou, mas era do projeto anterior
        j._miniaturas_pedidas.append(("edificio", q.edificios[0].id))
        j._desenhar_miniatura_pedida()                    # um novo em curso: fechar a janela espera por ele
        d = j._desenho_3d
        assert d is not None
        j.close()
        assert not d.linha.is_alive() and getattr(j, "_desenho_3d", None) is None
