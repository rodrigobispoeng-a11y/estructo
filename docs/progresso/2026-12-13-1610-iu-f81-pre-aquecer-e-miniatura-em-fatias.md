## 13/12/2026 — IU.F81 Pré-aquecimento das plantas e miniatura do Início em fatias

3º ranking de desempenho (13/12), item 7 (A.4): depois de abrir a OBRA-7 e o modelador a tela ficava ocupada em blocos
de 0,3 a 1,8 s: o pré-aquecimento das cenas dos pavimentos (M2b2) montava cada pavimento de uma vez e a miniatura da
planta do Início redesenhava o pavimento inteiro fora da tela (~1 s, com a máquina parada há 3 s: o próximo clique
esperava).

O que mudou:
- O redesenho da planta virou gerador (`_passos_do_redesenho`, `estructo_ui/planta/passos.esgotar`): o caminho de sempre
  esgota de uma vez; o pré-aquecimento anda em fatias de até 8 ms por volta do laço de eventos e para no primeiro evento
  do usuário (retoma com a máquina parada). Comando, troca de pavimento ou de vista no meio → a montagem é largada.
  O brilho e os grips não entram na cena montada fora da tela (a tela à vista fica igual a cada passo).
- A miniatura da planta do Início anda do mesmo jeito (`miniaturas_modelo.passos_da_imagem_planta`), largada se o
  modelo muda no meio.
- `_desenhar_as_figuras`: as figuras novas de cada desenho sem copiar o dicionário inteiro a cada figura (quadrático).

Medido (OBRA-7, nuvem, abrir o modelador no pavimento maior e esperar a tela parar; blocos da tela > 250 ms):
antes pré-aquecimento 863, 1.042, 593, 403, 398, 341, 340 e 315 ms e miniatura 1.002 ms; depois só o 1º quadro do
modelador (646 ms, 3D sem placa de vídeo + 1ª pintura) e uma coleta de lixo (296 ms); o resto ≤ 246 ms. O trabalho de
fundo leva mais tempo de relógio (11 → 40 s), entremeado com a tela.

Testes: `tests/test_pre_aquecer_em_passos_item7.py` (cena em fatias igual à de uma vez e tela intacta a cada passo;
comando no meio larga; pausa e retoma; miniatura em passos igual à de uma vez; largada se o modelo muda).
Roteiros: privado/DESEMPENHO/abrir-gravar-item7-8/ (abrir_mod.py, pre.py).
