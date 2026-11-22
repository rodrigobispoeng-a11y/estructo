"""Exemplo dos memoriais de referência fornecidos (pilar 50 × 20 cm, laje h = 18 cm, d = 15 cm)."""

from estructo.puncao.calcpunc import calculo as calc
from estructo.puncao.calcpunc import parametros as pm

CASOS_REFERENCIA = {
    "interno": "interno",
    "borda_maior": "borda_superior",      # borda livre paralela ao lado de 50 cm
    "borda_menor": "borda_esquerda",      # borda livre paralela ao lado de 20 cm
    "canto": "canto_sup_esq",
}


def entrada_exemplo(posicao: str, criterios: pm.Criterios = pm.CRITERIOS_ALTERNATIVO,
                    **mudancas_laje) -> calc.Entrada:
    laje = calc.Laje(h=18.0, dx=15.0, fck=30.0, rho_x=0.3, rho_y=0.3,
                     pos_x=calc.Barras(10.0, 18.0), pos_y=calc.Barras(10.0, 18.0))
    for k, v in mudancas_laje.items():
        setattr(laje, k, v)
    return calc.Entrada(
        pilar=calc.Pilar("P1", 50.0, 20.0, posicao=posicao),
        laje=laje,
        carregamentos=[calc.Carregamento("C1", fk=8.0, mxk=7.0, myk=5.0)],
        armadura=calc.ArmaduraPuncao(pm.ESTRIBO, 8.0),
        criterios=criterios)
