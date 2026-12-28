## 26/12/2026 — REV: a janela de carga não muda o que não foi editado

Revisão das telas linha a linha.

- «Cargas» da laje: o OK espalhava pela laje inteira a carga lançada só numa região (o polígono se perdia, mesmo sem editar nada). Agora a linha guarda a região e a dica
  da descrição avisa que ela existe.
- «Carga de cobertura»: a carga só com sobrecarga abria com o primeiro telhado da lista e ganhava o peso dele no OK. Abre em «Valor digitado».
- Carga por área e carga linear: o valor era relido do texto arredondado (1,5 kN/m² virava 1,5004) e a carga perdia o vínculo com a biblioteca ao mudar só a descrição.
- Reservatório com dimensões digitadas: capacidade, diâmetro e altura não são mais relidos arredondados.
- Painel Propriedades com pilar poligonal e retangular juntos: não abre mais com b e h «alterados».

Testes: `tests/test_rev_cargas_sem_editar.py` (o oráculo é a própria carga de entrada).

Obras já lançadas: conferir as lajes com carga em região cuja janela «Cargas» foi aberta e confirmada depois do lançamento.
