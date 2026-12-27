## 25/12/2026 — MET.5: calculadora «Perfil metálico»

**O que entrou**
- `estructo/aco/barra_carregada.py`: barra de um vão (biapoiada, engastada e apoiada, biengastada, balanço) com permanente, variável, vento e peso
  próprio, cargas distribuídas nos dois planos, concentrada e axial; combinações últimas e de serviço das Tabelas 1 e 2; Cb por trecho entre
  travamentos; B1; esforços combinados; esbeltez; flecha da Tabela B.1 com contraflecha; reações; `mais_leve`.
- `calculadora_perfil_metalico.py` e `croqui_perfil_metalico.py`: seção cotada com os raios, 3D na cor do aproveitamento, diagramas por
  combinação ou envoltória nos dois planos, tabela com barras de aproveitamento, conta aberta por item da norma, reações e propriedades.
- Calculadora › Aço e unidades › Perfil metálico (o grupo «Unidades» recebeu o botão: a aba está no limite de 8 grupos).
- O memorial em PDF de todas as calculadoras passa a trazer a figura cotada também quando a tela está no 3D.

**Oráculos**: fórmulas fechadas da viga elástica nos quatro esquemas (momento, cortante, flecha), viga de dois e de três vãos no plano das mesas,
contas à mão da viga biapoiada, da terça inclinada e do pilar com N e M (`tests/test_aco_barra_carregada_met5.py`).

**Fora do cálculo, com aviso na tela**: alma sob carga concentrada (5.7), solda mesa-alma do soldado, torção do U. L, T e dobrados não estão na
lista de famílias (MET.4b e MET.9).

**Pendências**: ok visual do Eng. Rodrigo; hipóteses na D-3045; comparação com o MetalCheck (MET.6). Captura:
`docs/capturas/met-5-calculadora-perfil.png`.
