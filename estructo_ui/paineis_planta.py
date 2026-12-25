"""PRE.8: o comando «Laje alveolar» da janela principal: escolhe o painel, depois as lajes na planta. A alteração passa pelo
comando de domínio `alveolares.distribuir_nas_lajes`."""
from __future__ import annotations

import json
from dataclasses import asdict

from estructo.modelo import alveolares as al
from estructo.modelo.elementos import SecaoPainel
from estructo_ui.enchimentos_planta import _criterio

ROTULO = "Laje alveolar"
CHAVE_SECOES = "alveolares/secoes_usuario"            # QSettings: as seções próprias (JSON)


def secoes_do_usuario() -> list[SecaoPainel]:
    from estructo_ui.janela_principal import configuracoes_do_usuario
    try:
        dados = json.loads(str(configuracoes_do_usuario().value(CHAVE_SECOES, "[]")))
        secoes = [SecaoPainel(d["nome"], d["fabricante"], [tuple(q) for q in d["contorno"]],
                              [[tuple(q) for q in a] for a in d["alveolos"]]) for d in dados]
    except (ValueError, TypeError, KeyError):
        return []
    return [s for s in secoes if not al.problemas_da_secao(s)]


def gravar_secoes(secoes) -> None:
    from estructo_ui.janela_principal import configuracoes_do_usuario
    configuracoes_do_usuario().setValue(CHAVE_SECOES, json.dumps([asdict(s) for s in secoes], ensure_ascii=False))


def abrir(janela) -> bool:
    """Ribbon › Lajes › Laje alveolar."""
    from PySide6.QtWidgets import QDialog

    from estructo.modelo.pre_moldado import e_pre_moldado
    from estructo.tqs import secoes_lajes
    from estructo_ui.janelas.paineis_alveolares import JanelaPaineis
    e = janela._edificio_de_trabalho()
    if e is None or not e_pre_moldado(e):
        janela.statusBar().showMessage("A laje alveolar só entra no edifício pré-moldado (Dados do edifício › Tipo de estrutura)", 6000)
        return False
    secoes, avisos = secoes_lajes.catalogo(str(_criterio(janela, "lajes_enchimento_pasta_tqs")))
    padrao = al.CriteriosPaineis(**{campo: float(_criterio(janela, chave)) for campo, chave in al.CHAVES.items()})
    dialogo = JanelaPaineis(secoes, secoes_do_usuario(), avisos, float(_criterio(janela, "pre_moldados_alveolar_capa")), padrao,
                            getattr(janela, "_painel_alveolar", None), janela)
    janela._dialogo_paineis = dialogo                 # para os testes e as capturas
    resposta = dialogo.exec()
    gravar_secoes(dialogo.proprias)
    if resposta != QDialog.DialogCode.Accepted or dialogo.escolha() is None:
        return False
    janela._painel_alveolar = dialogo.escolha()
    return iniciar(janela)


def iniciar(janela) -> bool:
    planta = janela._planta_de_trabalho()
    if planta is None:
        janela.statusBar().showMessage("Abra o modelador na planta para lançar a laje alveolar", 4000)
        return False
    planta.iniciar_enchimento(sorted(getattr(janela, "_selecao_3d", ()) or ()), ROTULO)
    janela._ultimo_comando = "lajes.alveolar"
    janela.statusBar().showMessage(f"Laje alveolar {janela._painel_alveolar[0].nome}: clique as lajes; Enter ou botão direito "
                                   "distribui, Esc cancela", 8000)
    return True


def distribuir(janela, planta, lajes) -> bool:
    from estructo.modelo import comandos as cm
    if planta.edificio is None or not lajes or getattr(janela, "_painel_alveolar", None) is None:
        return False
    try:
        dif = al.distribuir_nas_lajes(planta.edificio, lajes, *janela._painel_alveolar)
    except (cm.ComandoRecusado, ValueError) as recusa:
        janela.statusBar().showMessage(f"Não foi possível distribuir: {recusa}", 8000)
        return False
    ok = janela._executar_dominio(dif)
    janela._selecionar_do_3d(frozenset())
    if ok:
        total = sum(len(x.depois.nervura.paineis) for x in dif.alterados)
        janela.statusBar().showMessage(f"{total} painéis distribuídos; Ctrl+Z desfaz", 6000)
    return ok
