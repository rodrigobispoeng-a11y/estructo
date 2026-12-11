## 11/12/2026 — Botão «Gerar elevação e detalhamento dos cabos» (vigas e lajes protendidas)

- Pedido do Eng. Rodrigo (11/12/2026): nos editores de armaduras de vigas e de lajes protendidas, um botão grande com
  ícone (`gerar_cabos_detalhe.svg`) que gera na hora a elevação e o detalhe dos cabos do elemento e abre a armadura e
  os cabos em 3D. Antes, a pergunta «Preservar as edições manuais dos cabos?» (Sim/Não/Cancelar), D-1996.
- `estructo/protensao/gerar_cabos.py` (sem Qt), a mesma função do «Gerar detalhamento» (thread do fluxo global):
  `do_pavimento` (cabos das RPUs com as edições juntadas, elevação no cabo do meio de cada RPU, planta e elevação dos
  cabos do pavimento, uma diferença), `da_viga`, `do_edificio` (aceita as grelhas já resolvidas).
- `detalhar.detalhar(..., pavimentos=, forcar=)`; `refazer_pelo_calculo(..., grelhas=)`.
- Tarja «CABOS NÃO GERADOS» (`tarja_igualado.tarjar_sem_cabos`, nível 197) na passiva da viga protendida com
  `Viga.cabos_gerados = False` (campo novo, padrão True); o botão liga o campo e a tarja sai.
- Testes: `test_protensao_gerar_cabos.py` (9), `test_protensao_gerar_cabos_tela.py` (3).
- Capturas: /mnt/project-files/estructo/gerar-cabos/ (o 3D não abre sem OpenGL na nuvem).
- Pendências: ok visual do Eng. Rodrigo; o global passar a armar só a passiva (thread do fluxo).
