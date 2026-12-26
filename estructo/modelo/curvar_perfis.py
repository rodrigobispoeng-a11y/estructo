"""O comando «Curvar perfil» (AS.4c): a flecha ou o raio das barras escolhidas. Sem Qt."""
from __future__ import annotations

from dataclasses import replace

from estructo.modelo import arcos
from estructo.modelo import barras_metalicas as bm


def barras(edificio, ids) -> list[bm.BarraMetalica]:
    """As barras de `ids`; a viga e o pilar do pavimento não se curvam (D-3507)."""
    ids = set(ids)
    return [b for b in edificio.barras_metalicas if b.id in ids]


def curvar(edificio, ids, flecha: float | None = None, raio: float | None = None, curva_para: str | None = None):
    """Comando: as barras de `ids` ganham a `flecha` (m, zero as endireita) ou o `raio` (m, da linha de cálculo), para o lado dado. Sem lado, cada
    uma mantém o seu."""
    from estructo.modelo import comandos as cm
    from estructo.modelo import conjuntos_metalicos as cj
    escolhidas = barras(edificio, ids)
    if not escolhidas:
        raise cm.ComandoRecusado("selecione barras de aço; a viga e o pilar do pavimento são sempre retos")
    if flecha is not None and raio is not None:
        raise cm.ComandoRecusado("dê a flecha ou o raio, não os dois")
    if curva_para is not None and curva_para not in bm.LADOS_DA_CURVA:
        raise cm.ComandoRecusado(f"lado da curva desconhecido: {curva_para}")
    alterados = []
    for b in escolhidas:
        if cj.da_barra(edificio, b.id) is not None:
            raise cm.ComandoRecusado(f"{b.nome}: a macro define a barra; solte as barras dela antes")
        if macro := next((c for c in edificio.conjuntos_metalicos if b.id in c.base), None):
            raise cm.ComandoRecusado(f"{b.nome}: {macro.nome} se apoia nela em linha reta; apague a macro ou solte as barras dela antes")
        mudam = {} if curva_para is None else {"curva_para": curva_para}
        if raio is not None:
            try:
                mudam["flecha"] = round(arcos.flecha_do_raio(b.comprimento, raio), 9)
            except ValueError as erro:
                raise cm.ComandoRecusado(f"{b.nome}: {erro}") from None
        elif flecha is not None:
            mudam["flecha"] = flecha
        if texto := bm.erro_da_curva(replace(b, **mudam)):
            raise cm.ComandoRecusado(f"{b.nome}: {texto.rstrip('.')}")
        mudam = {c: v for c, v in mudam.items() if getattr(b, c) != v}
        if mudam:
            alterados += cm.alterar(edificio, b.id, **mudam).alterados
    nome = escolhidas[0].nome if len(escolhidas) == 1 else f"{len(escolhidas)} barras"
    return cm.Diferenca(f"Endireitar {nome}" if flecha == 0 else f"Curvar {nome}", edificio.id, alterados=tuple(alterados))
