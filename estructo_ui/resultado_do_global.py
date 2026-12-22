"""RR.10 (15/12/2026, OBRA-3): resultados do último processamento global reaproveitados pelas janelas de consulta.

Pedido do Eng. Rodrigo (15/12 04h02 UTC): com o global feito e nada mudado no modelo, nenhuma janela pede de novo a
grelha, os esforços ou o pórtico. Antes, o visualizador de grelha, o de esforços (grelha do pavimento), as faixas
das lajes e a ação do editor de protendidas resolviam a grelha do pavimento de novo, e a planta de cargas resolvia o
pórtico inteiro (com a janela de andamento), logo depois do global.

As grelhas vêm de `_grelhas_do_global` da janela principal (a do global desta sessão, ou a guardada em disco de um
global com o modelo igual ao de agora, GD.9), que confere as assinaturas do modelo (D-16): uma planta mudada muda as
cargas das de baixo e todas voltam a se resolver, como antes. Sem a janela principal (teste, ferramenta isolada),
None: quem chama resolve como antes."""
from __future__ import annotations


def janela_principal(projeto, perto=None):
    """A janela que guarda o resultado do global (`_grelhas_do_global`) deste projeto: subindo pelos pais de `perto`
    e, sem ela, entre as janelas de topo do aplicativo; None sem nenhuma."""
    p = perto
    while p is not None:
        if hasattr(p, "_grelhas_do_global"):
            return p if getattr(p, "projeto", None) is projeto else None
        p = p.parent() if hasattr(p, "parent") else None
    try:
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance()
        janelas = app.topLevelWidgets() if app is not None else []
    except Exception:                    # noqa: BLE001 (sem Qt: sem janela)
        return None
    for j in janelas:
        if hasattr(j, "_grelhas_do_global") and getattr(j, "projeto", None) is projeto:
            return j
    return None


def grelha_do_global(projeto, edificio, pavimento_id: str, perto=None):
    """O `ProcessamentoGrelha` do pavimento resolvido pelo último global, com o modelo igual ao do fim dele; None sem
    ele (quem chama resolve a grelha como antes). É a mesma grelha das vigas, dos textos das lajes (GD.5) e do
    Diagrama do detalhamento de lajes (RR.1). Não alterar o objeto devolvido (é o do global): copiar antes."""
    if edificio is None or not pavimento_id:
        return None
    j = janela_principal(projeto, perto)
    if j is None:
        return None
    try:
        grelhas = j._grelhas_do_global(edificio)
    except Exception:                    # noqa: BLE001 (sem a grelha guardada, resolve como antes)
        return None
    return (grelhas or {}).get(pavimento_id)
