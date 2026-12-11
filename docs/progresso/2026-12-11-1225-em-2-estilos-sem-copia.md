## 11/12/2026 — EM.2: estilos de plotagem lidos sem copiar

- `estilos_plotagem.todos` copia (deepcopy) os estilos do programa e do usuário; a planta o chamava em cada parte
  desenhada (`_estilo_aplicado`, `estilo_plotagem`): 29.630 cópias, 13 s no perfil da emissão da planta de fôrmas da
  OBRA-7. Novos `estilo(dados, nome)` e `existe(dados, nome)` só leem (o do usuário vence o do programa, como o
  `update` de `todos`); `todos` continua cópia para quem altera.
- Teste: `tests/test_estilos_plotagem_sem_copia_e3.py` (oráculo: `todos`). DXF das 6 folhas da OBRA-7 iguais à main
  (medida junto com EM.1 e EM.3).
