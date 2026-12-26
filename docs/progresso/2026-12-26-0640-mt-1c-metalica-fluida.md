## 26/12/2026 — MT.1b e MT.1c: metálica, ligações e layers mais rápidos

- Nas vistas de trabalho e na Estrutura 3D, cada comando lia e redesenhava a estrutura inteira. Agora relê só as peças da diferença (`aplicacoes/solidos_prontos.py`) e
  repinta só em volta delas; o modelador, que fica atrás, se atualiza logo depois do quadro (`janela_principal._modelador_atrasado`).
- Prismas, contatos entre peças soldadas, projeções e marcas ficam guardados por valor (`geometria/pecas_de_aco.py`, `Guardados`): objeto igual, mesmo resultado.
- Criar ligações em lote e gerar os desenhos leem as chapas e os parafusos uma vez por comando.
- Ligação por elementos finitos: os casos de carga e a rigidez são calculados ao mesmo tempo.
- Galpão com todas as macros, na nuvem, sem placa de vídeo, do comando ao quadro: lançar barra na vista do pórtico 87 para 31 ms, desfazer 92 para 32; na
  Estrutura 3D, lançar 104 para 49, apagar 115 para 50.
- O resultado é o mesmo: 103 comandos sorteados comparados com a leitura do zero e 30 imagens do 3D iguais às de antes. A repintura parcial difere da inteira em até
  4 níveis de 255, na suavização das linhas. Testes: `tests/test_metalica_fluidez_mt1.py`.
- Medida: `tools/bench/medir_metalica.py`, `medir_folhas_metalicas.py` e `medir_layers.py`. Pendência: medir no notebook.
