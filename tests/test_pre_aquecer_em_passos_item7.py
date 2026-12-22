"""Item 7 do 3º ranking de desempenho (13/12/2026): o pré-aquecimento das cenas dos outros pavimentos (M2b2) anda em
passos curtos e devolve a vez à tela entre um passo e outro (OBRA-7: um pavimento parava a tela 0,1–1,3 s de uma vez).

Oráculo: a planta do pavimento desenhada inteira numa vista nova (o caminho de sempre, `_conferir` do M2b), depois de
a cena ter sido montada fora da tela passo a passo; e o retrato do pavimento à vista (MS.2), que não muda entre um
passo e outro. O redesenho de uma vez (comando, troca de pavimento) esgota o mesmo gerador: os testes do MS.2, do M3 e
do M2b continuam valendo para ele."""
from __future__ import annotations

from tests.test_cena_por_pavimento_m2b import _conferir, _pavimentos, _vista, obra  # noqa: F401 (fixture)
from tests.test_planta_por_partes_ms2 import _retrato


def _montar_em_passos(vista, alvo, conferir_a_vista=None) -> int:
    em_curso = vista._comecar_pre_aquecimento(alvo)
    passos = 0
    while not vista._passo_do_pre_aquecimento(em_curso, 0.0):     # um passo por vez
        passos += 1
        if conferir_a_vista is not None:
            conferir_a_vista(passos)
    assert em_curso["feita"]
    return passos


def test_montada_em_passos_igual_a_desenhada_inteira_e_a_vista_parada(qtbot, obra):  # noqa: F811
    ed = obra.edificios[0]
    a, b, _c = _pavimentos(ed)
    vista = _vista(qtbot, ed, a.id)
    pilar = next(p for p in ed.pilares if any(f.elemento_id == p.id and f.camada == "ativo" for f in vista.figuras))
    vista.selecionar(frozenset([pilar.id]))
    antes, cena, selecao, figuras, itens = _retrato(vista), vista.cena, vista.selecao, vista.figuras, vista.itens

    def mesma_vista(passo):
        assert vista.cena is cena and vista.selecao == selecao and vista.pavimento_ativo == a.id, passo
        assert vista.figuras is figuras and vista.itens is itens and vista.grip.scene() is cena, passo
        if passo % 25 == 0:
            assert _retrato(vista) == antes, passo

    assert _montar_em_passos(vista, b.id, mesma_vista) > 20
    assert _retrato(vista) == antes
    _conferir(qtbot, vista, "A depois do pré-aquecimento em passos")
    vista.definir_pavimento(b.id)
    assert vista.ultima_troca == "rapida"
    _conferir(qtbot, vista, "B montada em passos")


def test_comando_no_meio_larga_a_montagem(qtbot, obra):  # noqa: F811
    from estructo.modelo import comandos as cm
    ed = obra.edificios[0]
    a, b, _c = _pavimentos(ed)
    vista = _vista(qtbot, ed, a.id)
    em_curso = vista._comecar_pre_aquecimento(b.id)
    for _ in range(5):
        assert not vista._passo_do_pre_aquecimento(em_curso, 0.0)
    cena_montada = em_curso["cena"]
    h = cm.Historico(obra)
    viga = b.vigas[len(b.vigas) // 2]
    vista.aplicar(h.executar(cm.mover(ed, [viga.id], 0.0, 0.03)))      # comando no meio da montagem de B
    assert not vista._pre_aquecimento_vale(em_curso)
    vista._largar_pre_aquecimento()
    assert vista._pre_aquecimento is None and not cena_montada.items()
    assert b.id not in (vista._cenas_guardadas or {})
    _montar_em_passos(vista, b.id)
    vista.definir_pavimento(b.id)
    _conferir(qtbot, vista, "B montada de novo depois do comando")
    vista.aplicar(h.desfazer())


def test_entrada_do_usuario_pausa_e_a_parada_retoma(qtbot, obra, monkeypatch):  # noqa: F811
    from estructo_ui.planta import cenas
    ed = obra.edificios[0]
    a, b, _c = _pavimentos(ed)
    vista = _vista(qtbot, ed, a.id)
    parada = [True]
    monkeypatch.setattr(type(vista), "_maquina_parada", lambda self: parada[0])
    monkeypatch.setattr(cenas, "PASSO_PRE_AQUECER_MS", 0.0)
    monkeypatch.setattr(vista, "proximo_a_pre_aquecer", lambda: b.id)
    vista._volta_do_pre_aquecimento()                     # um passo e pede a vez de novo
    em_curso = vista._pre_aquecimento
    assert em_curso is not None and not em_curso["feita"]
    gerador = em_curso["gerador"]
    parada[0] = False                                     # o usuário mexeu: nada anda
    vista._continuar_pre_aquecimento()
    vista._volta_do_pre_aquecimento()
    assert vista._pre_aquecimento is em_curso and em_curso["gerador"] is gerador
    parada[0] = True                                      # parou de novo: a mesma montagem continua até o fim
    qtbot.waitUntil(lambda: vista._pre_aquecimento is None, timeout=30_000)
    assert em_curso["feita"] and b.id in vista._cenas_guardadas


# --- miniatura da planta do Início em passos -------------------------------------------------------------------------

def _janela_com_projeto(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    from tools.exemplo_3d import projeto_exemplo
    p = projeto_exemplo(recursos_recentes=False)
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    j.definir_projeto(p)
    return j, p.edificios[0]


def test_miniatura_da_planta_em_passos_igual_a_de_uma_vez(qtbot, monkeypatch):
    """A imagem montada aos poucos (um passo por volta do laço) é a mesma de `imagem_planta` de uma vez."""
    from estructo_ui.principal import miniaturas_modelo as mm
    j, e = _janela_com_projeto(qtbot)
    pav = e.pavimentos[0]
    escuro = j.vista_principal.fundo_escuro
    de_uma_vez = mm.imagem_planta(e, pav.id, escuro)
    monkeypatch.setattr(type(j), "PASSO_MINIATURA_PLANTA_MS", 0.0)
    monkeypatch.setattr(type(j), "_plantas_podem_ser_desenhadas", lambda self: True)
    voltas = []
    andar = type(j)._andar_planta_em_passos
    monkeypatch.setattr(type(j), "_andar_planta_em_passos", lambda self: (voltas.append(1), andar(self)))
    chave = mm.chave_pavimento(e.id, pav.id)
    j.pedir_miniatura(("pavimento", e.id, pav.id), refazer=True)
    qtbot.waitUntil(lambda: j._planta_em_passos is None and ("pavimento", e.id, pav.id) in j._miniaturas_feitas,
                    timeout=20000)
    assert len(voltas) > 5                                 # andou em várias voltas do laço de eventos
    img = j.miniaturas_modelo().obter_imagem(chave)
    assert img is not None and img.convertToFormat(de_uma_vez.format()) == de_uma_vez
    j.close()


def test_miniatura_da_planta_largada_se_o_modelo_muda(qtbot, monkeypatch):
    j, e = _janela_com_projeto(qtbot)
    pav = e.pavimentos[0]
    monkeypatch.setattr(type(j), "PASSO_MINIATURA_PLANTA_MS", 0.0)
    monkeypatch.setattr(type(j), "_plantas_podem_ser_desenhadas", lambda self: True)
    marca = [0]
    monkeypatch.setattr(type(j), "_marca_da_miniatura", lambda self: marca[0])
    j.pedir_miniatura(("pavimento", e.id, pav.id), refazer=True)
    qtbot.waitUntil(lambda: getattr(j, "_planta_em_passos", None) is not None, timeout=5000)
    gerador = j._planta_em_passos["gerador"]
    marca[0] = 1                                           # um comando no meio
    qtbot.waitUntil(lambda: j._planta_em_passos is None or j._planta_em_passos["gerador"] is not gerador,
                    timeout=5000)
    assert gerador.gi_frame is None                        # o desenho velho foi largado (gerador fechado)
    qtbot.waitUntil(lambda: ("pavimento", e.id, pav.id) in j._miniaturas_feitas and j._planta_em_passos is None,
                    timeout=20000)
    j.close()
