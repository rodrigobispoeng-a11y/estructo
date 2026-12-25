# Ponte com o Tekla Structures

Estudada e conferida no Tekla Structures 2025 SP4, ambiente Brasil, em 25/12/2026 (TK.1). Nenhuma biblioteca nem modelo do Tekla fica no repositório.

## Como funciona

1. `estructo/tekla/ponte/PonteTekla.cs` é compilado no computador do usuário, uma vez por versão do Tekla, pelo compilador do .NET Framework 4 do
   Windows contra as bibliotecas do Tekla instalado. O programa fica em `%LOCALAPPDATA%\Estructo\tekla`.
2. `estructo/tekla/ponte_windows.py` chama esse programa: `info`, `catalogo`, `ler` e `gravar`. As peças passam num arquivo JSON (`formato:
   "estructo-tekla"`, mm e graus).
3. `estructo/tekla/enviar.py` transforma o edifício nas peças; `receber.py` transforma as peças em edifício. Nenhum dos dois precisa do Tekla.

O Tekla precisa estar aberto, com a conta da pessoa e um modelo carregado; a janela pode ficar minimizada. A ponte não salva o modelo.

## Identificação das peças (propriedades do usuário)

| Propriedade | Conteúdo |
|---|---|
| `ESTRUCTO_ID` | elemento:pavimento:ocorrência, com o trecho quando a viga ou a laje se divide |
| `ESTRUCTO_TIPO` | Pilar, Viga, Laje, Barra:função, Bloco, Estaca… |
| `ESTRUCTO_PAV` | nome e cota do nível |
| `ESTRUCTO_GEO`, `ESTRUCTO_SEC` | a geometria e a seção como a peça foi enviada, para saber de que lado ela mudou (menos de 80 caracteres cada) |

A malha usa `ESTRUCTO_ID = "Estructo"`, porque o nome dela não fica gravado. As peças de corte também não guardam propriedades: o furo é
reconhecido pelo nome `FURO ESTRUCTO`.

## Convenções medidas no Tekla

- O eixo Y do sistema da peça é a altura da seção. Sem rotação, ela aponta para cima nas peças deitadas e para −X nas verticais.
- U e Ue abrem para o lado do produto eixo × altura, com a alma do lado oposto; na cantoneira o canto fica do lado contrário à altura.
- Viga e laje deitadas são lançadas pela linha de cima. O lado que põe a peça para baixo é conferido pelo sólido e trocado se preciso.
- A ponte calcula a rotação a partir do vetor da altura e confere a peça depois de criada; se não bater, avisa.
- Espessuras de alma e mesa faltam nos relatórios da peça; vêm do catálogo de perfis.

## Conferência

TK.2: com `tools/bench/tekla_mudar.ps1` (uma viga com outra seção em todos os níveis, um pilar movido 10 cm e uma viga nova, 35 peças), o
`--comparar` trouxe exatamente essas mudanças, e sem mudança nenhuma disse «nada mudou no Tekla».

`tools/bench/tekla_ida_volta.py`, em modelo de teste `EST-…`: o edifício-exemplo vira 341 peças em 4 s, lidas de volta em 2,4 s, com as vigas e os
pilares iguais nos 10 níveis (1 mm). O segundo envio atualiza as 341, sem criar nenhuma. O edifício de aço de teste (I, U, Ue, cantoneira e tubo, com
barras inclinadas) volta igual, com o giro.
