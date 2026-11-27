"""Fase L (PLANEJAMENTO 11.6): dimensionamento e detalhamento de lajes. Sem Qt; kN, m (áreas de aço em cm²/m).

Fatia 1 de lajes (21/11/2026): laje maciça retangular apoiada em vigas, armada em uma direção, da grelha do pavimento à
emissão. Módulos:

- `painel`: o painel retangular da laje, as vigas de cada lado, vãos e direção principal;
- `esforcos`: momentos por metro na região de cada direção, pela grelha do pavimento (D-131), envoltória de ELU;
- `dimensionamento`: flexão por metro (motor de vigas, `vigas.flexao`), mínimas da Tabela 19.1 e 20.1;
- `armacao`: bitola, espaçamento, comprimentos e posições (N1, N2...) em planta;
- `processamento`: a cadeia para as lajes de um pavimento.
"""
