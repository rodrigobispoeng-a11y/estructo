## 27/12/2026 — MET.29t: diagonais em tubo no banzo de duas cantoneiras ou de dois U

- O nó da tesoura de banzo duplo com diagonais e montantes em tubo entra em «Ligações do projeto», é calculado e vai ao 3D (D-4421). Antes ficava fora da lista, com o motivo.
- A chapa é parafusada no banzo e soldada nos tubos rasgados. A calculadora mostra os parafusos do banzo e o comprimento soldado dos tubos ao mesmo tempo.
- Macro «Chapa de nó»: opção «Soldada, com o banzo duplo parafusado» em «Barras na chapa».
- Detalhe em DXF: a chapa solta com os furos do banzo cotados por fora das cotas dos tubos, a furação do banzo e a ponta rasgada.
- Correção: o rasgo do tubo no 3D, no IFC e no CNC sai com a medida da calculadora em todo nó soldado com o contorno «Cobre as barras»; saía até uns 30 mm mais curto. Refazer as ligações já importadas.
- Correção: no banzo duplo, a lista confere a ponta dele com toda a chapa que fica entre os dois perfis; nó de barras duplas perto da ponta pode sair da lista, com o motivo.
- Correção: tubo no banzo T fazia a calculadora falhar; agora calcula.
- Testes em `test_banzo_duplo_com_tubos_met29t.py`: soma das forças nos parafusos igual à do montante, e os 13 nós de uma tesoura comparados, furo a furo, com a geometria da análise.
- Pendências: tubo e barra parafusada no mesmo nó; nó do apoio e da cumeeira.
