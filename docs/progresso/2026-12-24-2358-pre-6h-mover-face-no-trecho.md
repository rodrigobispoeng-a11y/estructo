## 24/12/2026 — PRE.6h: «Mover face» e «Ajustar face» no trecho de viga com seção própria

- **Mover face:** no trecho com largura ou excentricidade própria, muda só ele; na face da viga, os trechos de faces próprias ficam no lugar. Antes a viga inteira mudava, pela seção geral.
- **Ajustar face:** mede pela face do trecho clicado; a viga inteira continua andando junta.
- **Achado e corrigido:** alterar a seção de um vão apagava a inércia própria dele.
- **Testes:** `tests/test_mover_face_no_trecho_pre6h.py`, pelas faces em planta.
- **Dúvida:** D-2927.
