"""Núcleo de protensão do VigaCalc (repositório rodrigobispoeng-a11y/FNSvigas, commit e5470c7, 16/11/2026), trazido
sem a interface (Streamlit) e sem o controle de acesso. Só os imports viraram relativos; cálculo, passiva, detalhe dos
cabos, editor e leitura dos DXF do TQS não foram alterados (regra de 15/11/2026: reusar o motor do app da família).

Módulos: `protensao_calculo` (traçado, perdas, hiperestático, tensões, ELU, cortante, flecha), `protensao_passiva`
(envoltória da passiva decalada), `protensao_detalhe` (abertura do cabo nas pontas, placas, feixes, seções),
`protensao_dxf` (elevação dos cabos e cortes), `protensao_3d` (cordoalhas e ancoragens em 3D; trazido em 23/11/2026, W.8, do mesmo commit),
`protensao_editor` (ações do editor de cabos), `protensao_tqs` (cabo
médio e tabela do TQS; cabo calculado). Os demais (`esforcos`, `flexao`, `parametros`, `els`, `detalhamento`, `armacao`,
`cortante`, `torcao`, `furos`, `viga`) são as versões do VigaCalc de que esses módulos dependem, mantidas aqui para não
misturar com as de `estructo/vigas/`, que já foram adaptadas ao Estructo.

Unidades do app: cargas em tf e tf·m (× 10 kN), seção em cm, x da protensão em m a partir do eixo do 1º apoio,
ordenadas do cabo em cm do fundo da viga, tensões em MPa. A conversão fica no tradutor (`estructo/protensao/`).

Testes trazidos em `tests/protensao_vigacalc/` (64 de 103). Os 39 que leem a obra de exemplo do app (DXF do TQS da
obra 02-Nível-500) ficam só no VigaCalc: saídas do TQS e projetos de clientes não entram neste repositório (CLAUDE.md).
"""

ORIGEM = "FNSvigas e5470c7"
