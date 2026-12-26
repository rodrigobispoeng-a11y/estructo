"""IU.F159 (21/12/2026, desenho do 3D por comando): o relógio que colhe o recorte e as malhas da outra linha (MS.4) usa
o intervalo da situação de agora. Antes ele guardava o último intervalo usado: depois de colher 5 lotes (acima do
limite de 4) ficava em 100 ms, também para o recorte do comando seguinte, e o apagar viga do LAZER da OBRA-7 via o
recorte e as malhas chegarem ~0,1 s cada um depois de prontos. Oráculo (regra do próprio código, escrita aqui): até
`MUITOS_LOTES_NO_FUNDO` lotes à espera e sem a cena sendo montada, 15 ms; acima disso ou com a cena montando, 100 ms;
e o intervalo é escolhido de novo em cada partida do relógio, também na de `desenhar`."""
from __future__ import annotations

from tests.test_3d_depois_do_quadro_iu_f145 import _janela_com_3d, _quieto


def test_intervalo_pela_situacao_de_agora(qtbot, monkeypatch):
    janela, planta, vista, ed, tipo = _janela_com_3d(qtbot)
    _quieto(qtbot, janela, planta, vista)
    qtbot.waitUntil(lambda: not vista._quadro_pendente, timeout=3000)
    pendentes = [0]
    carga = [False]
    monkeypatch.setattr(vista.renderer, "malhas_pendentes", lambda: pendentes[0])
    monkeypatch.setattr(vista.renderer, "colher_malhas", lambda esperar=False: 0)
    monkeypatch.setattr(vista.renderer, "iniciar_malhas", lambda: None)
    monkeypatch.setattr(vista.cena, "carga_pendente", lambda: carga[0])
    monkeypatch.setattr(vista.cena, "recorte_pendente", lambda: carga[0])
    monkeypatch.setattr(vista.cena, "concluir_recorte", lambda esperar=False: False)
    limite = type(vista).MUITOS_LOTES_NO_FUNDO
    assert limite >= 5                       # os 5 lotes do apagar viga do LAZER ficam no relógio curto

    # muitos lotes a caminho (abrir o 3D): 100 ms
    pendentes[0] = limite + 1
    vista._relogio_malhas.stop()
    vista._colher_malhas()
    assert vista._relogio_malhas.isActive() and vista._relogio_malhas.interval() == 100

    # o comando seguinte, com 5 lotes: o relógio que `desenhar` liga não fica com os 100 ms de antes
    vista._relogio_malhas.stop()
    pendentes[0] = 5
    vista.desenhar()
    assert vista._relogio_malhas.isActive() and vista._relogio_malhas.interval() == vista.FUNDO_DO_COMANDO_MS
    vista._relogio_malhas.stop()
    vista._colher_malhas()
    assert vista._relogio_malhas.interval() == vista.FUNDO_DO_COMANDO_MS

    # cena sendo montada noutra linha: 100 ms, com poucos lotes
    vista._relogio_malhas.stop()
    pendentes[0] = 0
    carga[0] = True
    vista._colher_malhas()
    assert vista._relogio_malhas.isActive() and vista._relogio_malhas.interval() == 100
    vista._relogio_malhas.stop()
    carga[0] = False
