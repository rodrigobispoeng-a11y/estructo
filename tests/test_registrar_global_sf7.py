"""SF.7: o fim do global grava no edifício que ele foi processado, e a janela Processar mostra o estado certo.

Oráculo: a situação e os motivos esperados escritos à mão para cada caso (o cálculo é o dos motores já validados; aqui
só se confere o que fica registrado).
"""
from __future__ import annotations

import pytest
from test_fatia_pilar_2 import caso as caso_com_sapatas

from estructo import execucao_global as eg
from estructo import processamento as prc
from estructo.modelo import comandos as cmd
from estructo.modelo import invalidacao as inv
from estructo.modelo.elementos import FuroViga
from estructo.processamento import CHAVES, ESFORCOS_E_ARMADURAS, GLOBAL, PAVIMENTO, montar_plano
from tests.test_folhas_desatualizadas_sf1 import _marcadas, ctx  # noqa: F401

ESFORCOS = {"formas", "grelhas", "portico"}


def _caso():
    proj, ed = caso_com_sapatas()
    for s in ed.pavimentos[0].sapatas:
        s.profundidade = 0.60
        s.tensao_admissivel = 200.0
    return proj, ed


def _resultado(ed, grupos, detalhar=True):
    r = eg.ResultadoGlobal(eg.passos_do_plano(ed, grupos, detalhar))
    if eg.DETALHAR in r.passos:
        r.detalhes, r.tipos_detalhados = [], eg.tipos_a_detalhar(grupos)
    return r


def _em_dia(proj, ed):
    return prc.grupos_em_dia(ed, ed.processamento, proj.criterios)


def test_global_completo_registra_e_o_plano_fica_em_dia():
    proj, ed = _caso()
    assert eg.registrar(proj, ed, ESFORCOS_E_ARMADURAS, _resultado(ed, ESFORCOS_E_ARMADURAS)) is True
    assert _em_dia(proj, ed) == set(ESFORCOS_E_ARMADURAS)
    motivos = {i.chave: i.motivo for i in montar_plano(ed, ed.processamento, GLOBAL, CHAVES, "", proj.criterios).itens}
    assert all(motivos[c] == f"em dia (processado em {ed.processamento.data})" for c in ESFORCOS_E_ARMADURAS)
    assert motivos["outros"] == "ainda sem execução" and motivos["metalicas"] == "sem barra em perfil de aço"
    assert motivos["incendio"] == "refeita a cada processamento"
    assert montar_plano(ed, ed.processamento, PAVIMENTO, CHAVES, ed.pavimentos[0].id, proj.criterios).pode_rodar
    # o mesmo global de novo não muda o registro (não pede salvar)
    assert eg.registrar(proj, ed, ESFORCOS_E_ARMADURAS, _resultado(ed, ESFORCOS_E_ARMADURAS)) is False


@pytest.mark.parametrize("estragar", [
    lambda r, ed: setattr(r, "cancelado", True),
    lambda r, ed: r.erros.update({eg.PORTICO: "mecanismo"}),
    lambda r, ed: r.erros_vigas.update({ed.pavimentos[0].id: "nó solto"}),
    lambda r, ed: setattr(r, "passos", (eg.PORTICO, eg.PILARES)),          # as grelhas não foram escolhidas
])
def test_global_incompleto_nao_registra(estragar):
    proj, ed = _caso()
    r = _resultado(ed, ESFORCOS_E_ARMADURAS)
    estragar(r, ed)
    assert eg.registrar(proj, ed, ESFORCOS_E_ARMADURAS, r) is None
    assert not ed.processamento.existe


def test_dimensionar_registra_os_esforcos_e_nao_apaga_os_grupos_em_dia():
    proj, ed = _caso()
    eg.registrar(proj, ed, eg.DIMENSIONAR["vigas"], _resultado(ed, eg.DIMENSIONAR["vigas"], detalhar=False))
    assert _em_dia(proj, ed) == ESFORCOS
    eg.registrar(proj, ed, ESFORCOS_E_ARMADURAS, _resultado(ed, ESFORCOS_E_ARMADURAS))
    eg.registrar(proj, ed, eg.DIMENSIONAR["vigas"], _resultado(ed, eg.DIMENSIONAR["vigas"], detalhar=False))
    assert _em_dia(proj, ed) == set(ESFORCOS_E_ARMADURAS)
    # o modelo muda e só as vigas são dimensionadas: os esforços em dia, as armaduras não
    next(p for p in ed.pavimentos if p.vigas).vigas[0].h += 0.05
    assert _em_dia(proj, ed) == set()
    eg.registrar(proj, ed, eg.DIMENSIONAR["vigas"], _resultado(ed, eg.DIMENSIONAR["vigas"], detalhar=False))
    assert _em_dia(proj, ed) == ESFORCOS


def test_grupo_que_falhou_ou_detalhe_recusado_nao_fica_em_dia():
    proj, ed = _caso()
    eg.registrar(proj, ed, ESFORCOS_E_ARMADURAS, _resultado(ed, ESFORCOS_E_ARMADURAS))
    r = _resultado(ed, ESFORCOS_E_ARMADURAS)
    r.erros[eg.PILARES], r.tipos_com_falha = "falhou", ("puncao",)
    eg.registrar(proj, ed, ESFORCOS_E_ARMADURAS, r)
    assert _em_dia(proj, ed) == set(ESFORCOS_E_ARMADURAS) - {"pilares", "lajes"}
    proj, ed = _caso()
    r = _resultado(ed, ESFORCOS_E_ARMADURAS)
    r.detalhes_aplicados = False
    eg.registrar(proj, ed, ESFORCOS_E_ARMADURAS, r)
    assert _em_dia(proj, ed) == ESFORCOS


def test_furo_em_viga_deixa_os_esforcos_em_dia_e_as_armaduras_nao():
    """FA.3: o furo não pede outra grelha, mas a viga se verifica com ele (NBR 6118:2023, 13.2.5.1)."""
    proj, ed = _caso()
    eg.registrar(proj, ed, ESFORCOS_E_ARMADURAS, _resultado(ed, ESFORCOS_E_ARMADURAS))
    pav = next(p for p in ed.pavimentos if p.vigas)
    pav.furos_viga.append(FuroViga("F1", viga_id=pav.vigas[0].id))
    assert prc.plantas_alteradas(ed, ed.processamento, proj.criterios) == []
    assert _em_dia(proj, ed) == set()
    motivos = {i.chave: i.motivo for i in montar_plano(ed, ed.processamento, GLOBAL, CHAVES, "", proj.criterios).itens}
    assert motivos["vigas"] == "falta o detalhamento com o modelo de agora"


def test_dimensionar_nao_libera_a_folha_com_o_detalhe_antigo(ctx):  # noqa: F811
    """A folha de armação com a fôrma mudada espera o detalhamento, não só os esforços; e o detalhe ⚠ a segura."""
    proj, e, h, tipo = ctx
    h.executar(cmd.alterar(e, tipo.vigas[0].id, h=0.6))
    ids = {f.id for f in e.folhas}
    prc.registrar_global(e, e.processamento, 1, "", proj.criterios, grupos=tuple(ESFORCOS))
    assert not inv.global_obrigatorio(proj, e)
    assert inv.marcar_refeitas(proj, e, ids) == (["Formas — Tipo"], ["Vigas — Tipo"])
    prc.registrar_global(e, e.processamento, 1, "", proj.criterios)
    e.documentos[0].desatualizado = True
    assert inv.marcar_refeitas(proj, e, ids) == ([], ["Vigas — Tipo"])
    e.documentos[0].desatualizado = False
    assert inv.marcar_refeitas(proj, e, ids) == (["Vigas — Tipo"], []) and _marcadas(e) == []


def test_tela_processar_registra_pede_salvar_e_volta_do_arquivo(qtbot, tmp_path):
    from estructo.modelo import arquivo as arq
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.processamento import JanelaProcessamento
    proj, ed = _caso()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(proj)
    j._alteracoes_fora_das_pilhas = False
    r = j.processar_global(ESFORCOS_E_ARMADURAS, edificio=ed, detalhar=True)
    assert r.ok, (r.erros, r.erros_vigas)
    assert _em_dia(proj, ed) == set(ESFORCOS_E_ARMADURAS) and j.ha_alteracoes()
    caminho = tmp_path / "obra.estr"
    arq.salvar(proj, caminho)
    lido = arq.abrir(caminho)
    janela = JanelaProcessamento(lido.edificios[0], criterios=lido.criterios)
    qtbot.addWidget(janela)
    assert janela.tabela.item(0, 2).text() == f"em dia (processado em {ed.processamento.data})"
    assert "Esforços em dia" in janela.resumo.text()
    janela.botao_pavimento.setChecked(True)
    assert janela.barra.botao_aplicar.isEnabled() and janela.marcas["lajes"].isEnabled()   # G.9


def test_pavimento_so_com_pilares_roda(qtbot, monkeypatch):
    """Antes, sem «Vigas» marcado, o Processar do pavimento fechava a janela e nada rodava."""
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.processamento import JanelaProcessamento
    proj, ed = _caso()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(proj)
    monkeypatch.setattr(j, "consistencia_da_planta", lambda: ([], []))
    monkeypatch.setattr(j, "atualizar_central", lambda **k: None)
    pedidos = []
    monkeypatch.setattr(j, "processar_global", lambda grupos, *a, **k: pedidos.append(grupos))

    def aceitar(self):
        self.marcas["vigas"].setChecked(False)
        self.marcas["lajes"].setChecked(False)
        return 1
    monkeypatch.setattr(JanelaProcessamento, "exec", aceitar)
    j.processar(so_pavimento=True)
    assert pedidos == [("formas", "grelhas", "portico", "pilares")]


def test_detalhe_que_o_calculo_nao_deu_fica_marcado_e_segura_a_folha(ctx):  # noqa: F811
    """V1 muda de fôrma e o detalhamento sai sem ela (falha de um elemento, que vira aviso): o detalhe antigo fica ⚠ e a
    folha continua desatualizada, mesmo com o grupo processado. O da V2, sem mudança de fôrma, não é marcado."""
    from estructo.aplicacoes import detalhar as dt
    proj, e, h, tipo = ctx
    for d, v in zip(e.documentos, tipo.vigas):
        d.aplicacao = {"tipo": "viga", "viga_id": v.id, "objetos": []}
    h.executar(cmd.alterar(e, tipo.vigas[0].id, h=0.6))
    res = dt.detalhar(proj, e, ("vigas",), docs=[], avisos=["V1: não detalhada"])
    h.executar(res.diferenca)
    assert [d.desatualizado for d in e.documentos] == [True, False]
    prc.registrar_global(e, e.processamento, 1, "", proj.criterios)
    assert inv.marcar_refeitas(proj, e, {f.id for f in e.folhas}) == (["Formas — Tipo"], ["Vigas — Tipo"])


def test_desfazer_o_detalhamento_deixa_so_os_esforcos_em_dia(ctx):  # noqa: F811
    proj, e, h, tipo = ctx
    d = e.documentos[0]
    h.executar(cmd.alterar(e, d.id, escala=25))
    prc.registrar_global(e, e.processamento, 1, "", proj.criterios)
    h.desfazer()                                         # a edição de um detalhe não é o detalhamento do global
    assert _em_dia(proj, e) == set(CHAVES)
    dif = cmd.alterar(e, d.id, escala=20)
    h.executar(cmd.Diferenca(cmd.DETALHAR_ELEMENTOS, e.id, alterados=dif.alterados))
    h.desfazer()
    assert _em_dia(proj, e) == ESFORCOS and prc.plantas_alteradas(e, e.processamento, proj.criterios) == []


def test_limpar_os_desenhos_deixa_so_os_esforcos_em_dia():
    proj, ed = _caso()
    eg.registrar(proj, ed, ESFORCOS_E_ARMADURAS, _resultado(ed, ESFORCOS_E_ARMADURAS))
    assert prc.esquecer_detalhamento(ed.processamento) and not prc.esquecer_detalhamento(ed.processamento)
    assert _em_dia(proj, ed) == ESFORCOS
