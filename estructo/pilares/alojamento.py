"""«Escolher alojamento» do editor de armaduras do pilar (pedido do Eng. Rodrigo, 23/11/2026). Sem Qt.

Para o lance, os arranjos do catálogo (`arranjos.catalogo_retangular`: bitolas, barras por face, espaçamento livre da
18.4.2.2) que passam em TODA a verificação do dimensionamento, não só na área de aço: o detalhamento (U.10a: espaçamentos,
As,mín e As,máx da 17.3.5.3, φ ≥ 10 mm e ≥ b/8 da 18.4.2.1, barra nos cantos), a flexo-compressão oblíqua em todas
as seções do lance com a 2ª ordem (U.9c, que depende da armadura no N-M-1/r) e o estribo do lance. Ex.: 4 ø20 pode
trocar por 8 ø16 se as 8 barras resistem aos esforços solicitantes com a disposição delas.

A escolha fica no pilar (`Pilar.alojamentos`, por lance) e o dimensionamento passa a aceitar só aquele arranjo no lance
(`aceita`); se ele deixar de atender (esforços mudaram), o lance não dimensiona e o erro aparece na Central.
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.pilares.arranjos import ArranjoRetangular

MAXIMO = 8                           # alternativas listadas por lance


def como_dict(arr: ArranjoRetangular) -> dict:
    return {"nx": arr.nx, "ny": arr.ny, "bitola": arr.bitola_mm, "bitola_canto": arr.bitola_canto_mm}


def de_dict(d: dict) -> ArranjoRetangular:
    return ArranjoRetangular(int(d["nx"]), int(d["ny"]), float(d["bitola"]),
                             None if d.get("bitola_canto") is None else float(d["bitola_canto"]))


def tem_escolha(pilar, lance_id: str) -> bool:
    return lance_id in (getattr(pilar, "alojamentos", None) or {})


def aceita_do_pilar(pilar, lance_id: str, restricao=None):
    """O filtro do dimensionamento do lance com o alojamento escolhido (composto com `restricao`, da uniformização);
    None sem escolha nem restrição."""
    d = (getattr(pilar, "alojamentos", None) or {}).get(lance_id)
    if d is None:
        return restricao
    fixo = de_dict(d)

    def aceita(arr):
        if arr != fixo:
            return "alojamento escolhido no editor de armaduras"
        return restricao(arr) if restricao is not None else None
    return aceita


@dataclass(frozen=True)
class Alternativa:
    arranjo: ArranjoRetangular
    aproveitamento: float             # máximo das seções verificadas do lance (≤ 1 atende)
    area_cm2: float
    resultado: object                 # calculadora.ResultadoPilar

    @property
    def texto(self) -> str:
        return (f"{self.arranjo.descricao()} — As = {self.area_cm2:.2f} cm², aproveitamento "
                f"{self.aproveitamento * 100:.0f} %").replace(".", ",")


def alternativas(edificio, pilar, lance_id: str, esforcos, *, opcoes=None, metodo=None,
                 maximo: int = MAXIMO) -> list[Alternativa]:
    """Os arranjos que atendem ao lance, na ordem em que o dimensionamento os escolheria (até `maximo`). Cada um sai de um dimensionamento
    completo do lance (`dimensionar_lance_do_modelo`) que só aceita os arranjos ainda não listados nem recusados."""
    from estructo.pilares.dimensionamento import dimensionar_lance_do_modelo
    es = [e for e in esforcos if e.pilar == pilar.id and e.lance == lance_id]
    if not es:
        raise ValueError(f"{pilar.nome}: lance {lance_id} sem esforços; dimensione os pilares antes")
    sem_escolha = _sem_alojamento(pilar, lance_id)
    vistos: set = set()
    saida: list[Alternativa] = []
    while len(saida) < maximo:
        def aceita(arr):
            return "já visto" if arr in vistos else None
        try:
            r = dimensionar_lance_do_modelo(edificio, sem_escolha, lance_id, es, opcoes=opcoes,
                                            metodo=metodo, restricao=aceita)
        except ValueError:                     # SemArranjo: o catálogo acabou
            break
        arr = r.escolha.arranjo
        vistos.add(arr)
        vistos.update(a for a, _m in r.escolha.recusados)
        if not isinstance(arr, ArranjoRetangular):
            break                              # só a seção retangular troca o alojamento nesta fatia
        aprov = max(v.aproveitamento for v in r.escolha.resultado.verificadas)
        if r.ok:
            saida.append(Alternativa(arr, aprov, arr.area * 1e4, r))
    return saida


def _sem_alojamento(pilar, lance_id):
    import copy
    p = copy.copy(pilar)
    p.alojamentos = {k: v for k, v in (getattr(pilar, "alojamentos", None) or {}).items() if k != lance_id}
    return p
