"""Apoio dos testes depois das regras de consistência C-03 e C-04 (10/11/2026): viga e laje lançadas num lugar vazio
do edifício de exemplo precisam de apoio. `pilares_em` cria pilares 20 × 40 (padrão) nos pontos dados, do primeiro
pavimento ao penúltimo, como o pilar novo do painel."""
from estructo.modelo import elementos as el


def pilares_em(edificio, *pontos):
    plantas = sorted(edificio.pavimentos, key=lambda p: p.cota)
    criados = []
    for k, (x, y) in enumerate(pontos, start=1):
        p = el.Pilar(f"PT{len(edificio.pilares) + 1}", x=x, y=y, nasce_pavimento_id=plantas[0].id,
                     morre_pavimento_id=(plantas[-2] if len(plantas) > 1 else plantas[0]).id)
        el.sincronizar_lances(edificio, p)
        edificio.pilares.append(p)
        criados.append(p)
    return criados
