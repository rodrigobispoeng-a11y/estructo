"""Núcleo de protensão do VigaCalc (repositório rodrigobispoeng-a11y/FNSvigas, commit e5470c7, 16/11/2026), trazido
sem a interface (Streamlit) e sem o controle de acesso. Só os imports viraram relativos; cálculo, passiva, detalhe dos
cabos, editor e leitura dos DXF do TQS não foram alterados (regra de 15/11/2026: reusar o motor do app da família).

Módulos: `protensao_calculo` (traçado, perdas, hiperestático, tensões, ELU, cortante, flecha), `protensao_passiva`
(envoltória da passiva decalada), `protensao_detalhe` (abertura do cabo nas pontas, placas, feixes, seções),
`protensao_dxf` (elevação dos cabos e cortes), `protensao_3d` (cordoalhas e ancoragens em 3D; trazido em 23/11/2026, W.8, do mesmo commit),
`protensao_editor` (ações do editor de cabos), `protensao_tqs` (cabo
médio e tabela do TQS; cabo calculado). Os demais (`esforcos`, `armacao`) são as versões do VigaCalc de que esses módulos
dependem e que não têm par equivalente em `estructo/vigas/`.

Motor único (revisão de otimização, item 4, 24/11/2026; lição 51 do HANDOFF): flexão, cortante, torção, ELS, parâmetros
e arranjo das barras na seção vêm de `estructo/vigas/` (`flexao`, `cortante`, `torcao`, `els`, `parametros`,
`detalhamento`), o mesmo porte do VigaCalc usado pelas vigas de concreto armado. As cópias que ficavam aqui foram
apagadas; o cálculo era o mesmo, linha a linha, exceto: `els.Vibracao` com o piso de 3 Hz da Emenda 1:2026 (23.3) e o
`vibrador` opcional do arranjo (D-540, desligado por padrão). A conversão tf → kN do app (`kn_por_tf` = 10) fica em
`protensao_calculo.KN_TF` (`estructo/protensao/processamento` usa a mesma). `viga.py` (a página de cálculo do app) e
`furos.py` saíram também: a passiva só usava duas funções de `viga.py`, que passaram sem mudança para `protensao_passiva`.

Unidades do app: cargas em tf e tf·m (× 10 kN), seção em cm, x da protensão em m a partir do eixo do 1º apoio,
ordenadas do cabo em cm do fundo da viga, tensões em MPa. A conversão fica no tradutor (`estructo/protensao/`).

Testes trazidos em `tests/protensao_vigacalc/` (64 de 103). Os 39 que leem a obra de exemplo do app (DXF do TQS da
obra 02-Nível-500) ficam só no VigaCalc: saídas do TQS e projetos de clientes não entram neste repositório (CLAUDE.md).
"""

ORIGEM = "FNSvigas e5470c7"
