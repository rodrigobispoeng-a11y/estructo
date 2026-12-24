## 24/12/2026 — GD.31: quantitativos das fôrmas só do pavimento e processos sem espera no fim

Nenhuma prancha muda. Obra medida: OBRA-7, na nuvem com 4 núcleos e 3 processos além do principal, 1ª geração das fôrmas e dos cortes do edifício.

| medida | main | GD.31 |
|---|---|---|
| só as fôrmas e os cortes, mediana | 33 s (28 a 39, 6 rodadas) | 27 s (25 a 32, 8 rodadas) |
| sem a protensão, uma rodada | 50 s | 43 s |
| processo principal parado no fim, uma rodada | 11 s | 2,4 s |

A máquina variava até 5 s entre rodadas iguais. As três últimas de cada, alternadas: 33, 28, 33 × 25, 25, 30 s.

- **Quantitativos** (`quantitativos_planta._recortar`): cada processo recortava os encontros do edifício inteiro para tirar
  as peças de um pavimento (~3 s em cada um). Agora recorta só os elementos do pavimento, com a conta da edição no 3D
  (`recortar_encontros` com `somente`, IU.F161 e F163), sem os vazios das lajes, que não recortam ninguém. Vale também no
  consumo do edifício, no resumo por elemento e no viewer.
- **Entrega das folhas** (`formas_em_processos._Entrega`): com as tarefas entregues todas de uma vez, o executor já
  reservava as próximas para os processos, e o principal esperava com plantas por fazer. Agora cada processo recebe a
  seguinte quando acaba a dele e o principal pega a mais leve das que sobram. O peso conta também cubetas, blocos e sapatas: a
  garagem, a mais demorada, ficava para o fim.
- **Cortes do edifício**: os sólidos montados uma vez por operação, os mesmos dos quantitativos.

Cuidado registrado no código e em teste: quando um processo cai, o executor avisa com a trava dele fechada, e pedir outra
tarefa naquele aviso prenderia o programa.

Conferência: folhas, documentos (com os DXF guardados) e vistas iguais aos da main na OBRA-7, 1126 itens, 0 diferentes, só
com as fôrmas e com o detalhamento sem a protensão (`comparar_estr.py`). Peças e quantitativos iguais aos do recorte
inteiro em cinco obras e nos exemplos (`quantitativos_iguais_gd31.py`).

Testes: `test_gd31_quantitativos_por_pavimento.py`; o `test_gd22` passou a contar um recorte por pavimento, em vez de um do
edifício. Roteiros novos: `quantitativos_iguais_gd31.py` e `linha_do_tempo_formas.py`.

Pendências: a garagem (15 s) e as fundações (15 s) seguram o fim; dali em diante só cortando a conta de uma planta, em que
a cotagem automática pesa mais. Não medido no notebook.
