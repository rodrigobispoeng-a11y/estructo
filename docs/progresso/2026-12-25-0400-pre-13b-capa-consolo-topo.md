## 25/12/2026 — PRE.13b: pilar com as bainhas da capa, o cintamento do topo e a face contra o tirante do consolo

- `pilares/peca_ligacoes.py`: área da face atrás do consolo contra o tirante, e cintamento do topo em que a viga assenta (NBR 9062:2017, 7.3.3.14 e 6.2.3).
- `aplicacoes/ligacoes_do_pilar.py`: leva ao pilar o tirante dos consolos, a reação das vigas no topo e as bainhas; a leitura das reações é a dos consolos.
- `modelo/bainhas_da_capa.py`: posição das bainhas corrugadas, decididas pelo Eng. Rodrigo em 25/12/2026, com as conferências de folga e cruzamento.
- Prancha do pilar: estribo do cintamento em posição própria quando é mais grosso; bainhas nas vistas e num corte cotado. Armadura da capa: barras retas no pilar extremo com bainha.
- Memorial do pilar: verificações da face e do cintamento. Critérios `pre_moldados_face_do_consolo` (desligado) e `pre_moldados_cintamento_topo` (ligado).
- Dúvidas D-2977 a D-2979. Testes em `tests/test_ligacoes_do_pilar_pre13b.py`; capturas `docs/capturas/pre-13b-*.png` (`tools/bench/capturar_pre13b.py`).
- Revisão independente: reprovada na 1ª rodada e corrigida (duas vigas na mesma bainha, viga dobrada em planta, ligações calculadas uma vez por processamento, avisos da fôrma,
  barra rente à face, largura do contato com excentricidade), com testes. 2ª rodada: bainha alargada reconferida contra a face e o topo; aviso da planta repetida conta pavimentos.
- Pendências: bainhas no modelo 3D; tensão de contato no topo do pilar.
