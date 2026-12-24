"""SE (pedido do Eng. Rodrigo, 24/12/2026): interação solo-estrutura. Sem Qt.

O solo entra no modelo da estrutura como molas de Winkler (CRV, coeficiente de reação vertical, e CRH, horizontal) nos nós
da fundação discretizada: sapata, radier, tubulão e bloco sobre estacas. Aqui ficam os coeficientes e as molas (SE.1):
`perfis` (que sondagens valem no ponto), `rasas` (sapata, radier e base de tubulão) e `profundas` (estaca, grupo e tubulão).
Roteiro da frente: `docs/roadmap/50-se.md`. Unidades: m, kN, kPa, kN/m³ (CRV e CRH), kN/m (molas).
"""
