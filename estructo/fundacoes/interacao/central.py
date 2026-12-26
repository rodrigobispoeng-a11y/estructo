"""SE.10: os avisos da bacia de recalques do edifício na Central. São de serviço: avisam e não recusam o detalhe (D-1290). Sem Qt."""
from __future__ import annotations

from estructo.fundacoes.interacao import bacia as ba
from estructo.fundacoes.interacao import fundacoes_rasas
from estructo.unidades import formatar_numero as _n


def avisos_de_recalques(projeto, edificio, modelo) -> list:
    """`modelo`: o `ModeloConjunto` → a lista da Central. Os pares vão pelo pilar que mais recalca, um aviso por pilar, com o pior vizinho. O
    par dentro do mesmo radier fica com os avisos do radier, a não ser com outra fundação no edifício, que eles não contam."""
    from estructo import avisos as av
    saida = []
    if modelo is None:
        return saida
    pavimentos = {f.id: pav.id for pav in edificio.pavimentos for f in (*(getattr(pav, "blocos", ()) or ()), *(getattr(pav, "sapatas", ()) or ()),
                                                                 *(getattr(pav, "tubuloes", ()) or ()))}
    pavimentos |= {r.id: r.pavimento_id for r in modelo.rasas.radiers} | {a.id: a.pavimento_id for a in modelo.rasas.apoios}

    def por(codigo, texto, elemento, ponto=None):
        saida.append(av.Aviso(codigo, av.AVISO, texto, elemento, av.RECALQUES, pavimentos.get(elemento), ponto))
    for ident, nome, motivo in modelo.rasas.fora:
        por("REC-04", f"{nome}: fora da bacia de recalques ({motivo}).", ident)
    nomes = {b.id: (b.nome, tipo) for pav in edificio.pavimentos for lista, tipo in (("blocos", "bloco"), ("tubuloes", "tubulão")) for b in getattr(pav, lista, ()) or ()}
    for ident, motivo in modelo.fora:
        nome, tipo = nomes.get(ident, ("Bloco", "bloco"))
        por("REC-04", f"{nome}: fora da bacia de recalques ({motivo.rstrip('.').removeprefix(f'{tipo} {nome}: ')}).", ident)
    try:
        b = ba.dos_pilares(modelo)
    except ValueError:                                              # sem fundação com molas ou sem combinação característica
        return saida
    for ident, texto in ba.radiers_sem_interacao(modelo):
        por("REC-05", f"{texto}.", ident)
    por_id = {p.ponto.pilar_id: p.ponto for p in b.pilares}
    for codigo, falha, texto in (
            ("REC-01", lambda d: not d.distorcao.ok, lambda d: f"distorção angular 1/{_n(d.distorcao.um_sobre, 0)}, acima do limite 1/{_n(1.0 / d.distorcao.limite, 0)}"),
            ("REC-02", lambda d: not d.ok_diferencial,
             lambda d: f"recalque diferencial de {_n(1000.0 * d.distorcao.dw, 1)} mm, acima do limite de {_n(1000.0 * d.diferencial_limite, 0)} mm")):
        por_pilar: dict[str, list] = {}
        for d in sorted((d for d in b.distorcoes if falha(d)), key=lambda d: -(d.distorcao.beta if codigo == "REC-01" else d.distorcao.dw)):
            lados = por_id[d.distorcao.a], por_id[d.distorcao.b]
            if ba.radier_com_vizinhas(modelo) or not (lados[0].tipo == fundacoes_rasas.RADIER and lados[0].elemento_id == lados[1].elemento_id):
                por_pilar.setdefault(max(lados, key=lambda p: p.w).pilar_id, []).append(d)
        for pilar, ds in por_pilar.items():
            p, resto = por_id[pilar], len(ds) - 1
            mais = f"; e com mais {resto} " + ("vizinho" if resto == 1 else "vizinhos") if resto else ""
            por(codigo, f"{ds[0].a} e {ds[0].b}: {texto(ds[0])} (combinação {ds[0].combinacao}){mais}.", p.elemento_id, (p.x, p.y))
    for p in b.pilares:
        if not p.ok:
            por("REC-03", f"{p.ponto.elemento}: recalque de {_n(1000.0 * p.ponto.w, 1)} mm no pilar {p.ponto.nome}, acima do limite de "
                f"{_n(1000.0 * p.limite, 0)} mm (combinação {p.combinacao}).", p.ponto.elemento_id, (p.ponto.x, p.ponto.y))
    return saida


__all__ = ["avisos_de_recalques"]
