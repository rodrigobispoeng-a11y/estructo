## 26/12/2026 — AS.4f: perfil curvo completo

- Marquise curva em balanço (D-3505): momento e força críticos pela energia da barra espacial, com o diagrama e o sentido da carga. A reta que segue
  num arco usa a linha inteira também na flexão.
- Ligações nas pontas pela tangente do arco (D-3506): chapa de topo, emenda de topo, viga soldada, placa de base (dois pés no arco inteiro) e
  chapa simples na alma plana. O que não cabe recusa com o motivo.
- Terças, contraventamento, correntes, oitão e mãos-francesas sobre o arco (D-3507). Mudar a curva refaz o que se apoia nela.
- CNC: barra reta com o desenvolvimento, cortes e furos antes da calandra, e a nota do raio. A ponta livre não pede ligação.
- Na folha, o conjunto curvo se desenha com a curva para cima.
- Revisão independente: achou a folga da ponta livre errada no CNC e a flexão da reta que segue num arco sem a linha inteira. Os dois corrigidos,
  com teste.
- Testes: `tests/test_verificacao_perfil_curvo_as4c.py`, `tests/test_ligacoes_do_curvo_as4f.py` e `tests/test_macros_no_arco_as4f.py`, com elementos
  finitos, energia no espaço, rotações finitas e soluções clássicas refeitas nos testes.
- Capturas: `tools/bench/capturar_as4f.py`.
- Pendências: D-3505 a D-3507; D-3508, das retas emendadas, que já existia.

AGUARDA VALIDAÇÃO: ok visual das capturas do PR.
