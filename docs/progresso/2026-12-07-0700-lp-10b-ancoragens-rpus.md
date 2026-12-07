## 07/12/2026 — LP.10b: cordoalhas junto das ancoragens e posição das RPUs

- Critério novo `lajes_prot_separacao_ancoragens` (8 cm): planta, corte das ancoragens e 3D lêem a separação do cabo
  (`CaboLaje.separacao_ancoragens`, gravada no «Gerar todos»); fim das duas constantes de 8 cm.
- Trecho reto de 50 cm da ponta (critérios reto_ativa/reto_passiva) e só então o desvio em planta, de 12D da
  cordoalha de fora (critério novo `lajes_prot_desvio_cordoalhas`); tracejado com traço nas duas pontas do trecho reto.
- Erro grave (consistência do editor e validação do projeto): RPU que sai da laje (pode passar por aberturas e shafts,
  não por fechamento de bordo) e RPUs da mesma direção sobrepostas. D-1274, D-1275.
- Testes: tests/test_lajes_protendidas_posicao_rpus.py (novo) e os de desenho/3D com oráculos das regras novas.
- Pendente: ok visual do Eng. Rodrigo; confirmar o fechamento do 12D (todas no mesmo ponto).
