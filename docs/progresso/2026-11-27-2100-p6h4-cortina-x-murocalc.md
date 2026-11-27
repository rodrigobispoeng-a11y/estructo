## 27/11/2026 — P.6h4 [validação] cortina de estacas do Estructo contra o MuroCalc

### O que foi feito
A mesma cortina, em 6 casos, foi lançada no Estructo e digitada no MuroCalc, como o engenheiro faria. No MuroCalc o
caminho é:
- projeto inicial do app;
- alinhamento da cortina;
- trecho trocado para CORTINA pelo `trocar_tipologia`, sem pré-dimensionamento;
- os mesmos dados de solo e de cortina, e o resto nos padrões do app.

O MuroCalc usado é o do repositório murocalc, commit c02aea7, item 8.94. Os dois programas rodaram a armadura automática
e a verificação completa.

| Caso | Trechos | Estacas | Ficha (m) | Md (kN·m) | Vd (kN) | Desloc. topo (cm) | Armadura | Resultado |
|---|---|---|---|---|---|---|---|---|
| C1 justaposta D60 H6 (Murthy 20.1) | 1 | 11 | 6,43 | 336,0 | 241,7 | 15,2 | 20 ø16 + espiral ø8 c/10 | igual |
| C2 espaçada D60 s1,20 H4 q10 | 1 | 6 | 5,40 | 319,6 | 229,1 | 12,6 | 31 ø12.5 + espiral ø8 c/10 | igual |
| C3 justaposta D50 H3 c10 q20 Coulomb | 1 | 13 | 2,17 | 21,3 | 37,8 | 11,6 | 10 ø10 + espiral ø5 c/5 | igual |
| C4 espaçada D80 s1,50 H5 φ32 c5 | 1 | 5 | 4,62 | 380,5 | 317,5 | 20,7 | 35 ø10 + espiral ø6.3 c/5 | igual |
| C5 espaçada D70 s1,40 H4,5 | 2 | 7 / 5 | 6,23 / 6,14 | 553,3 / 512,4 | 346,9 / 331,4 | 14,1 / 13,4 | 28 / 25 ø16 + espiral ø6.3 c/5 | igual |
| C6 justaposta D60 H5, NA a −2,00 | 1 | 11 | 11,25 | 631,7 | 306,9 | 28,2 | 28 ø20 + espiral ø10 c/10 | igual |

Foram comparados 91 valores: nº de estacas, s real, ficha, comprimento, pé, Md, Vd, Mk, Vk, deslocamento e o estado de
cada verificação. Os 91 são iguais, na precisão de máquina. O motor é a cópia fiel do app; só os imports mudam (conferido
arquivo a arquivo).

Entradas que diferem do digitado no app:
- γsat: 20 kN/m³ no Estructo, em branco no app. Só entra com NA, e no caso com NA os dois têm 20.
- Viga de coroamento: o Estructo usa b = D + 0,20 (`largura_viga_inicial`, a regra D-78 do app) no lançamento. Uma
  cortina criada sem a janela fica com 0,80 m fixos, e aí a armadura automática pode sair diferente. No C4, com
  b = 0,80, saiu 14 ø16 em vez de 35 ø10.

Observação para o Eng. Rodrigo: nos 6 casos, que são cortinas em balanço com H de 3 a 6 m, o deslocamento do topo dá
«Não atende» nos dois programas (11 a 28 cm). A armadura automática não resolve o deslocamento.

### Arquivos
- `tests/test_cortina_p6h4.py`: os 6 casos com os números do MuroCalc como oráculo.
- `tools/comparar_cortina_murocalc.py`: refaz a comparação (`python tools/comparar_cortina_murocalc.py <murocalc> <saída.json>`).

### Pendências
AGUARDA VALIDAÇÃO: aceite do Eng. Rodrigo da comparação (casos e números do MuroCalc como oráculo).
